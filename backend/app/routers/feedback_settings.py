# Gene - Dec 12, 2026: Article feedback, staff studio analytics, settings, and hot SQLite backup endpoints
# Gene - Dec, 16, 2026: Add timedelta and Query imports for windowed dashboard chart series
from datetime import datetime, timedelta, timezone
import io
import os
# Gene - Dec, 25, 2026: clean up temp backup zip after streaming response completes
import shutil
import sqlite3
import sys
import tempfile
import time
from urllib.parse import urlsplit
import zipfile
# from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi import APIRouter, Depends, HTTPException, Query, Request
# from fastapi.responses import Response
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from typing import Literal
from starlette.background import BackgroundTask
from ..auth import (
    allowed_audiences_for_user,
    can_view_article,
    get_current_user_optional,
    has_menu,
    require_permission,
    require_roles,
    require_staff,
    require_super_admin,
)
from ..config import ENV_ONLY_SECRET_KEYS, get_settings
from ..database import get_db, utc_now_iso
from ..models.schemas import FeedbackCreateRequest, SettingsUpdateRequest
from ..rate_limit import feedback_limiter
# Gene - Dec, 17, 2026: Read and validate SMTP config alongside general settings
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit
from ..services.email_service import get_smtp_config, is_valid_email, sanitize_email_header_value
# Gene - Dec 21, 2026: Super Admin environment & file location config table service
from ..services.runtime_config import apply_env_config_overrides, list_env_config_rows
# Gene - Dec, 25, 2026: include recent background jobs and uptime in system health diagnostics
from ..services.job_runner import list_job_rows

router = APIRouter(prefix="/api/v1", tags=["feedback-settings"])
_PROCESS_STARTED_AT = time.monotonic()


