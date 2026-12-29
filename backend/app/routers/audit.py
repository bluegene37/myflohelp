# Gene - Dec 17, 2026: Fast keyset-paginated Audit Trail and Email Delivery Logs API with CSV exports
import csv
from datetime import datetime, timedelta, timezone
import io
import json
import time
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from ..auth import (
    allowed_audiences_for_user,
    can_view_article,
    has_menu,
    has_permission,
    require_permission,
    require_staff,
    require_super_admin,
)
from ..database import get_db
from ..models.schemas import AuditPruneRequest
from ..services.audit_service import log_audit, sanitize_csv_cell

router = APIRouter(prefix="/api/v1", tags=["audit"])


def _build_audit_filters(
    q: str = "",
    action: str = "",
    entity_type: str = "",
    entity_id: str = "",
    status: str = "",
    actor_id: int | None = None,
    date_from: str = "",
    date_to: str = "",
    before_id: int | None = None,
) -> tuple[str, list]:
    clauses: list[str] = []
    params: list = []

    if before_id is not None:
        clauses.append("id < ?")
        params.append(before_id)
    if action.strip():
        clauses.append("action = ?")
        params.append(action.strip())
    if entity_type.strip():
        clauses.append("entity_type = ?")
        params.append(entity_type.strip())
    if entity_id.strip():
        clauses.append("entity_id = ?")
        params.append(entity_id.strip())
    if status.strip() in ("success", "failed"):
        clauses.append("status = ?")
        params.append(status.strip())
    if actor_id is not None:
        clauses.append("actor_id = ?")
        params.append(actor_id)
    if date_from.strip():
        clauses.append("created_at >= ?")
        params.append(f"{date_from.strip()}T00:00:00Z")
    if date_to.strip():
        clauses.append("created_at <= ?")
        params.append(f"{date_to.strip()}T23:59:59Z")
    if q.strip():
        term = f"%{q.strip()}%"
        clauses.append(
            "(actor_email LIKE ? OR actor_name LIKE ? OR action LIKE ? OR "
            "entity_type LIKE ? OR target_label LIKE ? OR summary LIKE ? OR ip_address LIKE ?)"
        )
        params.extend([term] * 7)

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where_sql, params


def _build_email_filters(
    q: str = "",
    status: str = "",
    template_key: str = "",
    date_from: str = "",
    date_to: str = "",
    before_id: int | None = None,
) -> tuple[str, list]:
    clauses: list[str] = []
    params: list = []

    if before_id is not None:
        clauses.append("id < ?")
        params.append(before_id)
    if status.strip() in ("sent", "failed"):
        clauses.append("status = ?")
        params.append(status.strip())
    if template_key.strip():
        clauses.append("template_key = ?")
        params.append(template_key.strip())
    if date_from.strip():
        clauses.append("created_at >= ?")
        params.append(f"{date_from.strip()}T00:00:00Z")
    if date_to.strip():
        clauses.append("created_at <= ?")
        params.append(f"{date_to.strip()}T23:59:59Z")
    if q.strip():
        term = f"%{q.strip()}%"
        clauses.append(
            "(recipient_email LIKE ? OR subject LIKE ? OR error_message LIKE ? OR "
            "actor_email LIKE ? OR related_label LIKE ? OR template_key LIKE ?)"
        )
        params.extend([term] * 6)

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where_sql, params


@router.get("/audit-logs")
def list_audit_logs(
    q: str = "",
    action: str = "",
    entity_type: str = "",
    entity_id: str = "",
    status: str = "",
    actor_id: int | None = None,
    date_from: str = "",
    date_to: str = "",
    before_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    user=Depends(require_permission("audit.view")),
    conn=Depends(get_db),
):
    t0 = time.perf_counter()
    where_sql, params = _build_audit_filters(
        q=q,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        status=status,
        actor_id=actor_id,
        date_from=date_from,
        date_to=date_to,
        before_id=before_id,
    )
    rows = conn.execute(
        f"""
        SELECT id, actor_id, actor_email, actor_name, actor_role,
               action, entity_type, entity_id, target_label, summary,
               status, ip_address, user_agent, details_json, created_at
        FROM audit_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT ?
        """,
        (*params, limit + 1),
    ).fetchall()

    has_more = len(rows) > limit
    page_rows = rows[:limit]
    items = []
    for r in page_rows:
        item = dict(r)
        try:
            item["details"] = json.loads(item.pop("details_json", "{}") or "{}")
        except json.JSONDecodeError:
            item["details"] = {}
        items.append(item)

    next_cursor = items[-1]["id"] if (has_more and items) else None
    query_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "items": items,
        "has_more": has_more,
        "next_cursor": next_cursor,
        "query_ms": query_ms,
    }


