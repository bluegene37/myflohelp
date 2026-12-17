# Gene - Dec 12, 2026: Category tree endpoints with audience-scoped article counts
from fastapi import APIRouter, Depends, HTTPException, Request
from ..auth import allowed_audiences_for_user, get_current_user_optional, require_permission, require_roles
from ..database import get_db, utc_now_iso
from ..markdown_utils import slugify
from ..models.schemas import CategoryCreateRequest, CategoryUpdateRequest
from ..services.audit_service import log_audit

router = APIRouter(prefix="/api/v1/categories", tags=["categories"])


@router.get("")
def list_categories(user=Depends(get_current_user_optional), conn=Depends(get_db)):
    allowed = allowed_audiences_for_user(user)
    placeholders = ",".join("?" for _ in allowed)
    rows = conn.execute(
        f"""
        SELECT c.*,
               COUNT(CASE WHEN a.status = 'published' AND a.audience IN ({placeholders}) THEN 1 END) AS published_count
        FROM categories c
        LEFT JOIN articles a ON a.category_id = c.id
        -- Gene - Dec 15, 2026: Hide restricted categories (e.g. developer-only) from unauthorized roles
        WHERE c.default_audience IN ({placeholders})
        GROUP BY c.id
        ORDER BY c.sort_order ASC, c.name ASC
        """,
        (*allowed, *allowed),
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("", status_code=201)
# def create_category(body: CategoryCreateRequest, user=Depends(require_roles("admin", "editor")), conn=Depends(get_db)):
def create_category(body: CategoryCreateRequest, request: Request, user=Depends(require_permission("categories.manage")), conn=Depends(get_db)):
    slug = slugify(body.slug or body.name)
    if conn.execute("SELECT 1 FROM categories WHERE slug = ?", (slug,)).fetchone():
        raise HTTPException(status_code=400, detail="Category slug already exists")
    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO categories (parent_id, name, slug, icon, description, sort_order, default_audience, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (body.parent_id, body.name.strip(), slug, body.icon, body.description, body.sort_order, body.default_audience, now),
    )
    row = conn.execute("SELECT * FROM categories WHERE id = ?", (cur.lastrowid,)).fetchone()
    # Gene - Dec 17, 2026: Record category create/update/delete actions in audit trail
    log_audit(
        conn,
        action="category.create",
        entity_type="category",
        entity_id=cur.lastrowid,
        target_label=row["name"],
        summary=f"Created category '{row['name']}'",
        user=user,
        request=request,
        details={"slug": slug, "default_audience": body.default_audience},
    )
    return dict(row)


@router.patch("/{category_id}")
def update_category(
    category_id: int,
    body: CategoryUpdateRequest,
    request: Request,
    # user=Depends(require_roles("admin", "editor")),
    user=Depends(require_permission("categories.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Category not found")

    name = body.name.strip() if body.name is not None else existing["name"]
    slug = slugify(body.slug) if body.slug is not None else existing["slug"]
    # Gene - Dec, 16, 2026: Reject duplicate category slugs before UPDATE hits SQLite UNIQUE constraint
    dup = conn.execute("SELECT id FROM categories WHERE slug = ? AND id != ?", (slug, category_id)).fetchone()
    if dup:
        raise HTTPException(status_code=400, detail="Category slug already exists")
    icon = body.icon if body.icon is not None else existing["icon"]
    desc = body.description if body.description is not None else existing["description"]
    sort_order = body.sort_order if body.sort_order is not None else existing["sort_order"]
    default_aud = body.default_audience if body.default_audience is not None else existing["default_audience"]
    parent_id = body.parent_id if body.parent_id is not None else existing["parent_id"]

    conn.execute(
        """
        UPDATE categories
        SET name = ?, slug = ?, icon = ?, description = ?, sort_order = ?, default_audience = ?, parent_id = ?
        WHERE id = ?
        """,
        (name, slug, icon, desc, sort_order, default_aud, parent_id, category_id),
    )
    row = conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()
    log_audit(
        conn,
        action="category.update",
        entity_type="category",
        entity_id=category_id,
        target_label=name,
        summary=f"Updated category '{name}'",
        user=user,
        request=request,
        details={"slug": slug, "default_audience": default_aud},
    )
    return dict(row)


@router.delete("/{category_id}")
# def delete_category(category_id: int, user=Depends(require_roles("admin")), conn=Depends(get_db)):
def delete_category(category_id: int, request: Request, user=Depends(require_permission("categories.delete")), conn=Depends(get_db)):
    existing = conn.execute("SELECT id, name, slug FROM categories WHERE id = ?", (category_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Category not found")
    conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
    log_audit(
        conn,
        action="category.delete",
        entity_type="category",
        entity_id=category_id,
        target_label=existing["name"],
        summary=f"Deleted category '{existing['name']}'",
        user=user,
        request=request,
        details={"slug": existing["slug"]},
    )
    return {"ok": True}