@router.post("/articles/{article_id}/feedback", status_code=201)
def submit_feedback(
    article_id: int,
    body: FeedbackCreateRequest,
    request: Request,
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    # Gene - Dec 15, 2026: Rate-limit feedback and enforce article visibility checks
    feedback_limiter.check(request)
    row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not row or not can_view_article(user, row):
        raise HTTPException(status_code=404, detail="Article not found")
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO article_feedback (article_id, rating, helpful, comment, screen_key, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (article_id, body.rating, 1 if body.helpful else 0, body.comment.strip(), body.screen_key.strip(), now),
    )
    return {"ok": True}


# Gene - Dec, 16, 2026: Support configurable date windows and return chart aggregates for Studio Dashboard
# @router.get("/studio/analytics")
# def studio_analytics(user=Depends(require_staff), conn=Depends(get_db)):
@router.get("/studio/analytics")
def studio_analytics(
    days: int = Query(default=14, ge=7, le=90),
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    # Gene - Dec, 25, 2026: require dashboard or triage menu access and scope all analytics queries by allowed audiences
    if not (has_menu(user, "dashboard") or has_menu(user, "triage")):
        raise HTTPException(status_code=403, detail="Missing menu access: dashboard")

    allowed = allowed_audiences_for_user(user)
    aud_ph = ",".join("?" for _ in allowed)
    allowed_set = set(allowed)

    # is_support = "developer" not in allowed_audiences_for_user(user)
    # status_rows = conn.execute(
    #     "SELECT status, COUNT(*) AS cnt FROM articles GROUP BY status"
    # ).fetchall()
    # status_counts = {r["status"]: r["cnt"] for r in status_rows}
    # aud_rows = conn.execute(
    #     "SELECT audience, COUNT(*) AS cnt FROM articles WHERE status != 'archived' GROUP BY audience"
    # ).fetchall()
    # audience_counts = {r["audience"]: r["cnt"] for r in aud_rows}
    # doc_type_rows = conn.execute(
    #     "SELECT doc_type, COUNT(*) AS cnt FROM articles WHERE status != 'archived' GROUP BY doc_type"
    # ).fetchall()
    # doc_type_counts = {r["doc_type"]: r["cnt"] for r in doc_type_rows}
    # views_row = conn.execute(
    #     "SELECT COALESCE(SUM(view_count), 0) AS total_views FROM articles WHERE status != 'archived'"
    # ).fetchone()

    status_rows = conn.execute(
        f"SELECT status, COUNT(*) AS cnt FROM articles WHERE audience IN ({aud_ph}) GROUP BY status",
        allowed,
    ).fetchall()
    status_counts = {r["status"]: r["cnt"] for r in status_rows}

    aud_rows = conn.execute(
        f"SELECT audience, COUNT(*) AS cnt FROM articles WHERE status != 'archived' AND audience IN ({aud_ph}) GROUP BY audience",
        allowed,
    ).fetchall()
    audience_counts = {r["audience"]: r["cnt"] for r in aud_rows}

    # Gene - Dec, 25, 2026: expose published-only audience breakdown so KPI sub-label matches published total
    pub_aud_rows = conn.execute(
        f"SELECT audience, COUNT(*) AS cnt FROM articles WHERE status = 'published' AND audience IN ({aud_ph}) GROUP BY audience",
        allowed,
    ).fetchall()
    published_audience_counts = {r["audience"]: r["cnt"] for r in pub_aud_rows}

    doc_type_rows = conn.execute(
        f"SELECT doc_type, COUNT(*) AS cnt FROM articles WHERE status != 'archived' AND audience IN ({aud_ph}) GROUP BY doc_type",
        allowed,
    ).fetchall()
    doc_type_counts = {r["doc_type"]: r["cnt"] for r in doc_type_rows}

    views_row = conn.execute(
        f"SELECT COALESCE(SUM(view_count), 0) AS total_views FROM articles WHERE status != 'archived' AND audience IN ({aud_ph})",
        allowed,
    ).fetchone()

    cat_rows = conn.execute(
        f"""
        SELECT
            c.id,
            c.name,
            c.slug,
            COUNT(a.id) AS article_count,
            COALESCE(SUM(CASE WHEN a.status = 'published' THEN 1 ELSE 0 END), 0) AS published_count,
            COALESCE(SUM(a.view_count), 0) AS views
        FROM categories c
        LEFT JOIN articles a
            ON a.category_id = c.id
            AND a.status != 'archived'
            AND a.audience IN ({aud_ph})
        WHERE c.default_audience IN ({aud_ph})
        GROUP BY c.id
        ORDER BY article_count DESC, views DESC, c.name ASC
        """,
        (*allowed, *allowed),
    ).fetchall()

    top_article_rows = conn.execute(
        f"""
        SELECT
            a.id,
            a.slug,
            a.title,
            a.audience,
            a.status,
            a.view_count,
            COALESCE(c.name, 'Uncategorized') AS category_name
        FROM articles a
        LEFT JOIN categories c ON c.id = a.category_id
        WHERE a.status != 'archived'
          AND a.audience IN ({aud_ph})
        ORDER BY a.view_count DESC, a.updated_at DESC
        LIMIT 7
        """,
        allowed,
    ).fetchall()

    media_row = conn.execute(
        f"""
        SELECT COUNT(*) AS unique_files, COALESCE(SUM(m.size_bytes), 0) AS total_bytes
        FROM media_assets m
        LEFT JOIN categories c ON c.id = m.category_id
        WHERE c.default_audience IS NULL OR c.default_audience IN ({aud_ph})
        """,
        allowed,
    ).fetchone()
    img_refs = conn.execute(
        f"""
        SELECT COALESCE(SUM(ii.image_count), 0) AS imported_refs
        FROM import_items ii
        JOIN articles a ON a.id = ii.article_id
        WHERE a.audience IN ({aud_ph})
        """,
        allowed,
    ).fetchone()

    fb_summary = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total_reviews,
            COALESCE(AVG(f.rating), 0) AS avg_rating,
            COALESCE(SUM(f.helpful), 0) AS helpful_cnt
        FROM article_feedback f
        JOIN articles a ON a.id = f.article_id
        WHERE a.audience IN ({aud_ph})
        """,
        allowed,
    ).fetchone()

    rating_rows = conn.execute(
        f"""
        SELECT f.rating, COUNT(*) AS cnt
        FROM article_feedback f
        JOIN articles a ON a.id = f.article_id
        WHERE a.audience IN ({aud_ph})
        GROUP BY f.rating
        """,
        allowed,
    ).fetchall()
    rating_distribution = {str(star): 0 for star in range(1, 6)}
    for r in rating_rows:
        star_key = str(r["rating"])
        if star_key in rating_distribution:
            rating_distribution[star_key] = r["cnt"]

    recent_feedback = conn.execute(
        f"""
        SELECT f.*, a.title AS article_title, a.slug AS article_slug
        FROM article_feedback f
        JOIN articles a ON a.id = f.article_id
        WHERE a.audience IN ({aud_ph})
        ORDER BY f.id DESC LIMIT 12
        """,
        allowed,
    ).fetchall()

    low_rated = conn.execute(
        f"""
        SELECT a.id, a.slug, a.title, COUNT(f.id) AS reviews, ROUND(AVG(f.rating), 2) AS avg_rating
        FROM articles a
        JOIN article_feedback f ON f.article_id = a.id
        WHERE a.audience IN ({aud_ph})
        GROUP BY a.id
        HAVING avg_rating < 3.5
        ORDER BY avg_rating ASC, reviews DESC LIMIT 10
        """,
        allowed,
    ).fetchall()

    # Gene - Dec, 25, 2026: filter zero-result searches so restricted audience scopes stay hidden from lower roles
    raw_zero_rows = conn.execute(
        """
        SELECT query, audience_scope, created_at
        FROM search_logs
        WHERE result_count = 0
        ORDER BY id DESC
        LIMIT 2000
        """
    ).fetchall()
    zero_agg: dict[str, dict] = {}
    for zr in raw_zero_rows:
        scopes = {s.strip() for s in (zr["audience_scope"] or "public").split(",") if s.strip()}
        if not scopes.issubset(allowed_set):
            continue
        q_key = (zr["query"] or "").lower()
        entry = zero_agg.get(q_key)
        if entry is None:
            zero_agg[q_key] = {
                "query": zr["query"],
                "hits": 1,
                "last_searched": zr["created_at"],
            }
        else:
            entry["hits"] += 1
            if zr["created_at"] > entry["last_searched"]:
                entry["last_searched"] = zr["created_at"]
    # Gene - Dec 26, 2026: Sort zero-result tie-breaker by most recent search first
    zero_searches = sorted(zero_agg.values(), key=lambda x: (x["hits"], x["last_searched"]), reverse=True)[:12]

    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=days - 1)
    start_iso = f"{start_date.isoformat()}T00:00:00Z"
    date_labels = [(start_date + timedelta(days=i)).isoformat() for i in range(days)]

    # Gene - Dec 26, 2026: Scope search trend rows by caller's allowed audiences so internal/dev search traffic stays hidden from support
    raw_trend_rows = conn.execute(
        """
        SELECT substr(created_at, 1, 10) AS day, result_count, audience_scope
        FROM search_logs
        WHERE created_at >= ?
        """,
        (start_iso,),
    ).fetchall()
    search_map: dict[str, tuple[int, int]] = {}
    for tr in raw_trend_rows:
        scopes = {s.strip() for s in (tr["audience_scope"] or "public").split(",") if s.strip()}
        if not scopes.issubset(allowed_set):
            continue
        day_key = tr["day"]
        prev_tot, prev_zero = search_map.get(day_key, (0, 0))
        search_map[day_key] = (prev_tot + 1, prev_zero + (1 if int(tr["result_count"] or 0) == 0 else 0))

    rev_trend_rows = conn.execute(
        f"""
        SELECT substr(r.created_at, 1, 10) AS day, COUNT(*) AS cnt
        FROM article_revisions r
        JOIN articles a ON a.id = r.article_id
        WHERE r.created_at >= ? AND a.audience IN ({aud_ph})
        GROUP BY day
        """,
        (start_iso, *allowed),
    ).fetchall()
    rev_map = {r["day"]: r["cnt"] for r in rev_trend_rows}
    if sum(rev_map.get(d, 0) for d in date_labels) == 0:
        fallback_rows = conn.execute(
            f"""
            SELECT substr(updated_at, 1, 10) AS day, COUNT(*) AS cnt
            FROM articles
            WHERE updated_at >= ? AND audience IN ({aud_ph})
            GROUP BY day
            """,
            (start_iso, *allowed),
        ).fetchall()
        rev_map = {r["day"]: r["cnt"] for r in fallback_rows}

    searches_series = [search_map.get(d, (0, 0))[0] for d in date_labels]
    zero_series = [search_map.get(d, (0, 0))[1] for d in date_labels]
    revisions_series = [rev_map.get(d, 0) for d in date_labels]
    total_searches_window = sum(searches_series)
    total_zero_window = sum(zero_series)
    total_reviews = fb_summary["total_reviews"]
    helpful_rate = round((fb_summary["helpful_cnt"] / total_reviews) * 100, 1) if total_reviews else 0.0

    return {
        "status_counts": status_counts,
        "audience_counts": audience_counts,
        "published_audience_counts": published_audience_counts,
        "doc_type_counts": doc_type_counts,
        "total_views": views_row["total_views"],
        "category_breakdown": [dict(r) for r in cat_rows],
        "top_articles": [dict(r) for r in top_article_rows],
        "media": {
            "unique_assets": media_row["unique_files"],
            "total_bytes": media_row["total_bytes"],
            "imported_image_refs": img_refs["imported_refs"],
        },
        "feedback": {
            "total": total_reviews,
            "avg_rating": round(float(fb_summary["avg_rating"]), 2) if total_reviews else 0.0,
            "helpful_rate": helpful_rate,
            "rating_distribution": rating_distribution,
            "recent": [dict(r) for r in recent_feedback],
            "low_rated": [dict(r) for r in low_rated],
        },
        "zero_result_searches": zero_searches,
        "activity_trend": {
            "days": days,
            "dates": date_labels,
            "searches": searches_series,
            "zero_searches": zero_series,
            "revisions": revisions_series,
            "total_searches": total_searches_window,
            "total_zero_searches": total_zero_window,
            "total_revisions": sum(revisions_series),
            "search_hit_rate": round(((total_searches_window - total_zero_window) / total_searches_window) * 100, 1)
            if total_searches_window
            else 100.0,
        },
    }


@router.get("/settings")
# def get_app_settings(user=Depends(require_roles("admin")), conn=Depends(get_db)):
def get_app_settings(user=Depends(require_permission("settings.manage")), conn=Depends(get_db)):
    rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    kv = {r["key"]: r["value"] for r in rows}
    # Gene - Dec, 17, 2026: Expose non-secret SMTP settings and status flags
    smtp = get_smtp_config(conn)
    return {
        "site_name": kv.get("site_name", "myFLO Help Center"),
        "support_email": kv.get("support_email", "support@myflo.com.au"),
        "support_phone": kv.get("support_phone", "02 9146 6210"),
        "public_base_url": smtp["public_base_url"],
        "email_enabled": smtp["enabled"],
        "email_provider": smtp["provider"],
        "email_ready": smtp["ready"],
        "smtp_host": smtp["host"],
        "smtp_port": smtp["port"],
        "smtp_username": smtp["username"],
        "smtp_use_tls": smtp["use_tls"],
        "smtp_use_ssl": smtp["use_ssl"],
        "smtp_from_email": smtp["from_email"],
        "smtp_from_name": smtp["from_name"],
        # Gene - Dec, 17, 2026: Expose per-provider sender map to Settings UI
        "provider_senders": smtp["provider_senders"],
        "smtp_password_set": smtp["password_set"],
        "smtp_password_masked": smtp["password_masked"],
        "smtp_configured": smtp["configured"],
        # Gene - Dec, 17, 2026: Expose masked Resend API key status, sandbox flag, and reset expiry hours
        "resend_api_key_set": smtp["resend_api_key_set"],
        "resend_api_key_masked": smtp["resend_api_key_masked"],
        "resend_sandbox": smtp["resend_sandbox"],
        "reset_expire_hours": smtp["reset_expire_hours"],
        "mandrill_tags": smtp["mandrill_tags"],
        "mandrill_subaccount": smtp["mandrill_subaccount"],
        "mandrill_track_opens": smtp["mandrill_track_opens"],
        "mandrill_track_clicks": smtp["mandrill_track_clicks"],
    }


@router.patch("/settings")
# def update_app_settings(body: SettingsUpdateRequest, user=Depends(require_roles("admin")), conn=Depends(get_db)):
def update_app_settings(body: SettingsUpdateRequest, request: Request, user=Depends(require_permission("settings.manage")), conn=Depends(get_db)):
    now = utc_now_iso()
    # Gene - Dec 18, 2026: Reject attempts to modify or store .env-only integration credentials in SQLite
    if (
        body.resend_api_key is not None
        or body.clear_resend_api_key is not None
        or body.smtp_username is not None
        or body.smtp_password is not None
        or body.clear_smtp_password is not None
    ):
        raise HTTPException(
            status_code=400,
            detail="Integration credentials (RESEND_API_KEY, MYFLO_SMTP_USERNAME, MYFLO_SMTP_PASSWORD) are managed strictly in .env and cannot be edited or stored in SQLite.",
        )

    updates = {
        "site_name": body.site_name,
        "support_email": body.support_email,
        "support_phone": body.support_phone,
    }
    # Gene - Dec 26, 2026: Validate support_email format when updated
    if body.support_email is not None:
        clean_sup_email = body.support_email.strip()
        if clean_sup_email and not is_valid_email(clean_sup_email):
            raise HTTPException(status_code=400, detail="Support Email must be a valid email address.")
        updates["support_email"] = clean_sup_email

    # Gene - Dec, 17, 2026: Validate and store SMTP and public site URL settings
    if body.public_base_url is not None:
        raw_url = body.public_base_url.strip().rstrip("/")
        if raw_url:
            if any(ch.isspace() for ch in raw_url):
                raise HTTPException(status_code=400, detail="Public Site URL cannot contain spaces.")
            parsed = urlsplit(raw_url)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise HTTPException(status_code=400, detail="Public Site URL must start with http:// or https://.")
        updates["public_base_url"] = raw_url
    # Gene - Dec 17, 2026: Persist DB-driven email toggle, provider preset, key reset, and Mandrill settings
    if body.email_enabled is not None:
        updates["email_enabled"] = "true" if body.email_enabled else "false"
    if body.email_provider is not None:
        updates["email_provider"] = body.email_provider
    if body.smtp_host is not None:
        updates["smtp_host"] = body.smtp_host.strip()
    if body.smtp_port is not None:
        if body.smtp_port < 1 or body.smtp_port > 65535:
            raise HTTPException(status_code=400, detail="SMTP port must be between 1 and 65535.")
        updates["smtp_port"] = str(body.smtp_port)
    if body.smtp_use_tls is not None:
        updates["smtp_use_tls"] = "true" if body.smtp_use_tls else "false"
    if body.smtp_use_ssl is not None:
        updates["smtp_use_ssl"] = "true" if body.smtp_use_ssl else "false"
    # if body.smtp_from_email is not None:
    #     from_email = body.smtp_from_email.strip()
    #     if from_email and not is_valid_email(from_email):
    #         raise HTTPException(status_code=400, detail="From Email must be a valid email address.")
    #     updates["smtp_from_email"] = from_email
    # if body.smtp_from_name is not None:
    #     updates["smtp_from_name"] = body.smtp_from_name.strip()
    # Gene - Dec, 17, 2026: Store sender email/name per provider without overwriting shared SMTP with @resend.dev
    target_provider = body.email_provider or get_smtp_config(conn)["provider"]
    if body.smtp_from_email is not None:
        from_email = body.smtp_from_email.strip()
        if from_email and not is_valid_email(from_email):
            raise HTTPException(status_code=400, detail="From Email must be a valid email address.")
        updates[f"email_from_email_{target_provider}"] = from_email
        if not (target_provider == "resend" and from_email.lower().endswith("@resend.dev")):
            updates["smtp_from_email"] = from_email
    if body.smtp_from_name is not None:
        clean_from_name = body.smtp_from_name.strip()
        updates[f"email_from_name_{target_provider}"] = clean_from_name
        updates["smtp_from_name"] = clean_from_name
    if body.mandrill_tags is not None:
        updates["mandrill_tags"] = sanitize_email_header_value(body.mandrill_tags, 200)
    if body.mandrill_subaccount is not None:
        updates["mandrill_subaccount"] = sanitize_email_header_value(body.mandrill_subaccount, 100)
    if body.mandrill_track_opens is not None:
        updates["mandrill_track_opens"] = "true" if body.mandrill_track_opens else "false"
    if body.mandrill_track_clicks is not None:
        updates["mandrill_track_clicks"] = "true" if body.mandrill_track_clicks else "false"

    # Gene - Dec 22, 2026: Snapshot current non-secret app_settings values before applying updates
    _SECRET_SUBSTRS = ("password", "secret", "api_key", "token")
    non_secret_keys = [
        k
        for k, v in updates.items()
        if v is not None
        and k not in ENV_ONLY_SECRET_KEYS
        and not any(tok in k.lower() for tok in _SECRET_SUBSTRS)
    ]
    before_settings: dict[str, str] = {}
    if non_secret_keys:
        ph = ",".join("?" for _ in non_secret_keys)
        for srow in conn.execute(f"SELECT key, value FROM app_settings WHERE key IN ({ph})", non_secret_keys).fetchall():
            before_settings[srow["key"]] = srow["value"] or ""

    for k, v in updates.items():
        if v is not None and k not in ENV_ONLY_SECRET_KEYS:
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (k, v, now),
            )
    # Gene - Dec 17, 2026: Log only changed field names (never secret values) to audit trail
    changed_fields = sorted(k for k, v in updates.items() if v is not None)
    if changed_fields:
        setting_changes = compute_field_changes(
            {k: before_settings.get(k, "") for k in sorted(non_secret_keys)},
            {k: str(updates[k]) for k in sorted(non_secret_keys)},
            fields=sorted(non_secret_keys),
        )
        log_audit(
            conn,
            action="settings.update",
            entity_type="settings",
            target_label="Site & SMTP Settings",
            summary=format_changes_summary(f"Updated settings ({', '.join(changed_fields)})", setting_changes),
            user=user,
            request=request,
            details={"changed_fields": changed_fields, "changes": setting_changes},
        )
    return get_app_settings(user=user, conn=conn)


# Gene - Dec 21, 2026: Super Admin-only Environment & File Locations table endpoints
class EnvConfigUpdateRequest(BaseModel):
    overrides: dict[str, str | int | bool | None]


@router.get("/settings/env-config")
def get_env_config_settings(
    user=Depends(require_super_admin),
    conn=Depends(get_db),
):
    return {"items": list_env_config_rows(conn, get_settings())}


@router.patch("/settings/env-config")
def update_env_config_settings(
    body: EnvConfigUpdateRequest,
    request: Request,
    user=Depends(require_super_admin),
    conn=Depends(get_db),
):
    now = utc_now_iso()
    # Gene - Dec 22, 2026: Snapshot non-secret env config overrides before saving for field-level audit diff
    _SECRET_SUBSTRS = ("password", "secret", "api_key", "token")
    before_env_rows = {r["env_key"]: r for r in list_env_config_rows(conn, get_settings())}
    try:
        updated_keys = apply_env_config_overrides(conn, body.overrides, now)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    after_env_rows = {r["env_key"]: r for r in list_env_config_rows(conn, get_settings())}
    if updated_keys:
        env_changes = []
        for key in updated_keys:
            if key in ENV_ONLY_SECRET_KEYS or any(tok in key.lower() for tok in _SECRET_SUBSTRS):
                env_changes.append({"field": key, "label": key, "from": "[REDACTED]", "to": "[UPDATED]"})
            else:
                old_row = before_env_rows.get(key) or {}
                new_row = after_env_rows.get(key) or {}
                old_val = old_row.get("value", "")
                new_val = new_row.get("value", "")
                env_changes.extend(
                    compute_field_changes(
                        {key: old_val},
                        {key: new_val},
                        fields=(key,),
                        labels={key: key},
                    )
                )
        log_audit(
            conn,
            action="settings.env_config_update",
            entity_type="settings",
            target_label="Environment & File Locations",
            summary=format_changes_summary(f"Updated environment overrides ({', '.join(updated_keys)})", env_changes),
            user=user,
            request=request,
            details={"updated_keys": updated_keys, "changes": env_changes},
        )
    return {
        "items": list(after_env_rows.values()),
        "updated_keys": updated_keys,
    }


# Gene - Dec, 25, 2026: verify SQLite integrity before archiving backups or reporting health
def verify_sqlite_integrity(conn: sqlite3.Connection, quick: bool = False) -> tuple[bool, str]:
    """Run PRAGMA integrity_check (or quick_check) and return (ok, detail)."""
    pragma = "PRAGMA quick_check" if quick else "PRAGMA integrity_check"
    rows = [str(r[0]) for r in conn.execute(pragma).fetchall()]
    if rows == ["ok"]:
        return True, "ok"
    return False, "; ".join(rows) if rows else "unknown error"


@router.get("/studio/backup")
# def download_portable_backup(user=Depends(require_roles("admin"))):
def download_portable_backup(
    request: Request,
    user=Depends(require_permission("backup.download")),
    conn=Depends(get_db),
):
    """Create a hot online SQLite backup + media folder zip for one-click server migration."""
    settings = get_settings()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    # Gene - Dec 26, 2026: Commit backup audit log before starting backup + integrity_check + ZIP so SQLite WAL writer lock is not held during download generation
    log_audit(
        conn,
        action="backup.download",
        entity_type="backup",
        target_label=f"myflo-help-backup-{ts}.zip",
        summary="Downloaded full SQLite and media backup ZIP",
        user=user,
        request=request,
        commit=True,
    )
    # buf = io.BytesIO()
    #
    # with tempfile.TemporaryDirectory(prefix="myflo_bak_") as tmpdir:
    #     bak_db = os.path.join(tmpdir, "myflo_help.db")
    #     src_conn = sqlite3.connect(str(settings.db_path), timeout=15.0)
    #     dst_conn = sqlite3.connect(bak_db)
    #     try:
    #         src_conn.backup(dst_conn)
    #         placeholders = ",".join("?" for _ in ENV_ONLY_SECRET_KEYS)
    #         dst_conn.execute(
    #             f"UPDATE app_settings SET value = '' WHERE key IN ({placeholders})",
    #             ENV_ONLY_SECRET_KEYS,
    #         )
    #         dst_conn.execute("DELETE FROM password_reset_tokens")
    #         dst_conn.commit()
    #     finally:
    #         dst_conn.close()
    #         src_conn.close()
    #
    #     with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
    #         zf.write(bak_db, "data/myflo_help.db")
    #         if settings.media_dir.exists():
    #             for p in settings.media_dir.rglob("*"):
    #                 if p.is_file():
    #                     zf.write(p, f"data/media/{p.relative_to(settings.media_dir).as_posix()}")
    #
    # return Response(
    #     content=buf.getvalue(),
    #     media_type="application/zip",
    #     headers={"Content-Disposition": f'attachment; filename="myflo-help-backup-{ts}.zip"'},
    # )
    # Gene - Dec, 25, 2026: write backup zip to a temp file and stream via FileResponse to avoid RAM spikes
    tmpdir = tempfile.mkdtemp(prefix="myflo_bak_")
    try:
        bak_db = os.path.join(tmpdir, "myflo_help.db")
        zip_path = os.path.join(tmpdir, f"myflo-help-backup-{ts}.zip")
        src_conn = sqlite3.connect(str(settings.db_path), timeout=15.0)
        dst_conn = sqlite3.connect(bak_db)
        try:
            src_conn.backup(dst_conn)
            placeholders = ",".join("?" for _ in ENV_ONLY_SECRET_KEYS)
            dst_conn.execute(
                f"UPDATE app_settings SET value = '' WHERE key IN ({placeholders})",
                ENV_ONLY_SECRET_KEYS,
            )
            dst_conn.execute("DELETE FROM password_reset_tokens")
            dst_conn.commit()
            # Gene - Dec, 25, 2026: abort backup download if copied DB fails integrity_check
            integrity_ok, integrity_detail = verify_sqlite_integrity(dst_conn, quick=False)
            if not integrity_ok:
                raise HTTPException(
                    status_code=500,
                    detail=f"Backup integrity check failed: {integrity_detail}",
                )
        finally:
            dst_conn.close()
            src_conn.close()

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(bak_db, "data/myflo_help.db")
            if settings.media_dir.exists():
                for p in settings.media_dir.rglob("*"):
                    if p.is_file():
                        zf.write(p, f"data/media/{p.relative_to(settings.media_dir).as_posix()}")
    except Exception:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise

    return FileResponse(
        path=zip_path,
        media_type="application/zip",
        filename=f"myflo-help-backup-{ts}.zip",
        background=BackgroundTask(shutil.rmtree, tmpdir, True),
    )


# Gene - Dec, 25, 2026: expose SQLite WAL status, quick_check, storage sizes, disk space, and jobs to admins
@router.get("/studio/system-health")
def get_system_health(
    user=Depends(require_permission("settings.manage")),
    conn=Depends(get_db),
):
    """Return SQLite health, storage sizes, free disk space, uptime, and recent background jobs."""
    settings = get_settings()
    settings.ensure_directories()

    journal_row = conn.execute("PRAGMA journal_mode").fetchone()
    journal_mode = str(journal_row[0]) if journal_row else "unknown"
    integrity_ok, integrity_status = verify_sqlite_integrity(conn, quick=True)

    db_size_bytes = settings.db_path.stat().st_size if settings.db_path.is_file() else 0
    wal_path = settings.db_path.parent / f"{settings.db_path.name}-wal"
    wal_size_bytes = wal_path.stat().st_size if wal_path.is_file() else 0

    media_files_count = 0
    media_total_bytes = 0
    if settings.media_dir.exists():
        for p in settings.media_dir.rglob("*"):
            if p.is_file():
                media_files_count += 1
                try:
                    media_total_bytes += p.stat().st_size
                except OSError:
                    pass

    disk = shutil.disk_usage(str(settings.data_dir))
    active_jobs_count = conn.execute(
        "SELECT COUNT(*) FROM background_jobs WHERE status IN ('queued', 'running')"
    ).fetchone()[0]
    scoped_user_id = None if user.get("is_super_admin") else user["id"]
    recent_jobs = list_job_rows(conn, user_id=scoped_user_id, limit=5)

    return {
        "journal_mode": journal_mode,
        "integrity_ok": integrity_ok,
        "integrity_status": integrity_status,
        "db_size_bytes": int(db_size_bytes),
        "wal_size_bytes": int(wal_size_bytes),
        "media_files_count": int(media_files_count),
        "media_total_bytes": int(media_total_bytes),
        "disk_free_bytes": int(disk.free),
        "disk_total_bytes": int(disk.total),
        "process_uptime_seconds": round(max(0.0, time.monotonic() - _PROCESS_STARTED_AT), 1),
        "python_version": sys.version.split()[0],
        "active_jobs_count": int(active_jobs_count),
        "recent_jobs": recent_jobs,
    }


# Gene - Dec 26, 2026: Editorial triage endpoint to mark reader feedback open, resolved, or dismissed
class FeedbackTriageRequest(BaseModel):
    status: Literal["open", "resolved", "dismissed"]
    resolution_note: str = Field(default="", max_length=1000)


@router.patch("/studio/feedback/{feedback_id}")
def triage_feedback(
    feedback_id: int,
    body: FeedbackTriageRequest,
    request: Request,
    user=Depends(require_permission("articles.create_edit")),
    conn=Depends(get_db),
):
    row = conn.execute(
        """
        SELECT f.*, a.title AS article_title, a.audience AS article_audience
        FROM article_feedback f
        JOIN articles a ON a.id = f.article_id
        WHERE f.id = ?
        """,
        (feedback_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Feedback entry not found")
    if row["article_audience"] not in allowed_audiences_for_user(user):
        raise HTTPException(status_code=403, detail="Insufficient permissions for this document audience")

    now = utc_now_iso()
    resolved_at = now if body.status in ("resolved", "dismissed") else None
    resolved_by = user["id"] if body.status in ("resolved", "dismissed") else None
    note = body.resolution_note.strip()
    conn.execute(
        """
        UPDATE article_feedback
        SET status = ?, resolution_note = ?, resolved_at = ?, resolved_by = ?
        WHERE id = ?
        """,
        (body.status, note, resolved_at, resolved_by, feedback_id),
    )
    log_audit(
        conn,
        action="feedback.triage",
        entity_type="article",
        entity_id=row["article_id"],
        target_label=row["article_title"],
        summary=f"Marked feedback #{feedback_id} as {body.status}",
        user=user,
        request=request,
        details={"feedback_id": feedback_id, "status": body.status, "resolution_note": note},
    )
    updated = conn.execute("SELECT * FROM article_feedback WHERE id = ?", (feedback_id,)).fetchone()
    return dict(updated)
