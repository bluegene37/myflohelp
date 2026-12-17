# Gene - Dec 12, 2026: Optional Google Gemini AI standardization and grounded Q&A endpoints
from fastapi import APIRouter, Depends, HTTPException, Request
from ..auth import (
    allowed_audiences_for_user,
    ensure_can_access_audience,
    get_current_user_optional,
    require_permission,
    require_staff,
)
from ..database import get_db, save_article_content_and_sync, utc_now_iso
from ..models.schemas import AiStandardizeBatchRequest, AiStandardizeRequest, AskAiRequest
from ..rate_limit import ai_ask_limiter
from ..services.audit_service import log_audit
from ..services.gemini_service import (
    ask_knowledge_base_with_ai,
    get_gemini_config,
    is_ai_configured,
    standardize_article_with_ai,
)

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


@router.get("/status")
def ai_status(conn=Depends(get_db)):
    _, model = get_gemini_config(conn)
    return {"configured": is_ai_configured(conn), "model": model}


@router.post("/ask")
def ai_ask(body: AskAiRequest, request: Request, user=Depends(get_current_user_optional), conn=Depends(get_db)):
    # Gene - Dec 15, 2026: Rate-limit public AI requests to protect Gemini quota
    ai_ask_limiter.check(request)
    if not is_ai_configured(conn):
        raise HTTPException(status_code=503, detail="AI assistant is not configured yet.")
    allowed = allowed_audiences_for_user(user)
    try:
        return ask_knowledge_base_with_ai(conn, body.question, allowed)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI request failed: {exc}")


@router.post("/standardize/{article_id}")
def ai_standardize_article(
    article_id: int,
    body: AiStandardizeRequest,
    request: Request,
    # user=Depends(require_staff),
    user=Depends(require_permission("ai.standardize")),
    conn=Depends(get_db),
):
    row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Article not found")
    # Gene - Dec 15, 2026: Enforce audience permissions before checking AI availability or processing
    ensure_can_access_audience(user, row["audience"])

    if not is_ai_configured(conn):
        raise HTTPException(status_code=503, detail="Gemini API key is not configured in Settings.")

    try:
        proposal = standardize_article_with_ai(conn, row["title"], row["content_md"], row["audience"])
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI standardization failed: {exc}")

    if body.apply_revision:
        now = utc_now_iso()
        conn.execute(
            """
            UPDATE articles
            SET title = ?, summary = ?, doc_type = ?, audience = ?, updated_by_id = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                proposal["title"],
                proposal["summary"],
                proposal["suggested_doc_type"],
                proposal["suggested_audience"],
                user["id"],
                now,
                article_id,
            ),
        )
        save_article_content_and_sync(conn, article_id, proposal["content_md"])
        max_rev = conn.execute(
            "SELECT COALESCE(MAX(revision_number), 0) FROM article_revisions WHERE article_id = ?",
            (article_id,),
        ).fetchone()[0]
        conn.execute(
            """
            INSERT INTO article_revisions (
                article_id, revision_number, title, content_md,
                change_note, change_source, created_by, created_at
            ) VALUES (?, ?, ?, ?, 'Standardized with Gemini AI', 'ai_standardize', ?, ?)
            """,
            (article_id, max_rev + 1, proposal["title"], proposal["content_md"], user["id"], now),
        )
        # Gene - Dec 17, 2026: Record applied AI standardizations in audit trail
        log_audit(
            conn,
            action="ai.standardize",
            entity_type="article",
            entity_id=article_id,
            target_label=proposal["title"],
            summary=f"Applied Gemini AI standardization to '{proposal['title']}'",
            user=user,
            request=request,
            details={"revision": max_rev + 1},
        )

    return {"article_id": article_id, "applied": body.apply_revision, "proposal": proposal}


@router.post("/standardize-batch")
# def ai_standardize_batch(body: AiStandardizeBatchRequest, user=Depends(require_staff), conn=Depends(get_db)):
def ai_standardize_batch(body: AiStandardizeBatchRequest, request: Request, user=Depends(require_permission("ai.standardize")), conn=Depends(get_db)):
    if not is_ai_configured(conn):
        raise HTTPException(status_code=503, detail="Gemini API key is not configured in Settings.")

    results = []
    allowed = allowed_audiences_for_user(user)
    for aid in body.article_ids:
        row = conn.execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone()
        if not row:
            results.append({"article_id": aid, "ok": False, "error": "Not found"})
            continue
        if row["audience"] not in allowed:
            results.append({"article_id": aid, "ok": False, "error": "Insufficient permissions for this document audience"})
            continue
        try:
            proposal = standardize_article_with_ai(conn, row["title"], row["content_md"], row["audience"])
            if body.apply_revision:
                now = utc_now_iso()
                conn.execute(
                    "UPDATE articles SET title = ?, summary = ?, updated_by_id = ?, updated_at = ? WHERE id = ?",
                    (proposal["title"], proposal["summary"], user["id"], now, aid),
                )
                save_article_content_and_sync(conn, aid, proposal["content_md"])
                max_rev = conn.execute(
                    "SELECT COALESCE(MAX(revision_number), 0) FROM article_revisions WHERE article_id = ?",
                    (aid,),
                ).fetchone()[0]
                conn.execute(
                    """
                    INSERT INTO article_revisions (
                        article_id, revision_number, title, content_md,
                        change_note, change_source, created_by, created_at
                    ) VALUES (?, ?, ?, ?, 'Batch AI standardization', 'ai_standardize', ?, ?)
                    """,
                    (aid, max_rev + 1, proposal["title"], proposal["content_md"], user["id"], now),
                )
            results.append({"article_id": aid, "ok": True})
        except Exception as exc:
            results.append({"article_id": aid, "ok": False, "error": str(exc)})

    if body.apply_revision:
        applied_count = sum(1 for r in results if r.get("ok"))
        log_audit(
            conn,
            action="ai.standardize_batch",
            entity_type="article",
            target_label=f"Batch ({applied_count}/{len(body.article_ids)})",
            summary=f"Batch AI standardization applied to {applied_count} article(s)",
            user=user,
            request=request,
            details={"applied": applied_count, "total": len(body.article_ids)},
        )

    return {"results": results}
