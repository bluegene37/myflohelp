# Gene - Dec, 16, 2026: Access levels, menu visibility, and permission toggles API (Super Admin managed)
import json
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request
from ..auth import has_permission, require_staff, require_super_admin
from ..database import get_db, utc_now_iso
from ..markdown_utils import slugify
from ..models.schemas import AccessLevelCreateRequest, AccessLevelUpdateRequest
from ..services.audit_service import compute_bool_map_diff, compute_field_changes, format_changes_summary, log_audit
from ..permissions import (
    AUDIENCE_CATALOG,
    MENU_CATALOG,
    PERMISSION_CATALOG,
    normalize_audiences,
    normalize_menus,
    normalize_permissions,
)

router = APIRouter(prefix="/api/v1/access-levels", tags=["access-levels"])


def _unique_level_slug(conn, seed: str, exclude_id: int | None = None) -> str:
    base = slugify(seed).replace("-", "_") or "custom_level"
    candidate = base
    n = 2
    while True:
        row = conn.execute("SELECT id FROM access_levels WHERE slug = ?", (candidate,)).fetchone()
        if not row or (exclude_id is not None and row["id"] == exclude_id):
            return candidate
        candidate = f"{base}_{n}"
        n += 1


def _serialize_level(row: Any, user_count: int = 0) -> dict[str, Any]:
    is_super = bool(row["is_super_admin"])
    try:
        raw_menus = json.loads(row["menus_json"] or "{}")
    except json.JSONDecodeError:
        raw_menus = {}
    try:
        raw_perms = json.loads(row["permissions_json"] or "{}")
    except json.JSONDecodeError:
        raw_perms = {}
    try:
        raw_aud = json.loads(row["audiences_json"] or '["public"]')
    except json.JSONDecodeError:
        raw_aud = ["public"]

    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "description": row["description"],
        "base_role": row["base_role"],
        "is_super_admin": is_super,
        "is_system": bool(row["is_system"]),
        "menus": normalize_menus(raw_menus, is_super_admin=is_super),
        "permissions": normalize_permissions(raw_perms, is_super_admin=is_super),
        "audiences": normalize_audiences(raw_aud, is_super_admin=is_super),
        "sort_order": row["sort_order"],
        "user_count": user_count,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@router.get("")
def list_access_levels(user=Depends(require_staff), conn=Depends(get_db)):
    # Gene - Dec 26, 2026: Restrict full RBAC access-level matrix to Super Admins and user managers/viewers
    if not (
        user.get("is_super_admin")
        or has_permission(user, "users.view")
        or has_permission(user, "users.manage")
        or has_permission(user, "access.manage")
    ):
        raise HTTPException(status_code=403, detail="Insufficient permissions to view access levels")
    rows = conn.execute(
        """
        SELECT l.*, COUNT(u.id) AS user_count
        FROM access_levels l
        LEFT JOIN users u ON u.access_level_id = l.id
        GROUP BY l.id
        ORDER BY l.sort_order ASC, l.id ASC
        """
    ).fetchall()
    return {
        "catalog": {
            "menus": MENU_CATALOG,
            "permissions": PERMISSION_CATALOG,
            "audiences": AUDIENCE_CATALOG,
        },
        "items": [_serialize_level(r, int(r["user_count"] or 0)) for r in rows],
    }


