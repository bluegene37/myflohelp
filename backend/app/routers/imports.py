# Gene - Dec 12, 2026: Single/bulk upload, local folder archive scanner, and Triage Queue endpoints
import os
from pathlib import Path
from typing import Any
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
# Gene - Dec, 25, 2026: return 202 JSONResponse when async_mode=true queues a background job
from fastapi.responses import JSONResponse
# Gene - Dec, 25, 2026: offload heavy sync ingestion off the asyncio event loop
from starlette.concurrency import run_in_threadpool
from ..auth import (
    allowed_audiences_for_user,
    ensure_can_access_audience,
    has_permission,
    require_menu,
    require_permission,
    require_roles,
    require_staff,
)
from ..config import get_settings
from ..database import get_db, sync_article_fts, utc_now_iso
from ..models.schemas import ScanFolderRequest, TriageBulkActionRequest
from ..services.audit_service import log_audit
# from ..services.import_pipeline import SUPPORTED_EXTENSIONS, ingest_files_into_triage
# Gene - Dec, 25, 2026: import magic-byte validator and background job runner
from ..services.import_pipeline import SUPPORTED_EXTENSIONS, ingest_files_into_triage, validate_document_magic
from ..services.job_runner import submit_background_job
# Gene - Dec 21, 2026: support DB-overridden import scan root from Super Admin settings
from ..services.runtime_config import resolve_folder_scan_enabled, resolve_import_scan_root

router = APIRouter(prefix="/api/v1/imports", tags=["imports"])
# Gene - Dec, 17, 2026: Bound uploaded document sizes per file and per batch
MAX_IMPORT_FILE_BYTES = 50 * 1024 * 1024
MAX_IMPORT_TOTAL_BYTES = 150 * 1024 * 1024


# @router.post("/upload")
# async def upload_documents(
#     request: Request,
#     files: list[UploadFile] = File(...),
#     batch_name: str = Form(default=""),
#     fallback_year: int | None = Form(default=None),
#     user=Depends(require_permission("imports.upload")),
#     conn=Depends(get_db),
# ):
# Gene - Dec, 25, 2026: support opt-in async_mode=true for large upload batches behind IIS ARR
@router.post("/upload")
async def upload_documents(
    request: Request,
    files: list[UploadFile] = File(...),
    batch_name: str = Form(default=""),
    fallback_year: int | None = Form(default=None),
    async_mode: bool = Query(default=False),
    user=Depends(require_permission("imports.upload")),
    conn=Depends(get_db),
):
    # payload: list[tuple[str, bytes]] = []
    # for f in files:
    #     raw = await f.read()
    #     if raw and f.filename:
    #         payload.append((f.filename, raw))
    # if not payload:
    #     raise HTTPException(status_code=400, detail="No valid files uploaded")
    #
    # name = batch_name.strip() or f"Upload ({len(payload)} file{'s' if len(payload) != 1 else ''})"
    # result = ingest_files_into_triage(
    #     conn=conn,
    #     files_payload=payload,
    #     batch_name=name,
    #     source_type="upload",
    #     user_id=user["id"],
    #     fallback_year=fallback_year,
    # )
    # Gene - Dec, 17, 2026: Enforce per-file and total upload byte caps before ingesting
    payload: list[tuple[str, bytes]] = []
    total_bytes = 0
    for f in files:
        raw = await f.read(MAX_IMPORT_FILE_BYTES + 1)
        if len(raw) > MAX_IMPORT_FILE_BYTES:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds the 50 MB limit")
        total_bytes += len(raw)
        if total_bytes > MAX_IMPORT_TOTAL_BYTES:
            raise HTTPException(status_code=413, detail="Total upload batch exceeds the 150 MB limit")
        if raw and f.filename:
            # Gene - Dec, 25, 2026: reject spoofed file signatures upfront before ingestion
            try:
                validate_document_magic(f.filename, raw)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc))
            payload.append((f.filename, raw))
    if not payload:
        raise HTTPException(status_code=400, detail="No valid files uploaded")

    name = batch_name.strip() or f"Upload ({len(payload)} file{'s' if len(payload) != 1 else ''})"
    caller_audiences = allowed_audiences_for_user(user)
    # Gene - Dec, 25, 2026: run document upload ingestion on background job queue when async_mode=true
    if async_mode:
        user_snapshot = dict(user)

        def _upload_worker(job_conn, report):
            report(10, "parsing", f"Converting and importing {len(payload)} uploaded file(s)...")
            job_res = ingest_files_into_triage(
                conn=job_conn,
                files_payload=payload,
                batch_name=name,
                source_type="upload",
                user_id=user_snapshot["id"],
                fallback_year=fallback_year,
                allowed_audiences=caller_audiences,
                progress_callback=report,
            )
            log_audit(
                job_conn,
                action="import.upload",
                entity_type="import",
                entity_id=job_res.get("batch_id", ""),
                target_label=name,
                summary=f"Uploaded '{name}' ({job_res.get('processed_files', 0)} processed, {job_res.get('failed_files', 0)} failed)",
                user=user_snapshot,
                request=None,
                details={"processed_files": job_res.get("processed_files", 0), "failed_files": job_res.get("failed_files", 0)},
            )
            return job_res

        job = submit_background_job("import_upload", name, user["id"], _upload_worker)
        return JSONResponse({"job_id": job["id"], "status": job["status"], "job": job}, status_code=202)

    try:
        # Gene - Dec, 25, 2026: run document parsing in threadpool so concurrent requests stay responsive
        result = await run_in_threadpool(
            ingest_files_into_triage,
            conn=conn,
            files_payload=payload,
            batch_name=name,
            source_type="upload",
            user_id=user["id"],
            fallback_year=fallback_year,
            allowed_audiences=caller_audiences,
        )
    except ValueError as exc:
        # raise HTTPException(status_code=413, detail=str(exc))
        # Gene - Dec, 25, 2026: return 413 for size/count limits and 400 for invalid archive/file signatures
        msg = str(exc)
        code = 413 if "exceeds" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg)
    # Gene - Dec 17, 2026: Record document import and triage actions in audit trail
    log_audit(
        conn,
        action="import.upload",
        entity_type="import",
        entity_id=result.get("batch_id", ""),
        target_label=name,
        summary=f"Uploaded '{name}' ({result.get('processed_files', 0)} processed, {result.get('failed_files', 0)} failed)",
        user=user,
        request=request,
        details={"processed_files": result.get("processed_files", 0), "failed_files": result.get("failed_files", 0)},
    )
    return result


