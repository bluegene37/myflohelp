# Gene - Dec 12, 2026: Article feedback, staff studio analytics, settings, and hot SQLite backup endpoints
from datetime import datetime, timezone
import io
import os
import sqlite3
import tempfile
import zipfile
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from ..auth import can_view_article, get_current_user_optional, require_roles, require_staff
from ..config import get_settings
from ..database import get_db, utc_now_iso
from ..models.schemas import FeedbackCreateRequest, SettingsUpdateRequest
from ..rate_limit import feedback_limiter
from ..services.gemini_service import get_gemini_config

router = APIRouter(prefix="/api/v1", tags=["feedback-settings"])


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


@router.get("/studio/analytics")
def studio_analytics(user=Depends(require_staff), conn=Depends(get_db)):
    status_rows = conn.execute(
        "SELECT status, COUNT(*) AS cnt FROM articles GROUP BY status"
    ).fetchall()
    status_counts = {r["status"]: r["cnt"] for r in status_rows}

    aud_rows = conn.execute(
        "SELECT audience, COUNT(*) AS cnt FROM articles WHERE status != 'archived' GROUP BY audience"
    ).fetchall()
    audience_counts = {r["audience"]: r["cnt"] for r in aud_rows}

    media_row = conn.execute(
        "SELECT COUNT(*) AS unique_files, COALESCE(SUM(size_bytes), 0) AS total_bytes FROM media_assets"
    ).fetchone()
    img_refs = conn.execute(
        "SELECT COALESCE(SUM(image_count), 0) AS imported_refs FROM import_items"
    ).fetchone()

    fb_summary = conn.execute(
        "SELECT COUNT(*) AS total_reviews, COALESCE(AVG(rating), 0) AS avg_rating FROM article_feedback"
    ).fetchone()

    recent_feedback = conn.execute(
        """
        SELECT f.*, a.title AS article_title, a.slug AS article_slug
        FROM article_feedback f
        JOIN articles a ON a.id = f.article_id
        ORDER BY f.id DESC LIMIT 12
        """
    ).fetchall()

    low_rated = conn.execute(
        """
        SELECT a.id, a.slug, a.title, COUNT(f.id) AS reviews, ROUND(AVG(f.rating), 2) AS avg_rating
        FROM articles a
        JOIN article_feedback f ON f.article_id = a.id
        GROUP BY a.id
        HAVING avg_rating < 3.5
        ORDER BY avg_rating ASC, reviews DESC LIMIT 10
        """
    ).fetchall()

    zero_searches = conn.execute(
        """
        SELECT query, COUNT(*) AS hits, MAX(created_at) AS last_searched
        FROM search_logs
        WHERE result_count = 0
        GROUP BY LOWER(query)
        ORDER BY hits DESC LIMIT 12
        """
    ).fetchall()

    return {
        "status_counts": status_counts,
        "audience_counts": audience_counts,
        "media": {
            "unique_assets": media_row["unique_files"],
            "total_bytes": media_row["total_bytes"],
            "imported_image_refs": img_refs["imported_refs"],
        },
        "feedback": {
            "total": fb_summary["total_reviews"],
            "avg_rating": round(float(fb_summary["avg_rating"]), 2) if fb_summary["total_reviews"] else 0.0,
            "recent": [dict(r) for r in recent_feedback],
            "low_rated": [dict(r) for r in low_rated],
        },
        "zero_result_searches": [dict(r) for r in zero_searches],
    }


@router.get("/settings")
def get_app_settings(user=Depends(require_roles("admin")), conn=Depends(get_db)):
    rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    kv = {r["key"]: r["value"] for r in rows}
    api_key, model = get_gemini_config(conn)
    masked_key = f"...{api_key[-4:]}" if len(api_key) >= 4 else ("set" if api_key else "")
    return {
        "site_name": kv.get("site_name", "myFLO Help Center"),
        "support_email": kv.get("support_email", "support@myflo.com.au"),
        "support_phone": kv.get("support_phone", "02 9146 6210"),
        "gemini_model": model,
        "gemini_configured": bool(api_key),
        "gemini_key_masked": masked_key,
    }


@router.patch("/settings")
def update_app_settings(body: SettingsUpdateRequest, user=Depends(require_roles("admin")), conn=Depends(get_db)):
    now = utc_now_iso()
    updates = {
        "site_name": body.site_name,
        "support_email": body.support_email,
        "support_phone": body.support_phone,
        "gemini_model": body.gemini_model,
    }
    if body.gemini_api_key is not None:
        updates["gemini_api_key"] = body.gemini_api_key.strip()

    for k, v in updates.items():
        if v is not None:
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (k, v, now),
            )
    return get_app_settings(user=user, conn=conn)


@router.get("/studio/backup")
def download_portable_backup(user=Depends(require_roles("admin"))):
    """Create a hot online SQLite backup + media folder zip for one-click server migration."""
    settings = get_settings()
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    buf = io.BytesIO()

    with tempfile.TemporaryDirectory(prefix="myflo_bak_") as tmpdir:
        bak_db = os.path.join(tmpdir, "myflo_help.db")
        src_conn = sqlite3.connect(str(settings.db_path), timeout=15.0)
        dst_conn = sqlite3.connect(bak_db)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
            src_conn.close()

        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(bak_db, "data/myflo_help.db")
            if settings.media_dir.exists():
                for p in settings.media_dir.rglob("*"):
                    if p.is_file():
                        zf.write(p, f"data/media/{p.relative_to(settings.media_dir).as_posix()}")

    return Response(
        content=buf.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="myflo-help-backup-{ts}.zip"'},
    )