# Gene - Dec 22, 2026: Per-record Audit History API with strict per-entity RBAC and privacy scrubbing
ALLOWED_RECORD_ENTITY_TYPES = frozenset(
    {
        "article",
        "category",
        "template",
        "media",
        "release_note",
        # Gene - Dec, 23, 2026: Allow per-record audit drawer on Dev Playbook items
        "dev_playbook",
        # Gene - Dec 29, 2026: Allow per-record audit drawer on API Reference endpoints
        "api_catalog",
        "schema_scan_folder",
        "schema_scan",
        "email_template",
        "user",
        "access_level",
        "settings",
    }
)


def _authorize_record_history(conn, user: dict, entity_type: str, entity_id: str) -> None:
    if has_permission(user, "audit.view"):
        return

    if entity_type == "article":
        if not (has_menu(user, "articles") or has_menu(user, "workflows")):
            raise HTTPException(status_code=403, detail="Insufficient permissions to view article history")
        if entity_id.isdigit():
            row = conn.execute(
                "SELECT id, audience, status FROM articles WHERE id = ?",
                (int(entity_id),),
            ).fetchone()
            if row and not can_view_article(user, row):
                raise HTTPException(status_code=403, detail="Insufficient permissions for this document audience")
            if not row:
                latest = conn.execute(
                    "SELECT details_json FROM audit_logs WHERE entity_type = 'article' AND entity_id = ? ORDER BY id DESC LIMIT 1",
                    (entity_id,),
                ).fetchone()
                if latest:
                    try:
                        parsed = json.loads(latest["details_json"] or "{}")
                    except json.JSONDecodeError:
                        parsed = {}
                    aud = parsed.get("audience")
                    if aud and aud not in allowed_audiences_for_user(user):
                        raise HTTPException(status_code=403, detail="Insufficient permissions for this document audience")
        return

    if entity_type == "category":
        if not has_menu(user, "categories"):
            raise HTTPException(status_code=403, detail="Missing menu access: categories")
        return

    if entity_type == "template":
        if not has_menu(user, "templates"):
            raise HTTPException(status_code=403, detail="Missing menu access: templates")
        # Gene - Dec, 25, 2026: enforce audience visibility on template record history
        if entity_id.isdigit():
            trow = conn.execute("SELECT audience FROM article_templates WHERE id = ?", (int(entity_id),)).fetchone()
            if trow and trow["audience"] not in allowed_audiences_for_user(user):
                raise HTTPException(status_code=403, detail="Insufficient permissions for this template audience")
            # Gene - Dec 26, 2026: Check latest audit details when template was already deleted
            if not trow:
                latest = conn.execute(
                    "SELECT details_json FROM audit_logs WHERE entity_type = 'template' AND entity_id = ? ORDER BY id DESC LIMIT 1",
                    (entity_id,),
                ).fetchone()
                if latest:
                    try:
                        parsed = json.loads(latest["details_json"] or "{}")
                    except json.JSONDecodeError:
                        parsed = {}
                    aud = parsed.get("audience")
                    if aud and aud not in allowed_audiences_for_user(user):
                        raise HTTPException(status_code=403, detail="Insufficient permissions for this template audience")
        return

    if entity_type == "media":
        if not has_menu(user, "media"):
            raise HTTPException(status_code=403, detail="Missing menu access: media")
        # Gene - Dec, 25, 2026: enforce category audience visibility on media record history
        if entity_id.isdigit():
            mrow = conn.execute(
                """
                SELECT c.default_audience AS aud
                FROM media_assets m
                LEFT JOIN categories c ON c.id = m.category_id
                WHERE m.id = ?
                """,
                (int(entity_id),),
            ).fetchone()
            if mrow and mrow["aud"] and mrow["aud"] not in allowed_audiences_for_user(user):
                raise HTTPException(status_code=403, detail="Insufficient permissions for this media audience")
            # Gene - Dec 26, 2026: Check category audience recorded in audit trail when media was already deleted
            if not mrow:
                latest = conn.execute(
                    "SELECT details_json FROM audit_logs WHERE entity_type = 'media' AND entity_id = ? ORDER BY id DESC LIMIT 1",
                    (entity_id,),
                ).fetchone()
                if latest:
                    try:
                        parsed = json.loads(latest["details_json"] or "{}")
                    except json.JSONDecodeError:
                        parsed = {}
                    cat_id = parsed.get("category_id")
                    if cat_id is not None:
                        crow = conn.execute("SELECT default_audience FROM categories WHERE id = ?", (cat_id,)).fetchone()
                        if crow and crow["default_audience"] not in allowed_audiences_for_user(user):
                            raise HTTPException(status_code=403, detail="Insufficient permissions for this media audience")
        return

    if entity_type == "release_note":
        if not has_menu(user, "release_notes"):
            raise HTTPException(status_code=403, detail="Missing menu access: release_notes")
        return

    # Gene - Dec, 23, 2026: Check dev_playbook menu before serving playbook audit history
    if entity_type == "dev_playbook":
        if not has_menu(user, "dev_playbook"):
            raise HTTPException(status_code=403, detail="Missing menu access: dev_playbook")
        return

    # Gene - Dec 29, 2026: Check api_catalog menu before serving API Reference audit history
    if entity_type == "api_catalog":
        if not has_menu(user, "api_catalog"):
            raise HTTPException(status_code=403, detail="Missing menu access: api_catalog")
        return

    if entity_type in ("schema_scan_folder", "schema_scan"):
        if not has_menu(user, "schema_map"):
            raise HTTPException(status_code=403, detail="Missing menu access: schema_map")
        return

    if entity_type == "email_template":
        if not has_menu(user, "email_templates"):
            raise HTTPException(status_code=403, detail="Missing menu access: email_templates")
        return

    if entity_type == "user":
        if not (has_permission(user, "users.view") or has_permission(user, "users.manage")):
            raise HTTPException(status_code=403, detail="Insufficient permissions to view user history")
        return

    if entity_type == "access_level":
        if not user.get("is_super_admin"):
            raise HTTPException(status_code=403, detail="Super Admin access required")
        return

    if entity_type == "settings":
        if not has_permission(user, "settings.manage"):
            raise HTTPException(status_code=403, detail="Missing required permission: settings.manage")
        return

    raise HTTPException(status_code=403, detail="Insufficient permissions to view record history")