# @router.post("/scan-folder")
# def scan_local_folder(
#     body: ScanFolderRequest,
#     request: Request,
#     user=Depends(require_permission("imports.scan_folder")),
#     conn=Depends(get_db),
# ):
# Gene - Dec, 25, 2026: support opt-in async_mode=true for folder archive scans
@router.post("/scan-folder")
def scan_local_folder(
    body: ScanFolderRequest,
    request: Request,
    async_mode: bool = Query(default=False),
    user=Depends(require_permission("imports.scan_folder")),
    conn=Depends(get_db),
):
    settings = get_settings()
    # Gene - Dec, 22, 2026: Vercel check removed; web20 uses production scan root policy below
    # if settings.is_vercel:
    #     # Gene - Dec 14, 2026: Serverless deployment has no access to local host folders
    #     raise HTTPException(
    #         status_code=400,
    #         detail="Local server folder scanning is unavailable in serverless staging. Upload individual files or a .zip archive instead.",
    #     )
    # Gene - Dec 15, 2026: Disable arbitrary server filesystem scanning in production unless allowlisted root is configured
    if not resolve_folder_scan_enabled(conn, settings):
        raise HTTPException(
            status_code=403,
            detail="Local server folder scanning is disabled in production. Upload individual files or a .zip archive instead.",
        )
    root = Path(body.folder_path).expanduser().resolve()
    scan_root = resolve_import_scan_root(conn, settings)
    if scan_root:
        allowed_root = Path(scan_root).expanduser().resolve()
        if root != allowed_root and allowed_root not in root.parents:
            raise HTTPException(status_code=403, detail="Folder path is outside the allowed import directory")
    if not root.exists() or not root.is_dir():
        raise HTTPException(status_code=400, detail="Folder path does not exist or is not a directory")

    iterator = root.rglob("*") if body.include_subfolders else root.glob("*")
    payload: list[tuple[str, bytes]] = []
    # Gene - Dec, 25, 2026: cap per-file and total folder scan bytes before reading files into RAM
    total_scan_bytes = 0
    for p in iterator:
        if not p.is_file():
            continue
        if p.name.startswith("~$"):
            continue
        if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        try:
            fsize = p.stat().st_size
        except OSError:
            continue
        if fsize > MAX_IMPORT_FILE_BYTES:
            continue
        if total_scan_bytes + fsize > MAX_IMPORT_TOTAL_BYTES:
            break
        rel = os.path.relpath(p, root)
        # Preserve parent year folder name if scanning a specific year folder like ...\2026
        if root.name.isdigit() and len(root.name) == 4:
            rel = os.path.join(root.name, rel)
        payload.append((rel, p.read_bytes()))
        total_scan_bytes += fsize
        if len(payload) >= body.limit:
            break

    if not payload:
        raise HTTPException(status_code=400, detail="No supported documents (.docx, .md, .pdf, .html) found in folder")

    batch_name = (body.batch_name or "").strip() or f"Folder Scan: {root.name}"
    caller_audiences = allowed_audiences_for_user(user)
    # Gene - Dec, 25, 2026: run folder ingestion via background job when async_mode=true
    if async_mode:
        user_snapshot = dict(user)

        def _folder_worker(job_conn, report):
            report(10, "parsing", f"Importing {len(payload)} file(s) from {root.name}...")
            job_res = ingest_files_into_triage(
                conn=job_conn,
                files_payload=payload,
                batch_name=batch_name,
                source_type="folder_scan",
                user_id=user_snapshot["id"],
                allowed_audiences=caller_audiences,
                progress_callback=report,
            )
            log_audit(
                job_conn,
                action="import.scan_folder",
                entity_type="import",
                entity_id=job_res.get("batch_id", ""),
                target_label=batch_name,
                summary=f"Scanned folder '{root.name}' ({job_res.get('processed_files', 0)} processed)",
                user=user_snapshot,
                request=None,
                details={"folder": str(root), "processed_files": job_res.get("processed_files", 0)},
            )
            return job_res

        job = submit_background_job("import_folder_scan", batch_name, user["id"], _folder_worker)
        return JSONResponse({"job_id": job["id"], "status": job["status"], "job": job}, status_code=202)

    result = ingest_files_into_triage(
        conn=conn,
        files_payload=payload,
        batch_name=batch_name,
        source_type="folder_scan",
        user_id=user["id"],
        allowed_audiences=caller_audiences,
    )
    log_audit(
        conn,
        action="import.scan_folder",
        entity_type="import",
        entity_id=result.get("batch_id", ""),
        target_label=batch_name,
        summary=f"Scanned folder '{root.name}' ({result.get('processed_files', 0)} processed)",
        user=user,
        request=request,
        details={"folder": str(root), "processed_files": result.get("processed_files", 0)},
    )
    return result


