# Gene - Dec, 16, 2026: Media Library endpoints for browsing, labeling, and pruning screenshots
import re
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
# from ..auth import require_permission, require_roles, require_staff
# Gene - Dec, 19, 2026: enforce audience access when reading or updating categorized images
from ..auth import (
    allowed_audiences_for_user,
    ensure_can_access_audience,
    require_permission,
    require_roles,
    require_staff,
)
from ..config import get_settings
from ..database import get_db
from ..models.schemas import MediaUpdateRequest
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit

router = APIRouter(prefix="/api/v1/media", tags=["media"])

MEDIA_REF_RE = re.compile(r"/media/([A-Za-z0-9._-]+)")

# Gene - Dec, 19, 2026: join category metadata and validate category access for media assets
_MEDIA_SELECT = """
    SELECT m.*,
           c.name AS category_name,
           c.slug AS category_slug,
           c.default_audience AS category_audience
    FROM media_assets m
    LEFT JOIN categories c ON c.id = m.category_id
"""


def _fetch_media_row(conn, media_id: int):
    return conn.execute(f"{_MEDIA_SELECT} WHERE m.id = ?", (media_id,)).fetchone()


def _serialize_media_row(r) -> dict[str, Any]:
    return {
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
        "category_id": r["category_id"],
        "category_name": r["category_name"],
        "category_slug": r["category_slug"],
        "created_at": r["created_at"],
    }


def resolve_media_category(conn, user, category_id: int | None) -> int | None:
    if category_id is None:
        return None
    cat = conn.execute(
        "SELECT id, default_audience FROM categories WHERE id = ?",
        (category_id,),
    ).fetchone()
    if not cat:
        raise HTTPException(status_code=400, detail="Category not found")
    ensure_can_access_audience(user, cat["default_audience"])
    return cat["id"]


# def _collect_usage_map(conn) -> dict[str, list[dict[str, Any]]]:
#     usage: dict[str, list[dict[str, Any]]] = {}
#     rows = conn.execute("SELECT id, slug, title, content_md FROM articles ORDER BY updated_at DESC").fetchall()
#     for art in rows:
#         refs = set(MEDIA_REF_RE.findall(art["content_md"] or ""))
#         for storage_path in refs:
#             usage.setdefault(storage_path, []).append(
#                 {"id": art["id"], "slug": art["slug"], "title": art["title"]}
#             )
#     return usage
# Gene - Dec, 25, 2026: filter media usage references by allowed audiences so restricted article titles do not leak
def _collect_usage_map(conn, allowed_audiences: list[str] | None = None) -> dict[str, list[dict[str, Any]]]:
    usage: dict[str, list[dict[str, Any]]] = {}
    if allowed_audiences is not None:
        ph = ",".join("?" for _ in allowed_audiences)
        rows = conn.execute(
            f"SELECT id, slug, title, content_md FROM articles WHERE audience IN ({ph}) ORDER BY updated_at DESC",
            allowed_audiences,
        ).fetchall()
    else:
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
    # unused_only: bool = Query(default=False),
    # limit: int = Query(default=120, ge=1, le=500),
    # user=Depends(require_staff),
    # conn=Depends(get_db),
    # Gene - Dec, 19, 2026: support filtering media by category slug, id, or uncategorized
    category: str | None = Query(default=None),
    unused_only: bool = Query(default=False),
    limit: int = Query(default=120, ge=1, le=500),
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    # rows = conn.execute("SELECT * FROM media_assets ORDER BY id DESC").fetchall()
    rows = conn.execute(f"{_MEDIA_SELECT} ORDER BY m.id DESC").fetchall()
    # usage_map = _collect_usage_map(conn)
    # needle = (q or "").strip().lower()
    # allowed = set(allowed_audiences_for_user(user))
    # Gene - Dec, 25, 2026: scope usage references to the caller's allowed audiences
    allowed_list = allowed_audiences_for_user(user)
    usage_map = _collect_usage_map(conn, allowed_list)
    needle = (q or "").strip().lower()
    allowed = set(allowed_list)
    cat_filter = (category or "").strip().lower()

    # Gene - Dec 26, 2026: Track visible storage totals (used vs unused) for Media Library storage insights
    total_visible_bytes = 0
    unused_visible_count = 0
    unused_visible_bytes = 0
    items: list[dict[str, Any]] = []
    for r in rows:
        if r["category_audience"] and r["category_audience"] not in allowed:
            continue
        if cat_filter == "uncategorized":
            if r["category_id"] is not None:
                continue
        elif cat_filter:
            if (r["category_slug"] or "").lower() != cat_filter and not (
                r["category_id"] is not None and str(r["category_id"]) == cat_filter
            ):
                continue
        refs = usage_map.get(r["storage_path"], [])
        if needle:
            # hay = f"{r['filename']} {r['alt_text']} {r['storage_path']}".lower()
            hay = f"{r['filename']} {r['alt_text']} {r['storage_path']} {r['category_name'] or ''}".lower()
            if needle not in hay:
                continue
        sz = int(r["size_bytes"] or 0)
        total_visible_bytes += sz
        if len(refs) == 0:
            unused_visible_count += 1
            unused_visible_bytes += sz
        if unused_only and len(refs) > 0:
            continue
        if len(items) < limit:
            items.append(
                {
                    **_serialize_media_row(r),
                    "usage_count": len(refs),
                    "used_in": refs[:10],
                }
            )

    return {
        "items": items,
        "total": len(items),
        "stats": {
            "total_bytes": total_visible_bytes,
            "unused_count": unused_visible_count,
            "unused_bytes": unused_visible_bytes,
        },
    }