@router.get("/audit-logs/record/{entity_type}/{entity_id}")
def get_record_audit_history(
    entity_type: str,
    entity_id: str,
    before_id: int | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    clean_type = entity_type.strip().lower()
    if clean_type not in ALLOWED_RECORD_ENTITY_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported record type: {clean_type}")
    clean_id = entity_id.strip()[:80]
    if not clean_id:
        raise HTTPException(status_code=400, detail="Record ID is required")

    _authorize_record_history(conn, user, clean_type, clean_id)
    can_view_global = has_permission(user, "audit.view")

    is_settings_all = clean_type == "settings" and clean_id in ("_all", "all", "site")
    if is_settings_all:
        # Gene - Dec 26, 2026: Hide Super-Admin-only env_config path changes from non-Super-Admin settings history viewers
        if user.get("is_super_admin"):
            count_sql = "SELECT COUNT(*) FROM audit_logs WHERE entity_type = 'settings'"
            where_sql = "WHERE entity_type = 'settings'"
        else:
            count_sql = "SELECT COUNT(*) FROM audit_logs WHERE entity_type = 'settings' AND action != 'settings.env_config_update'"
            where_sql = "WHERE entity_type = 'settings' AND action != 'settings.env_config_update'"
        count_params: tuple = ()
        query_params: list = []
    else:
        count_sql = "SELECT COUNT(*) FROM audit_logs WHERE entity_type = ? AND entity_id = ?"
        count_params = (clean_type, clean_id)
        where_sql = "WHERE entity_type = ? AND entity_id = ?"
        query_params = [clean_type, clean_id]

    if before_id is not None:
        where_sql += " AND id < ?"
        query_params.append(before_id)

    total = int(conn.execute(count_sql, count_params).fetchone()[0])
    rows = conn.execute(
        f"""
        SELECT id, actor_id, actor_email, actor_name, actor_role,
               action, entity_type, entity_id, target_label, summary,
               status, ip_address, user_agent, details_json, created_at
        FROM audit_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT ?
        """,
        (*query_params, limit + 1),
    ).fetchall()

    has_more = len(rows) > limit
    page_rows = rows[:limit]
    items = []
    for r in page_rows:
        item = dict(r)
        try:
            details = json.loads(item.pop("details_json", "{}") or "{}")
            if not isinstance(details, dict):
                details = {}
        except json.JSONDecodeError:
            details = {}
        item["details"] = details
        raw_changes = details.get("changes")
        item["changes"] = raw_changes if isinstance(raw_changes, list) else []
        if not can_view_global:
            item.pop("ip_address", None)
            item.pop("user_agent", None)
        items.append(item)

    next_cursor = items[-1]["id"] if (has_more and items) else None
    return {
        "entity_type": clean_type,
        "entity_id": clean_id,
        "items": items,
        "total": total,
        "has_more": has_more,
        "next_cursor": next_cursor,
        "can_view_global_audit": can_view_global,
    }


@router.get("/audit-logs/export")
def export_audit_logs_csv(
    q: str = "",
    action: str = "",
    entity_type: str = "",
    entity_id: str = "",
    status: str = "",
    actor_id: int | None = None,
    date_from: str = "",
    date_to: str = "",
    user=Depends(require_permission("audit.view")),
    conn=Depends(get_db),
):
    where_sql, params = _build_audit_filters(
        q=q,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        status=status,
        actor_id=actor_id,
        date_from=date_from,
        date_to=date_to,
    )
    rows = conn.execute(
        f"""
        SELECT id, created_at, actor_email, actor_name, actor_role,
               action, entity_type, entity_id, target_label, summary,
               status, ip_address, details_json
        FROM audit_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT 10000
        """,
        params,
    ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id",
        "created_at",
        "actor_email",
        "actor_name",
        "actor_role",
        "action",
        "entity_type",
        "entity_id",
        "target_label",
        "summary",
        "status",
        "ip_address",
        "details_json",
    ])
    for r in rows:
        writer.writerow([
            r["id"],
            sanitize_csv_cell(r["created_at"]),
            sanitize_csv_cell(r["actor_email"]),
            sanitize_csv_cell(r["actor_name"]),
            sanitize_csv_cell(r["actor_role"]),
            sanitize_csv_cell(r["action"]),
            sanitize_csv_cell(r["entity_type"]),
            sanitize_csv_cell(r["entity_id"]),
            sanitize_csv_cell(r["target_label"]),
            sanitize_csv_cell(r["summary"]),
            sanitize_csv_cell(r["status"]),
            sanitize_csv_cell(r["ip_address"]),
            sanitize_csv_cell(r["details_json"]),
        ])

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="myflo-audit-logs.csv"'},
    )