@router.get("/batches")
def list_import_batches(user=Depends(require_staff), conn=Depends(get_db)):
    rows = conn.execute(
        """
        SELECT b.*, u.full_name AS created_by_name
        FROM import_batches b
        LEFT JOIN users u ON u.id = b.created_by
        ORDER BY b.id DESC LIMIT 50
        """
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/triage")
def list_triage_items(
    year: int | None = None,
    sent_only: bool = False,
    duplicates_only: bool = False,
    audience: str | None = None,
    batch_id: int | None = None,
    q: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    # user=Depends(require_staff),
    user=Depends(require_menu("triage")),
    conn=Depends(get_db),
):
    allowed = allowed_audiences_for_user(user)
    if audience and audience not in allowed:
        return {"items": [], "total": 0, "page": page, "limit": limit}
    aud_placeholders = ",".join("?" for _ in allowed)

    # Gene - Dec 15, 2026: Scope triage queue strictly to the caller's permitted audiences
    where = ["a.status = 'triage'", f"a.audience IN ({aud_placeholders})"]
    params: list[Any] = [*allowed]

    if year:
        where.append("COALESCE(ii.source_year, a.source_year) = ?")
        params.append(year)
    if sent_only:
        where.append("ii.is_sent_copy = 1")
    if duplicates_only:
        # Gene - Dec 26, 2026: Scope duplicate cluster subquery to active triage rows in caller's allowed audiences
        where.append(
            f"(ii.similar_article_id IS NOT NULL OR (ii.cluster_key != '' AND ii.cluster_key IN ("
            f"SELECT ii2.cluster_key FROM import_items ii2 JOIN articles a2 ON a2.id = ii2.article_id "
            f"WHERE a2.status = 'triage' AND a2.audience IN ({aud_placeholders}) AND ii2.cluster_key != '' "
            f"GROUP BY ii2.cluster_key HAVING COUNT(*) > 1)))"
        )
        params.extend(allowed)
    if audience:
        where.append("a.audience = ?")
        params.append(audience)
    if batch_id:
        where.append("ii.batch_id = ?")
        params.append(batch_id)
    if q.strip():
        like = f"%{q.strip()}%"
        where.append("(a.title LIKE ? OR ii.original_filename LIKE ? OR ii.cluster_key LIKE ?)")
        params.extend([like, like, like])

    where_sql = " AND ".join(where)
    total = conn.execute(
        f"""
        SELECT COUNT(*)
        FROM articles a
        LEFT JOIN import_items ii ON ii.article_id = a.id
        WHERE {where_sql}
        """,
        params,
    ).fetchone()[0]

    offset = (page - 1) * limit
    rows = conn.execute(
        f"""
        SELECT a.id AS article_id, a.slug, a.title, a.summary, a.audience, a.doc_type,
               a.category_id, COALESCE(c.name, 'General') AS category_name,
               COALESCE(ii.source_year, a.source_year) AS source_year,
               ii.id AS import_item_id, ii.batch_id, ii.original_filename, ii.relative_path,
               ii.is_sent_copy, ii.cluster_key, ii.similarity_score, ii.similar_article_id,
               ii.image_count, ii.created_at,
               sim.title AS similar_article_title, sim.slug AS similar_article_slug, sim.status AS similar_article_status
        FROM articles a
        LEFT JOIN import_items ii ON ii.article_id = a.id
        LEFT JOIN categories c ON c.id = a.category_id
        LEFT JOIN articles sim ON sim.id = ii.similar_article_id
        WHERE {where_sql}
        ORDER BY ii.cluster_key ASC, COALESCE(ii.source_year, a.source_year) DESC, a.id DESC
        LIMIT ? OFFSET ?
        """,
        (*params, limit, offset),
    ).fetchall()

    # Include cluster sizes so UI can show "3 variants in cluster" badge
    cluster_counts_rows = conn.execute(
        f"""
        SELECT ii.cluster_key, COUNT(*) AS cnt
        FROM import_items ii
        JOIN articles a ON a.id = ii.article_id
        WHERE a.status = 'triage' AND a.audience IN ({aud_placeholders}) AND ii.cluster_key != ''
        GROUP BY ii.cluster_key
        """,
        (*allowed,),
    ).fetchall()
    cluster_counts = {r["cluster_key"]: r["cnt"] for r in cluster_counts_rows}

    items = []
    for r in rows:
        d = dict(r)
        d["cluster_count"] = cluster_counts.get(d.get("cluster_key") or "", 1)
        items.append(d)

    return {"items": items, "total": total, "page": page, "limit": limit}


@router.post("/triage/bulk-action")
def triage_bulk_action(body: TriageBulkActionRequest, request: Request, user=Depends(require_staff), conn=Depends(get_db)):
    needed = (
        "articles.delete"
        if body.action == "delete"
        else ("articles.publish" if body.action in ("publish", "archive", "supersede") else "articles.create_edit")
    )
    if not has_permission(user, needed):
        raise HTTPException(status_code=403, detail=f"Missing required permission: {needed}")
    now = utc_now_iso()
    placeholders = ",".join("?" for _ in body.article_ids)

    # Gene - Dec 15, 2026: Enforce audience permissions and restrict permanent deletion to admin/editor
    target_rows = conn.execute(
        f"SELECT id, audience FROM articles WHERE id IN ({placeholders})",
        body.article_ids,
    ).fetchall()
    for target in target_rows:
        ensure_can_access_audience(user, target["audience"])

    if body.action == "delete":
        # Gene - Dec, 16, 2026: Deletion is now governed by articles.delete permission above
        # if user["role"] not in ("admin", "editor"):
        #     raise HTTPException(status_code=403, detail="Only admins and editors can permanently delete articles")
        conn.execute(f"DELETE FROM articles WHERE id IN ({placeholders})", body.article_ids)
        for aid in body.article_ids:
            conn.execute("DELETE FROM articles_fts WHERE article_id = ?", (str(aid),))
        log_audit(
            conn,
            action="import.triage_bulk",
            entity_type="import",
            target_label=f"delete ({len(body.article_ids)})",
            summary=f"Deleted {len(body.article_ids)} triage article(s)",
            user=user,
            request=request,
            details={"action": "delete", "affected": len(body.article_ids), "article_ids": body.article_ids[:50]},
        )
        return {"ok": True, "affected": len(body.article_ids)}

    if body.action == "approve_draft":
        conn.execute(
            f"UPDATE articles SET status = 'draft', edit_version = COALESCE(edit_version, 1) + 1, updated_by_id = ?, updated_at = ? WHERE id IN ({placeholders})",
            (user["id"], now, *body.article_ids),
        )
        conn.execute(
            f"UPDATE import_items SET status = 'triaged' WHERE article_id IN ({placeholders})",
            body.article_ids,
        )
    elif body.action == "publish":
        conn.execute(
            f"""
            UPDATE articles
            SET status = 'published', published_at = COALESCE(published_at, ?),
                scheduled_publish_at = NULL, edit_version = COALESCE(edit_version, 1) + 1,
                updated_by_id = ?, updated_at = ?
            WHERE id IN ({placeholders})
            """,
            (now, user["id"], now, *body.article_ids),
        )
        conn.execute(
            f"UPDATE import_items SET status = 'triaged' WHERE article_id IN ({placeholders})",
            body.article_ids,
        )
    elif body.action == "archive":
        conn.execute(
            f"UPDATE articles SET status = 'archived', scheduled_publish_at = NULL, edit_version = COALESCE(edit_version, 1) + 1, updated_by_id = ?, updated_at = ? WHERE id IN ({placeholders})",
            (user["id"], now, *body.article_ids),
        )
        conn.execute(
            f"UPDATE import_items SET status = 'triaged' WHERE article_id IN ({placeholders})",
            body.article_ids,
        )
    elif body.action == "supersede":
        if not body.superseded_by_id:
            raise HTTPException(status_code=400, detail="superseded_by_id is required for supersede action")
        # Gene - Dec 26, 2026: Reject self-superseding and verify replacement target exists within caller's audience
        if body.superseded_by_id in body.article_ids:
            raise HTTPException(status_code=400, detail="An article cannot supersede itself")
        sup_row = conn.execute("SELECT id, audience FROM articles WHERE id = ?", (body.superseded_by_id,)).fetchone()
        if not sup_row:
            raise HTTPException(status_code=400, detail="Superseded-by target article not found")
        ensure_can_access_audience(user, sup_row["audience"])
        conn.execute(
            f"UPDATE articles SET status = 'archived', superseded_by_id = ?, scheduled_publish_at = NULL, edit_version = COALESCE(edit_version, 1) + 1, updated_by_id = ?, updated_at = ? WHERE id IN ({placeholders})",
            (body.superseded_by_id, user["id"], now, *body.article_ids),
        )
        conn.execute(
            f"UPDATE import_items SET status = 'triaged' WHERE article_id IN ({placeholders})",
            body.article_ids,
        )
    elif body.action == "set_metadata":
        sets = ["updated_by_id = ?", "updated_at = ?"]
        vals: list[Any] = [user["id"], now]
        if body.audience:
            ensure_can_access_audience(user, body.audience)
            sets.append("audience = ?")
            vals.append(body.audience)
        if body.category_id is not None:
            sets.append("category_id = ?")
            vals.append(body.category_id)
        if body.doc_type:
            sets.append("doc_type = ?")
            vals.append(body.doc_type)
        conn.execute(
            f"UPDATE articles SET {', '.join(sets)} WHERE id IN ({placeholders})",
            (*vals, *body.article_ids),
        )

    for aid in body.article_ids:
        sync_article_fts(conn, aid)

    log_audit(
        conn,
        action="import.triage_bulk",
        entity_type="import",
        target_label=f"{body.action} ({len(body.article_ids)})",
        summary=f"Triage {body.action} applied to {len(body.article_ids)} item(s)",
        user=user,
        request=request,
        details={"action": body.action, "affected": len(body.article_ids), "article_ids": body.article_ids[:50]},
    )
    return {"ok": True, "affected": len(body.article_ids)}
