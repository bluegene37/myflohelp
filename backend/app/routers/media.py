# Gene - Dec, 16, 2026: Media Library endpoints for browsing, labeling, and pruning screenshots
import re
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from ..auth import require_permission, require_roles, require_staff
from ..config import get_settings
from ..database import get_db
from ..models.schemas import MediaUpdateRequest
from ..services.audit_service import log_audit

router = APIRouter(prefix="/api/v1/media", tags=["media"])

MEDIA_REF_RE = re.compile(r"/media/([A-Za-z0-9._-]+)")


def _collect_usage_map(conn) -> dict[str, list[dict[str, Any]]]:
    usage: dict[str, list[dict[str, Any]]] = {}
    rows = conn.execute("SELECT id, slug, title, content_md FROM articles ORDER BY updated_at DESC").fetchall()
    for art in rows:
        refs = set(MEDIA_REF_RE.findall(art["content_md"] or ""))
        for storage_path in refs:
            usage.setdefault(storage_path, []).append(
                {"id": art["id"], "slug": art["slug"], "title": art["title"]}
            )
    return usage


@router.get("")
def list_media(
    q: str | None = Query(default=None),
    unused_only: bool = Query(default=False),
    limit: int = Query(default=120, ge=1, le=500),
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    rows = conn.execute("SELECT * FROM media_assets ORDER BY id DESC").fetchall()
    usage_map = _collect_usage_map(conn)
    needle = (q or "").strip().lower()

    items: list[dict[str, Any]] = []
    for r in rows:
        refs = usage_map.get(r["storage_path"], [])
        if unused_only and len(refs) > 0:
            continue
        if needle:
            hay = f"{r['filename']} {r['alt_text']} {r['storage_path']}".lower()
            if needle not in hay:
                continue
        items.append(
            {
                "id": r["id"],
                "sha256": r["sha256"],
                "filename": r["filename"],
                "mime_type": r["mime_type"],
                "width": r["width"],
                "height": r["height"],
                "size_bytes": r["size_bytes"],
                "storage_path": r["storage_path"],
                "url": f"/media/{r['storage_path']}",
                "alt_text": r["alt_text"],
                "created_at": r["created_at"],
                "usage_count": len(refs),
                "used_in": refs[:5],
            }
        )
        if len(items) >= limit:
            break

    return {"items": items, "total": len(items)}


@router.patch("/{media_id}")
def update_media(
    media_id: int,
    body: MediaUpdateRequest,
    request: Request,
    # user=Depends(require_staff),
    user=Depends(require_permission("media.upload")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM media_assets WHERE id = ?", (media_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Media asset not found")

    alt_text = body.alt_text.strip() if body.alt_text is not None else existing["alt_text"]
    filename = body.filename.strip() if body.filename is not None and body.filename.strip() else existing["filename"]
    conn.execute(
        "UPDATE media_assets SET alt_text = ?, filename = ? WHERE id = ?",
        (alt_text, filename, media_id),
    )
    row = conn.execute("SELECT * FROM media_assets WHERE id = ?", (media_id,)).fetchone()
    # Gene - Dec 17, 2026: Record media metadata updates and deletions in audit trail
    log_audit(
        conn,
        action="media.update",
        entity_type="media",
        entity_id=media_id,
        target_label=row["filename"],
        summary=f"Updated media asset '{row['filename']}'",
        user=user,
        request=request,
        details={"alt_text": row["alt_text"]},
    )
    return {
        "id": row["id"],
        "sha256": row["sha256"],
        "filename": row["filename"],
        "mime_type": row["mime_type"],
        "width": row["width"],
        "height": row["height"],
        "size_bytes": row["size_bytes"],
        "storage_path": row["storage_path"],
        "url": f"/media/{row['storage_path']}",
        "alt_text": row["alt_text"],
        "created_at": row["created_at"],
    }


@router.delete("/{media_id}")
def delete_media(
    media_id: int,
    request: Request,
    force: bool = Query(default=False),
    # user=Depends(require_roles("admin", "editor")),
    user=Depends(require_permission("media.delete")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM media_assets WHERE id = ?", (media_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Media asset not found")

    usage_map = _collect_usage_map(conn)
    refs = usage_map.get(existing["storage_path"], [])
    if refs and not force:
        raise HTTPException(
            status_code=409,
            detail=f"Image is currently referenced by {len(refs)} article(s). Pass force=true to delete anyway.",
        )

    conn.execute("DELETE FROM media_assets WHERE id = ?", (media_id,))

    settings = get_settings()
    media_root = settings.media_dir.resolve()
    target_file = (media_root / existing["storage_path"]).resolve()
    if target_file.is_relative_to(media_root) and target_file.is_file():
        try:
            target_file.unlink()
        except OSError:
            pass

    log_audit(
        conn,
        action="media.delete",
        entity_type="media",
        entity_id=media_id,
        target_label=existing["filename"],
        summary=f"Deleted media asset '{existing['filename']}'",
        user=user,
        request=request,
        details={"force": force, "removed_refs": len(refs)},
    )
    return {"ok": True, "deleted_id": media_id, "removed_refs": len(refs)}