@router.post("/audit-logs/prune")
def prune_audit_logs(
    body: AuditPruneRequest,
    request: Request,
    user=Depends(require_super_admin),
    conn=Depends(get_db),
):
    cutoff_iso = (datetime.now(timezone.utc) - timedelta(days=body.older_than_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cur = conn.execute("DELETE FROM audit_logs WHERE created_at < ?", (cutoff_iso,))
    deleted = int(cur.rowcount or 0)
    log_audit(
        conn,
        action="audit.prune",
        entity_type="audit_log",
        target_label=f"Older than {body.older_than_days} days",
        summary=f"Pruned {deleted} audit log record(s) before {cutoff_iso}",
        user=user,
        request=request,
        details={"deleted": deleted, "older_than_days": body.older_than_days, "cutoff": cutoff_iso},
    )
    return {"ok": True, "deleted": deleted, "cutoff": cutoff_iso}


@router.get("/email-logs")
def list_email_logs(
    q: str = "",
    status: str = "",
    template_key: str = "",
    date_from: str = "",
    date_to: str = "",
    before_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    user=Depends(require_permission("email_logs.view")),
    conn=Depends(get_db),
):
    t0 = time.perf_counter()
    where_sql, params = _build_email_filters(
        q=q,
        status=status,
        template_key=template_key,
        date_from=date_from,
        date_to=date_to,
        before_id=before_id,
    )
    # rows = conn.execute(
    #     f"""
    #     SELECT id, template_key, recipient_email, subject, status, error_message,
    #            smtp_host, smtp_port, from_email, actor_id, actor_email, actor_name,
    #            related_entity_type, related_entity_id, related_label,
    #            body_preview, duration_ms, ip_address, created_at
    #     FROM email_logs
    #     {where_sql}
    #     ORDER BY id DESC
    #     LIMIT ?
    #     """,
    #     (*params, limit + 1),
    # ).fetchall()
    # Gene - Dec, 17, 2026: Include webhook delivery_event and provider_message_id in email log rows
    rows = conn.execute(
        f"""
        SELECT id, template_key, recipient_email, subject, status, error_message,
               smtp_host, smtp_port, from_email, provider_message_id, delivery_event,
               actor_id, actor_email, actor_name,
               related_entity_type, related_entity_id, related_label,
               body_preview, duration_ms, ip_address, created_at
        FROM email_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT ?
        """,
        (*params, limit + 1),
    ).fetchall()

    has_more = len(rows) > limit
    items = [dict(r) for r in rows[:limit]]
    next_cursor = items[-1]["id"] if (has_more and items) else None

    summary = None
    if before_id is None:
        now_dt = datetime.now(timezone.utc)
        cutoff_24h = (now_dt - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        cutoff_30d = (now_dt - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        s_row = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN created_at >= ? AND status = 'sent' THEN 1 ELSE 0 END), 0) AS sent_24h,
                COALESCE(SUM(CASE WHEN created_at >= ? AND status = 'failed' THEN 1 ELSE 0 END), 0) AS failed_24h,
                COALESCE(SUM(CASE WHEN status = 'sent' THEN 1 ELSE 0 END), 0) AS sent_30d,
                COALESCE(SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END), 0) AS failed_30d
            FROM email_logs
            WHERE created_at >= ?
            """,
            (cutoff_24h, cutoff_24h, cutoff_30d),
        ).fetchone()
        summary = {
            "sent_24h": int(s_row["sent_24h"] or 0),
            "failed_24h": int(s_row["failed_24h"] or 0),
            "sent_30d": int(s_row["sent_30d"] or 0),
            "failed_30d": int(s_row["failed_30d"] or 0),
        }

    query_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "items": items,
        "has_more": has_more,
        "next_cursor": next_cursor,
        "query_ms": query_ms,
        "summary": summary,
    }


@router.get("/email-logs/export")
def export_email_logs_csv(
    q: str = "",
    status: str = "",
    template_key: str = "",
    date_from: str = "",
    date_to: str = "",
    user=Depends(require_permission("email_logs.view")),
    conn=Depends(get_db),
):
    where_sql, params = _build_email_filters(
        q=q,
        status=status,
        template_key=template_key,
        date_from=date_from,
        date_to=date_to,
    )
    rows = conn.execute(
        f"""
        SELECT id, created_at, status, template_key, recipient_email, subject,
               from_email, smtp_host, smtp_port, actor_email, related_entity_type,
               related_label, duration_ms, error_message, ip_address
        FROM email_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT 10000
        """,
        params,
    ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id",
        "created_at",
        "status",
        "template_key",
        "recipient_email",
        "subject",
        "from_email",
        "smtp_host",
        "smtp_port",
        "actor_email",
        "related_entity_type",
        "related_label",
        "duration_ms",
        "error_message",
        "ip_address",
    ])
    for r in rows:
        writer.writerow([
            r["id"],
            sanitize_csv_cell(r["created_at"]),
            sanitize_csv_cell(r["status"]),
            sanitize_csv_cell(r["template_key"]),
            sanitize_csv_cell(r["recipient_email"]),
            sanitize_csv_cell(r["subject"]),
            sanitize_csv_cell(r["from_email"]),
            sanitize_csv_cell(r["smtp_host"]),
            r["smtp_port"],
            sanitize_csv_cell(r["actor_email"]),
            sanitize_csv_cell(r["related_entity_type"]),
            sanitize_csv_cell(r["related_label"]),
            r["duration_ms"],
            sanitize_csv_cell(r["error_message"]),
            sanitize_csv_cell(r["ip_address"]),
        ])

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="myflo-email-logs.csv"'},
    )


# Gene - Dec, 17, 2026: Super Admin pruning endpoint for old email delivery logs
@router.post("/email-logs/prune")
def prune_email_logs(
    body: AuditPruneRequest,
    request: Request,
    user=Depends(require_super_admin),
    conn=Depends(get_db),
):
    cutoff_iso = (datetime.now(timezone.utc) - timedelta(days=body.older_than_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cur = conn.execute("DELETE FROM email_logs WHERE created_at < ?", (cutoff_iso,))
    deleted = int(cur.rowcount or 0)
    log_audit(
        conn,
        action="email_logs.prune",
        entity_type="email_log",
        target_label=f"Older than {body.older_than_days} days",
        summary=f"Pruned {deleted} email log record(s) before {cutoff_iso}",
        user=user,
        request=request,
        details={"deleted": deleted, "older_than_days": body.older_than_days, "cutoff": cutoff_iso},
    )
    return {"ok": True, "deleted": deleted, "cutoff": cutoff_iso}
