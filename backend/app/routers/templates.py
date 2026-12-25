# Gene - Dec, 16, 2026: CRUD and duplication routes for reusable Studio article and snippet templates
import json
import sqlite3
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from ..auth import (
    allowed_audiences_for_user,
    ensure_can_access_audience,
    has_permission,
    require_permission,
    require_roles,
    require_staff,
)
from ..database import get_db, utc_now_iso
from ..markdown_utils import slugify
from ..models.schemas import TemplateCreateRequest, TemplateUpdateRequest
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit

router = APIRouter(prefix="/api/v1/templates", tags=["templates"])


def _unique_template_slug(conn: sqlite3.Connection, desired: str, exclude_id: int | None = None) -> str:
    base = slugify(desired)[:80]
    candidate = base
    idx = 2
    while True:
        row = conn.execute("SELECT id FROM article_templates WHERE slug = ?", (candidate,)).fetchone()
        if not row or (exclude_id is not None and row["id"] == exclude_id):
            return candidate
        candidate = f"{base}-{idx}"
        idx += 1


def _serialize_template(row: sqlite3.Row) -> dict[str, Any]:
    try:
        tags = json.loads(row["tags_json"] or "[]")
    except json.JSONDecodeError:
        tags = []
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "description": row["description"],
        "template_kind": row["template_kind"],
        "doc_type": row["doc_type"],
        "audience": row["audience"],
        "category_slug": row["category_slug"],
        "icon": row["icon"],
        "tags": tags,
        "content_md": row["content_md"],
        "is_builtin": bool(row["is_builtin"]),
        "created_by": row["created_by"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@router.get("")
def list_templates(
    kind: str | None = Query(default=None),
    doc_type: str | None = Query(default=None),
    q: str | None = Query(default=None),
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    allowed = allowed_audiences_for_user(user)
    where = [f"audience IN ({','.join('?' for _ in allowed)})"]
    params: list[Any] = [*allowed]

    if kind and kind in ("article", "snippet"):
        where.append("template_kind = ?")
        params.append(kind)
    if doc_type:
        where.append("doc_type = ?")
        params.append(doc_type)
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        where.append("(LOWER(name) LIKE ? OR LOWER(description) LIKE ? OR LOWER(tags_json) LIKE ?)")
        params.extend([like, like, like])

    rows = conn.execute(
        f"""
        SELECT * FROM article_templates
        WHERE {' AND '.join(where)}
        ORDER BY template_kind ASC, is_builtin DESC, name ASC
        """,
        params,
    ).fetchall()
    return {"items": [_serialize_template(r) for r in rows]}


@router.get("/{template_id}")
def get_template(template_id: int, user=Depends(require_staff), conn=Depends(get_db)):
    row = conn.execute("SELECT * FROM article_templates WHERE id = ?", (template_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Template not found")
    ensure_can_access_audience(user, row["audience"])
    return _serialize_template(row)


@router.post("", status_code=201)
# def create_template(body: TemplateCreateRequest, user=Depends(require_staff), conn=Depends(get_db)):
def create_template(body: TemplateCreateRequest, request: Request, user=Depends(require_permission("templates.manage")), conn=Depends(get_db)):
    ensure_can_access_audience(user, body.audience)
    now = utc_now_iso()
    slug = _unique_template_slug(conn, body.slug or body.name)
    cur = conn.execute(
        """
        INSERT INTO article_templates (
            slug, name, description, template_kind, doc_type, audience,
            category_slug, icon, tags_json, content_md, is_builtin,
            created_by, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
        """,
        (
            slug,
            body.name.strip(),
            body.description.strip(),
            body.template_kind,
            body.doc_type,
            body.audience,
            body.category_slug.strip(),
            body.icon.strip() or "FileText",
            json.dumps(body.tags),
            body.content_md,
            user["id"],
            now,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM article_templates WHERE id = ?", (cur.lastrowid,)).fetchone()
    # Gene - Dec 22, 2026: Capture initial field snapshot on template create
    create_changes = compute_field_changes(
        None,
        {
            "name": body.name.strip(),
            "slug": slug,
            "description": body.description.strip(),
            "template_kind": body.template_kind,
            "doc_type": body.doc_type,
            "audience": body.audience,
            "category_slug": body.category_slug.strip(),
            "icon": body.icon.strip() or "FileText",
            "tags": body.tags,
            "content_md": body.content_md,
        },
        fields=("name", "slug", "description", "template_kind", "doc_type", "audience", "category_slug", "icon", "tags", "content_md"),
        labels={"template_kind": "Kind", "doc_type": "Doc Type", "category_slug": "Category", "content_md": "Content"},
        long_text_fields={"content_md"},
    )
    # Gene - Dec 17, 2026: Record article/snippet template actions in audit trail
    log_audit(
        conn,
        action="template.create",
        entity_type="template",
        entity_id=cur.lastrowid,
        target_label=row["name"],
        summary=f"Created {body.template_kind} template '{row['name']}'",
        user=user,
        request=request,
        details={"slug": slug, "kind": body.template_kind, "audience": body.audience, "changes": create_changes},
    )
    return _serialize_template(row)


@router.patch("/{template_id}")
def update_template(
    template_id: int,
    body: TemplateUpdateRequest,
    request: Request,
    # user=Depends(require_staff),
    user=Depends(require_permission("templates.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM article_templates WHERE id = ?", (template_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Template not found")
    ensure_can_access_audience(user, existing["audience"])
    if body.audience is not None:
        ensure_can_access_audience(user, body.audience)

    # if user["role"] not in ("admin", "editor") and existing["created_by"] != user["id"]:
    if (
        not user.get("is_super_admin")
        and not has_permission(user, "templates.delete")
        and user["role"] not in ("admin", "editor")
        and existing["created_by"] != user["id"]
    ):
        raise HTTPException(status_code=403, detail="Only admins, editors, or the template creator can edit this template")

    name = body.name.strip() if body.name is not None else existing["name"]
    slug = _unique_template_slug(conn, body.slug, exclude_id=template_id) if body.slug else existing["slug"]
    description = body.description.strip() if body.description is not None else existing["description"]
    kind = body.template_kind if body.template_kind is not None else existing["template_kind"]
    doc_type = body.doc_type if body.doc_type is not None else existing["doc_type"]
    audience = body.audience if body.audience is not None else existing["audience"]
    category_slug = body.category_slug.strip() if body.category_slug is not None else existing["category_slug"]
    icon = body.icon.strip() if body.icon is not None else existing["icon"]
    tags_json = json.dumps(body.tags) if body.tags is not None else existing["tags_json"]
    content_md = body.content_md if body.content_md is not None else existing["content_md"]
    now = utc_now_iso()

    conn.execute(
        """
        UPDATE article_templates
        SET slug = ?, name = ?, description = ?, template_kind = ?, doc_type = ?,
            audience = ?, category_slug = ?, icon = ?, tags_json = ?, content_md = ?, updated_at = ?
        WHERE id = ?
        """,
        (slug, name, description, kind, doc_type, audience, category_slug, icon, tags_json, content_md, now, template_id),
    )
    row = conn.execute("SELECT * FROM article_templates WHERE id = ?", (template_id,)).fetchone()
    # Gene - Dec 22, 2026: Capture structured Before/After field diffs on template update
    try:
        old_tags = json.loads(existing["tags_json"] or "[]")
    except json.JSONDecodeError:
        old_tags = []
    try:
        new_tags = json.loads(tags_json or "[]")
    except json.JSONDecodeError:
        new_tags = []
    field_changes = compute_field_changes(
        {
            "name": existing["name"],
            "slug": existing["slug"],
            "description": existing["description"],
            "template_kind": existing["template_kind"],
            "doc_type": existing["doc_type"],
            "audience": existing["audience"],
            "category_slug": existing["category_slug"],
            "icon": existing["icon"],
            "tags": old_tags,
            "content_md": existing["content_md"],
        },
        {
            "name": name,
            "slug": slug,
            "description": description,
            "template_kind": kind,
            "doc_type": doc_type,
            "audience": audience,
            "category_slug": category_slug,
            "icon": icon,
            "tags": new_tags,
            "content_md": content_md,
        },
        fields=("name", "slug", "description", "template_kind", "doc_type", "audience", "category_slug", "icon", "tags", "content_md"),
        labels={"template_kind": "Kind", "doc_type": "Doc Type", "category_slug": "Category", "content_md": "Content"},
        long_text_fields={"content_md"},
    )
    log_audit(
        conn,
        action="template.update",
        entity_type="template",
        entity_id=template_id,
        target_label=name,
        summary=format_changes_summary(f"Updated template '{name}'", field_changes),
        user=user,
        request=request,
        details={"slug": slug, "kind": kind, "changes": field_changes},
    )
    return _serialize_template(row)


@router.post("/{template_id}/duplicate", status_code=201)
# def duplicate_template(template_id: int, user=Depends(require_staff), conn=Depends(get_db)):
def duplicate_template(template_id: int, request: Request, user=Depends(require_permission("templates.manage")), conn=Depends(get_db)):
    existing = conn.execute("SELECT * FROM article_templates WHERE id = ?", (template_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Template not found")
    ensure_can_access_audience(user, existing["audience"])
    now = utc_now_iso()
    copy_name = f"{existing['name']} (Copy)"
    slug = _unique_template_slug(conn, copy_name)
    cur = conn.execute(
        """
        INSERT INTO article_templates (
            slug, name, description, template_kind, doc_type, audience,
            category_slug, icon, tags_json, content_md, is_builtin,
            created_by, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
        """,
        (
            slug,
            copy_name,
            existing["description"],
            existing["template_kind"],
            existing["doc_type"],
            existing["audience"],
            existing["category_slug"],
            existing["icon"],
            existing["tags_json"],
            existing["content_md"],
            user["id"],
            now,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM article_templates WHERE id = ?", (cur.lastrowid,)).fetchone()
    log_audit(
        conn,
        action="template.duplicate",
        entity_type="template",
        entity_id=cur.lastrowid,
        target_label=copy_name,
        summary=f"Duplicated template #{template_id} into '{copy_name}'",
        user=user,
        request=request,
        details={"source_template_id": template_id},
    )
    return _serialize_template(row)


@router.delete("/{template_id}")
# def delete_template(template_id: int, user=Depends(require_roles("admin", "editor")), conn=Depends(get_db)):
def delete_template(template_id: int, request: Request, user=Depends(require_permission("templates.delete")), conn=Depends(get_db)):
    existing = conn.execute("SELECT * FROM article_templates WHERE id = ?", (template_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Template not found")
    # Gene - Dec, 25, 2026: enforce audience access before deleting custom templates
    ensure_can_access_audience(user, existing["audience"])
    if existing["is_builtin"]:
        raise HTTPException(
            status_code=400,
            detail="Built-in templates cannot be deleted; duplicate or edit them instead",
        )
    conn.execute("DELETE FROM article_templates WHERE id = ?", (template_id,))
    log_audit(
        conn,
        action="template.delete",
        entity_type="template",
        entity_id=template_id,
        target_label=existing["name"],
        summary=f"Deleted custom template '{existing['name']}'",
        user=user,
        request=request,
    )
    return {"ok": True}