@router.post("", status_code=201)
def create_access_level(
    body: AccessLevelCreateRequest,
    request: Request,
    user=Depends(require_super_admin),
    conn=Depends(get_db),
):
    now = utc_now_iso()
    slug = _unique_level_slug(conn, body.slug or body.name)
    menus = normalize_menus(body.menus, is_super_admin=False)
    perms = normalize_permissions(body.permissions, is_super_admin=False)
    auds = normalize_audiences(body.audiences, is_super_admin=False)
    max_sort = conn.execute("SELECT COALESCE(MAX(sort_order), 50) FROM access_levels").fetchone()[0]

    cur = conn.execute(
        """
        INSERT INTO access_levels (
            slug, name, description, base_role, is_super_admin, is_system,
            menus_json, permissions_json, audiences_json, sort_order,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, 0, 0, ?, ?, ?, ?, ?, ?)
        """,
        (
            slug,
            body.name.strip(),
            body.description.strip(),
            body.base_role,
            json.dumps(menus),
            json.dumps(perms),
            json.dumps(auds),
            int(max_sort) + 10,
            now,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM access_levels WHERE id = ?", (cur.lastrowid,)).fetchone()
    # Gene - Dec 22, 2026: Record initial access level snapshot with compact menu/permission summaries
    create_changes = compute_field_changes(
        None,
        {
            "name": row["name"],
            "description": body.description.strip(),
            "base_role": body.base_role,
            "audiences": auds,
        },
        fields=("name", "description", "base_role", "audiences"),
        labels={"base_role": "Base Role"},
    )
    menus_diff = compute_bool_map_diff({}, menus)
    if menus_diff:
        create_changes.append({"field": "menus", "label": "Menus", "from": menus_diff[0], "to": menus_diff[1]})
    perms_diff = compute_bool_map_diff({}, perms)
    if perms_diff:
        create_changes.append({"field": "permissions", "label": "Permissions", "from": perms_diff[0], "to": perms_diff[1]})
    # Gene - Dec 17, 2026: Record access level creation in audit trail
    log_audit(
        conn,
        action="access_level.create",
        entity_type="access_level",
        entity_id=cur.lastrowid,
        target_label=row["name"],
        summary=f"Created access level '{row['name']}' ({slug})",
        user=user,
        request=request,
        details={"slug": slug, "base_role": body.base_role, "changes": create_changes},
    )
    return _serialize_level(row, 0)


@router.patch("/{level_id}")
def update_access_level(
    level_id: int,
    body: AccessLevelUpdateRequest,
    request: Request,
    user=Depends(require_super_admin),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM access_levels WHERE id = ?", (level_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Access level not found")
    if existing["is_super_admin"]:
        raise HTTPException(status_code=400, detail="Super Admin access level permissions are locked")

    name = body.name.strip() if body.name is not None else existing["name"]
    description = body.description.strip() if body.description is not None else existing["description"]
    base_role = body.base_role if body.base_role is not None else existing["base_role"]

    try:
        cur_menus = json.loads(existing["menus_json"] or "{}")
    except json.JSONDecodeError:
        cur_menus = {}
    try:
        cur_perms = json.loads(existing["permissions_json"] or "{}")
    except json.JSONDecodeError:
        cur_perms = {}
    try:
        cur_auds = json.loads(existing["audiences_json"] or '["public"]')
    except json.JSONDecodeError:
        cur_auds = ["public"]

    menus = normalize_menus(body.menus if body.menus is not None else cur_menus, is_super_admin=False)
    perms = normalize_permissions(body.permissions if body.permissions is not None else cur_perms, is_super_admin=False)
    auds = normalize_audiences(body.audiences if body.audiences is not None else cur_auds, is_super_admin=False)
    now = utc_now_iso()

    conn.execute(
        """
        UPDATE access_levels
        SET name = ?, description = ?, base_role = ?,
            menus_json = ?, permissions_json = ?, audiences_json = ?, updated_at = ?
        WHERE id = ?
        """,
        (name, description, base_role, json.dumps(menus), json.dumps(perms), json.dumps(auds), now, level_id),
    )
    if base_role != existing["base_role"]:
        conn.execute("UPDATE users SET role = ? WHERE access_level_id = ?", (base_role, level_id))

    row = conn.execute("SELECT * FROM access_levels WHERE id = ?", (level_id,)).fetchone()
    user_count = conn.execute("SELECT COUNT(*) FROM users WHERE access_level_id = ?", (level_id,)).fetchone()[0]
    # Gene - Dec 22, 2026: Capture structured field diffs and compact +/- menu/permission diffs
    field_changes = compute_field_changes(
        {
            "name": existing["name"],
            "description": existing["description"],
            "base_role": existing["base_role"],
            "audiences": normalize_audiences(cur_auds, is_super_admin=False),
        },
        {
            "name": name,
            "description": description,
            "base_role": base_role,
            "audiences": auds,
        },
        fields=("name", "description", "base_role", "audiences"),
        labels={"base_role": "Base Role"},
    )
    menus_diff = compute_bool_map_diff(normalize_menus(cur_menus, is_super_admin=False), menus)
    if menus_diff:
        field_changes.append({"field": "menus", "label": "Menus", "from": menus_diff[0], "to": menus_diff[1]})
    perms_diff = compute_bool_map_diff(normalize_permissions(cur_perms, is_super_admin=False), perms)
    if perms_diff:
        field_changes.append({"field": "permissions", "label": "Permissions", "from": perms_diff[0], "to": perms_diff[1]})
    log_audit(
        conn,
        action="access_level.update",
        entity_type="access_level",
        entity_id=level_id,
        target_label=name,
        summary=format_changes_summary(f"Updated access level '{name}' ({existing['slug']})", field_changes),
        user=user,
        request=request,
        details={"slug": existing["slug"], "base_role": base_role, "changes": field_changes},
    )
    return _serialize_level(row, int(user_count))


@router.delete("/{level_id}")
def delete_access_level(
    level_id: int,
    request: Request,
    user=Depends(require_super_admin),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM access_levels WHERE id = ?", (level_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Access level not found")
    if existing["is_system"]:
        raise HTTPException(status_code=400, detail="Built-in system access levels cannot be deleted")

    assigned = conn.execute("SELECT COUNT(*) FROM users WHERE access_level_id = ?", (level_id,)).fetchone()[0]
    if assigned > 0:
        raise HTTPException(
            status_code=409,
            detail=f"{assigned} user(s) are currently assigned to this access level. Reassign them first.",
        )

    conn.execute("DELETE FROM access_levels WHERE id = ?", (level_id,))
    log_audit(
        conn,
        action="access_level.delete",
        entity_type="access_level",
        entity_id=level_id,
        target_label=existing["name"],
        summary=f"Deleted access level '{existing['name']}' ({existing['slug']})",
        user=user,
        request=request,
        details={"slug": existing["slug"]},
    )
    return {"ok": True}