@router.patch("/{media_id}")
def update_media(
    media_id: int,
    body: MediaUpdateRequest,
    request: Request,
    # user=Depends(require_staff),
    user=Depends(require_permission("media.upload")),
    conn=Depends(get_db),
):
    # existing = conn.execute("SELECT * FROM media_assets WHERE id = ?", (media_id,)).fetchone()
    existing = _fetch_media_row(conn, media_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Media asset not found")
    # Gene - Dec, 19, 2026: block edits to images in restricted categories and support category changes
    if existing["category_audience"]:
        ensure_can_access_audience(user, existing["category_audience"])

    alt_text = body.alt_text.strip() if body.alt_text is not None else existing["alt_text"]
    filename = body.filename.strip() if body.filename is not None and body.filename.strip() else existing["filename"]
    if "category_id" in body.model_fields_set:
        category_id = resolve_media_category(conn, user, body.category_id)
    else:
        category_id = existing["category_id"]
    # conn.execute(
    #     "UPDATE media_assets SET alt_text = ?, filename = ? WHERE id = ?",
    #     (alt_text, filename, media_id),
    # )
    # row = conn.execute("SELECT * FROM media_assets WHERE id = ?", (media_id,)).fetchone()
    conn.execute(
        "UPDATE media_assets SET alt_text = ?, filename = ?, category_id = ? WHERE id = ?",
        (alt_text, filename, category_id, media_id),
    )
    row = _fetch_media_row(conn, media_id)
    # Gene - Dec 22, 2026: Capture structured Before/After field diffs on media metadata update
    field_changes = compute_field_changes(
        {
            "filename": existing["filename"],
            "alt_text": existing["alt_text"],
            "category_id": existing["category_id"],
        },
        {
            "filename": row["filename"],
            "alt_text": row["alt_text"],
            "category_id": row["category_id"],
        },
        fields=("filename", "alt_text", "category_id"),
        labels={"alt_text": "Alt Text", "category_id": "Category ID"},
    )
    # Gene - Dec 17, 2026: Record media metadata updates and deletions in audit trail
    log_audit(
        conn,
        action="media.update",
        entity_type="media",
        entity_id=media_id,
        target_label=row["filename"],
        summary=format_changes_summary(f"Updated media asset '{row['filename']}'", field_changes),
        user=user,
        request=request,
        # details={"alt_text": row["alt_text"]},
        details={"alt_text": row["alt_text"], "category_id": row["category_id"], "changes": field_changes},
    )
    # return {
    #     "id": row["id"],
    #     "sha256": row["sha256"],
    #     "filename": row["filename"],
    #     "mime_type": row["mime_type"],
    #     "width": row["width"],
    #     "height": row["height"],
    #     "size_bytes": row["size_bytes"],
    #     "storage_path": row["storage_path"],
    #     "url": f"/media/{row['storage_path']}",
    #     "alt_text": row["alt_text"],
    #     "created_at": row["created_at"],
    # }
    return _serialize_media_row(row)


@router.delete("/{media_id}")
def delete_media(
    media_id: int,
    request: Request,
    force: bool = Query(default=False),
    # user=Depends(require_roles("admin", "editor")),
    user=Depends(require_permission("media.delete")),
    conn=Depends(get_db),
):
    # existing = conn.execute("SELECT * FROM media_assets WHERE id = ?", (media_id,)).fetchone()
    existing = _fetch_media_row(conn, media_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Media asset not found")
    # Gene - Dec, 19, 2026: block deletion of images in restricted categories
    if existing["category_audience"]:
        ensure_can_access_audience(user, existing["category_audience"])

    # Gene - Dec 26, 2026: Prevent cross-audience force-deletion and avoid leaking restricted article counts
    allowed_list = allowed_audiences_for_user(user)
    all_usage_map = _collect_usage_map(conn)
    visible_usage_map = _collect_usage_map(conn, allowed_list)
    all_refs = all_usage_map.get(existing["storage_path"], [])
    visible_refs = visible_usage_map.get(existing["storage_path"], [])
    restricted_ref_count = max(0, len(all_refs) - len(visible_refs))
    if restricted_ref_count > 0:
        raise HTTPException(
            status_code=403,
            detail="Cannot delete media asset referenced by a restricted-audience document.",
        )
    if visible_refs and not force:
        raise HTTPException(
            status_code=409,
            detail=f"Image is currently referenced by {len(visible_refs)} article(s). Pass force=true to delete anyway.",
        )

    conn.execute("DELETE FROM media_assets WHERE id = ?", (media_id,))
    log_audit(
        conn,
        action="media.delete",
        entity_type="media",
        entity_id=media_id,
        target_label=existing["filename"],
        summary=f"Deleted media asset '{existing['filename']}'",
        user=user,
        request=request,
        details={"force": force, "removed_refs": len(visible_refs), "category_id": existing["category_id"]},
        commit=True,
    )

    # Gene - Dec 26, 2026: Unlink file on disk only after DB deletion and audit row commit cleanly
    settings = get_settings()
    media_root = settings.media_dir.resolve()
    target_file = (media_root / existing["storage_path"]).resolve()
    if target_file.is_relative_to(media_root) and target_file.is_file():
        try:
            target_file.unlink()
        except OSError:
            pass

    return {"ok": True, "deleted_id": media_id, "removed_refs": len(visible_refs)}


# Gene - Dec 26, 2026: Bulk-prune unused orphan screenshots in Media Library safely within caller audience scope
class MediaBulkDeleteRequest(BaseModel):
    media_ids: list[int] = Field(min_length=1, max_length=200)


@router.post("/bulk-delete")
def bulk_delete_unused_media(
    body: MediaBulkDeleteRequest,
    request: Request,
    user=Depends(require_permission("media.delete")),
    conn=Depends(get_db),
):
    allowed_set = set(allowed_audiences_for_user(user))
    all_usage_map = _collect_usage_map(conn)
    settings = get_settings()
    media_root = settings.media_dir.resolve()

    deleted_ids: list[int] = []
    skipped_in_use: list[int] = []
    skipped_restricted: list[int] = []
    files_to_unlink: list[str] = []
    reclaimed_bytes = 0

    for mid in body.media_ids:
        existing = _fetch_media_row(conn, mid)
        if not existing:
            continue
        if existing["category_audience"] and existing["category_audience"] not in allowed_set:
            skipped_restricted.append(mid)
            continue
        if all_usage_map.get(existing["storage_path"]):
            skipped_in_use.append(mid)
            continue
        conn.execute("DELETE FROM media_assets WHERE id = ?", (mid,))
        deleted_ids.append(mid)
        files_to_unlink.append(existing["storage_path"])
        reclaimed_bytes += int(existing["size_bytes"] or 0)

    if deleted_ids:
        log_audit(
            conn,
            action="media.bulk_delete",
            entity_type="media",
            target_label=f"{len(deleted_ids)} unused asset(s)",
            summary=f"Pruned {len(deleted_ids)} unused media asset(s) ({reclaimed_bytes} bytes)",
            user=user,
            request=request,
            details={"deleted_ids": deleted_ids[:50], "reclaimed_bytes": reclaimed_bytes},
            commit=True,
        )
        for rel in files_to_unlink:
            target_file = (media_root / rel).resolve()
            if target_file.is_relative_to(media_root) and target_file.is_file():
                try:
                    target_file.unlink()
                except OSError:
                    pass

    return {
        "ok": True,
        "deleted_count": len(deleted_ids),
        "deleted_ids": deleted_ids,
        "skipped_in_use": skipped_in_use,
        "skipped_restricted": skipped_restricted,
        "reclaimed_bytes": reclaimed_bytes,
    }
