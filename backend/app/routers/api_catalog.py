# Gene - Dec 29, 2026: Developer and admin API Reference router with FTS5 search, CRUD, C# controller scan, and JSON snapshot sync
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from ..auth import has_permission, require_menu, require_permission
from ..config import get_settings
from ..database import get_db, rebuild_api_catalog_fts, sync_api_catalog_fts, utc_now_iso
from ..init_db import seed_default_api_catalog
from ..markdown_utils import slugify
from ..models.schemas import (
    ApiCatalogCreateRequest,
    ApiCatalogScanRequest,
    ApiCatalogUpdateRequest,
)
from ..services.api_catalog_scanner import (
    API_CATEGORIES,
    API_GROUP_LABELS,
    CATEGORY_BY_SLUG,
    scan_csharp_api_project,
)
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit

router = APIRouter(prefix="/api/v1/api-catalog", tags=["api-catalog"])

MAX_IMPORT_BYTES = 25 * 1024 * 1024


def _safe_json_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def _clean_tags(raw: list[str] | str | None) -> list[str]:
    items = raw if isinstance(raw, list) else _safe_json_list(raw)
    out: list[str] = []
    seen: set[str] = set()
    for val in items:
        s = str(val or "").strip().lower()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _unique_slug(conn, requested: str, exclude_id: int | None = None) -> str:
    base = slugify(requested or "api-endpoint")[:115]
    candidate = base
    suffix = 2
    while True:
        if exclude_id is None:
            row = conn.execute("SELECT id FROM api_catalog_endpoints WHERE slug = ?", (candidate,)).fetchone()
        else:
            row = conn.execute(
                "SELECT id FROM api_catalog_endpoints WHERE slug = ? AND id != ?",
                (candidate, exclude_id),
            ).fetchone()
        if not row:
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


def _serialize_summary(row: Any) -> dict[str, Any]:
    params = _safe_json_list(row["params_json"])
    body_fields = _safe_json_list(row["body_fields_json"])
    cat_slug = str(row["category"] or "system-diagnostics")
    cat_meta = CATEGORY_BY_SLUG.get(cat_slug)
    return {
        "id": int(row["id"]),
        "slug": str(row["slug"] or ""),
        "http_method": str(row["http_method"] or "GET"),
        "route": str(row["route"] or ""),
        "title": str(row["title"] or ""),
        "category": cat_slug,
        "category_name": cat_meta["name"] if cat_meta else cat_slug,
        "api_group": str(row["api_group"] or "v2"),
        "api_group_label": API_GROUP_LABELS.get(str(row["api_group"] or "v2"), str(row["api_group"] or "Custom")),
        "controller_name": str(row["controller_name"] or ""),
        "action_name": str(row["action_name"] or ""),
        "source_file": str(row["source_file"] or ""),
        "auth_mode": str(row["auth_mode"] or "jwt"),
        "summary": str(row["summary"] or ""),
        "body_schema_name": str(row["body_schema_name"] or ""),
        "param_count": len(params),
        "body_field_count": len(body_fields),
        "status_codes": _safe_json_list(row["status_codes_json"]),
        "tags": _clean_tags(row["tags_json"]),
        "is_deprecated": bool(row["is_deprecated"]),
        "is_builtin": bool(row["is_builtin"]),
        "is_custom_edited": bool(row["is_custom_edited"]),
        "updated_at": str(row["updated_at"] or ""),
        "edit_version": int(row["edit_version"] or 1),
    }


def _serialize_detail(row: Any) -> dict[str, Any]:
    base = _serialize_summary(row)
    base.update(
        {
            "usage_notes": str(row["usage_notes"] or ""),
            "params": _safe_json_list(row["params_json"]),
            "body_fields": _safe_json_list(row["body_fields_json"]),
            "sample_request": str(row["sample_request"] or ""),
            "response_shape": str(row["response_shape"] or ""),
            "curl_example": str(row["curl_example"] or ""),
            "created_by_name": str(row["created_by_name"] or ""),
            "updated_by_name": str(row["updated_by_name"] or ""),
            "created_at": str(row["created_at"] or ""),
        }
    )
    return base


def _resolve_scan_allowed(settings) -> bool:
    if settings.is_production:
        return bool((settings.myflo_api_source_dir or "").strip())
    return True


def _validate_api_source_path(raw_path: str, settings) -> Path:
    resolved = Path(raw_path).expanduser().resolve()
    if settings.is_production:
        allowed_raw = (settings.myflo_api_source_dir or "").strip()
        if not allowed_raw:
            raise HTTPException(
                status_code=403,
                detail="Server folder scan is disabled in production until MYFLO_API_SOURCE_DIR is configured. Use Import Snapshot instead.",
            )
        allowed_root = Path(allowed_raw).expanduser().resolve()
        if resolved != allowed_root and allowed_root not in resolved.parents:
            raise HTTPException(
                status_code=403,
                detail="API source directory is outside the configured MYFLO_API_SOURCE_DIR.",
            )
    return resolved


def _upsert_scanned_items(
    conn,
    items: list[dict[str, Any]],
    user: dict[str, Any],
    overwrite_custom_edits: bool = False,
) -> dict[str, int]:
    now = utc_now_iso()
    actor_id = user.get("id")
    actor_name = str(user.get("full_name") or user.get("email") or "API Scanner").strip()

    created = 0
    updated = 0
    skipped_custom = 0

    for item in items:
        if not isinstance(item, dict):
            continue
        slug = str(item.get("slug") or "").strip()
        route = str(item.get("route") or "").strip()
        title = str(item.get("title") or "").strip()
        if not slug or not route or not title:
            continue

        http_method = str(item.get("http_method") or "GET").upper()
        category = str(item.get("category") or "system-diagnostics")
        if category not in CATEGORY_BY_SLUG:
            category = "system-diagnostics"
        api_group = str(item.get("api_group") or "v2")
        auth_mode = str(item.get("auth_mode") or "jwt")

        params_json = json.dumps(item.get("params") if isinstance(item.get("params"), list) else [])
        body_fields_json = json.dumps(item.get("body_fields") if isinstance(item.get("body_fields"), list) else [])
        status_codes_json = json.dumps(item.get("status_codes") if isinstance(item.get("status_codes"), list) else [200])
        tags_json = json.dumps(_clean_tags(item.get("tags")))

        found = conn.execute(
            "SELECT id, is_custom_edited FROM api_catalog_endpoints WHERE slug = ?",
            (slug,),
        ).fetchone()

        if found:
            if bool(found["is_custom_edited"]) and not overwrite_custom_edits:
                # Refresh structural params/DTO fields while keeping human-edited summary and usage notes intact
                conn.execute(
                    """
                    UPDATE api_catalog_endpoints
                    SET http_method = ?, route = ?, controller_name = ?, action_name = ?,
                        source_file = ?, auth_mode = ?, params_json = ?, body_schema_name = ?,
                        body_fields_json = ?, sample_request = ?, status_codes_json = ?,
                        curl_example = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        http_method,
                        route,
                        str(item.get("controller_name") or ""),
                        str(item.get("action_name") or ""),
                        str(item.get("source_file") or ""),
                        auth_mode,
                        params_json,
                        str(item.get("body_schema_name") or ""),
                        body_fields_json,
                        str(item.get("sample_request") or ""),
                        status_codes_json,
                        str(item.get("curl_example") or ""),
                        now,
                        int(found["id"]),
                    ),
                )
                skipped_custom += 1
                continue

            conn.execute(
                """
                UPDATE api_catalog_endpoints
                SET http_method = ?, route = ?, title = ?, category = ?, api_group = ?,
                    controller_name = ?, action_name = ?, source_file = ?, auth_mode = ?,
                    summary = ?, usage_notes = ?, params_json = ?, body_schema_name = ?,
                    body_fields_json = ?, sample_request = ?, response_shape = ?,
                    status_codes_json = ?, curl_example = ?, tags_json = ?,
                    is_deprecated = ?, is_custom_edited = 0,
                    updated_by = ?, updated_by_name = ?, updated_at = ?,
                    edit_version = COALESCE(edit_version, 1) + 1
                WHERE id = ?
                """,
                (
                    http_method,
                    route,
                    title,
                    category,
                    api_group,
                    str(item.get("controller_name") or ""),
                    str(item.get("action_name") or ""),
                    str(item.get("source_file") or ""),
                    auth_mode,
                    str(item.get("summary") or ""),
                    str(item.get("usage_notes") or ""),
                    params_json,
                    str(item.get("body_schema_name") or ""),
                    body_fields_json,
                    str(item.get("sample_request") or ""),
                    str(item.get("response_shape") or ""),
                    status_codes_json,
                    str(item.get("curl_example") or ""),
                    tags_json,
                    1 if item.get("is_deprecated") else 0,
                    actor_id,
                    actor_name,
                    now,
                    int(found["id"]),
                ),
            )
            updated += 1
        else:
            conn.execute(
                """
                INSERT INTO api_catalog_endpoints (
                    slug, http_method, route, title, category, api_group,
                    controller_name, action_name, source_file, auth_mode,
                    summary, usage_notes, params_json, body_schema_name,
                    body_fields_json, sample_request, response_shape,
                    status_codes_json, curl_example, tags_json,
                    is_deprecated, is_builtin, is_custom_edited,
                    created_by, created_by_name, updated_by, updated_by_name,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?, ?, ?, ?, ?)
                """,
                (
                    slug,
                    http_method,
                    route,
                    title,
                    category,
                    api_group,
                    str(item.get("controller_name") or ""),
                    str(item.get("action_name") or ""),
                    str(item.get("source_file") or ""),
                    auth_mode,
                    str(item.get("summary") or ""),
                    str(item.get("usage_notes") or ""),
                    params_json,
                    str(item.get("body_schema_name") or ""),
                    body_fields_json,
                    str(item.get("sample_request") or ""),
                    str(item.get("response_shape") or ""),
                    status_codes_json,
                    str(item.get("curl_example") or ""),
                    tags_json,
                    1 if item.get("is_deprecated") else 0,
                    actor_id,
                    actor_name,
                    actor_id,
                    actor_name,
                    now,
                    now,
                ),
            )
            created += 1

    rebuild_api_catalog_fts(conn)
    return {"created": created, "updated": updated, "preserved_custom_edits": skipped_custom}


@router.get("")
def list_api_endpoints(
    q: str = Query(default="", max_length=150),
    category: str = Query(default="all"),
    api_group: str = Query(default="all"),
    method: str = Query(default="all"),
    auth_mode: str = Query(default="all"),
    controller: str = Query(default="all"),
    deprecated_only: bool = Query(default=False),
    user=Depends(require_menu("api_catalog")),
    conn=Depends(get_db),
):
    rows = conn.execute(
        """
        SELECT * FROM api_catalog_endpoints
        ORDER BY category ASC, api_group ASC, route ASC, http_method ASC
        """
    ).fetchall()

    # Build global facets across all endpoints
    cat_counts: dict[str, int] = {c["slug"]: 0 for c in API_CATEGORIES}
    group_counts: dict[str, int] = {}
    method_counts: dict[str, int] = {}
    auth_counts: dict[str, int] = {}
    controllers_set: set[str] = set()

    for r in rows:
        c = str(r["category"] or "system-diagnostics")
        cat_counts[c] = cat_counts.get(c, 0) + 1
        g = str(r["api_group"] or "v2")
        group_counts[g] = group_counts.get(g, 0) + 1
        m = str(r["http_method"] or "GET").upper()
        method_counts[m] = method_counts.get(m, 0) + 1
        a = str(r["auth_mode"] or "jwt")
        auth_counts[a] = auth_counts.get(a, 0) + 1
        ctrl = str(r["controller_name"] or "").strip()
        if ctrl:
            controllers_set.add(ctrl)

    term = q.strip().lower()
    cat_filter = category.strip().lower()
    group_filter = api_group.strip().lower()
    method_filter = method.strip().upper()
    auth_filter = auth_mode.strip().lower()
    ctrl_filter = controller.strip().lower()

    fts_rank_map: dict[int, float] = {}
    if term:
        tokens = re.findall(r"[a-zA-Z0-9_]+", term)
        if tokens:
            fts_expr = " AND ".join(f'"{t}"*' for t in tokens[:8])
            try:
                fts_rows = conn.execute(
                    """
                    SELECT CAST(endpoint_id AS INTEGER) AS eid,
                           bm25(api_catalog_fts, 0.0, 6.0, 2.0, 10.0, 3.0, 3.0, 5.0, 5.0, 2.0, 6.0, 6.0, 4.0) AS score
                    FROM api_catalog_fts
                    WHERE api_catalog_fts MATCH ?
                    ORDER BY score ASC
                    """,
                    (fts_expr,),
                ).fetchall()
                if not fts_rows and len(tokens) > 1:
                    or_expr = " OR ".join(f'"{t}"*' for t in tokens[:8])
                    fts_rows = conn.execute(
                        """
                        SELECT CAST(endpoint_id AS INTEGER) AS eid,
                               bm25(api_catalog_fts, 0.0, 6.0, 2.0, 10.0, 3.0, 3.0, 5.0, 5.0, 2.0, 6.0, 6.0, 4.0) AS score
                        FROM api_catalog_fts
                        WHERE api_catalog_fts MATCH ?
                        ORDER BY score ASC
                        """,
                        (or_expr,),
                    ).fetchall()
                for fr in fts_rows:
                    fts_rank_map[int(fr["eid"])] = float(fr["score"])
            except Exception:
                fts_rank_map = {}

    matched: list[Any] = []
    for r in rows:
        rid = int(r["id"])
        if cat_filter != "all" and str(r["category"] or "").lower() != cat_filter:
            continue
        if group_filter != "all" and str(r["api_group"] or "").lower() != group_filter:
            continue
        if method_filter != "ALL" and str(r["http_method"] or "").upper() != method_filter:
            continue
        if auth_filter != "all" and str(r["auth_mode"] or "").lower() != auth_filter:
            continue
        if ctrl_filter != "all" and str(r["controller_name"] or "").lower() != ctrl_filter:
            continue
        if deprecated_only and not bool(r["is_deprecated"]):
            continue
        if term and rid not in fts_rank_map:
            hay = " ".join(
                [
                    str(r["http_method"] or ""),
                    str(r["route"] or ""),
                    str(r["title"] or ""),
                    str(r["controller_name"] or ""),
                    str(r["action_name"] or ""),
                    str(r["summary"] or ""),
                    str(r["usage_notes"] or ""),
                    str(r["body_schema_name"] or ""),
                    str(r["params_json"] or ""),
                    str(r["body_fields_json"] or ""),
                    str(r["tags_json"] or ""),
                ]
            ).lower()
            if term not in hay:
                continue
        matched.append(r)

    cat_order = {c["slug"]: c["sort_order"] for c in API_CATEGORIES}
    if term and fts_rank_map:
        matched.sort(
            key=lambda r: (
                0 if int(r["id"]) in fts_rank_map else 1,
                fts_rank_map.get(int(r["id"]), 9999.0),
                str(r["route"] or "").lower(),
            )
        )
    else:
        matched.sort(
            key=lambda r: (
                cat_order.get(str(r["category"] or ""), 999),
                str(r["api_group"] or ""),
                str(r["route"] or "").lower(),
                str(r["http_method"] or ""),
            )
        )

    categories_payload = [
        {**c, "count": cat_counts.get(c["slug"], 0)}
        for c in API_CATEGORIES
    ]
    settings = get_settings()
    last_scan_row = conn.execute(
        "SELECT value FROM app_settings WHERE key = 'api_catalog_last_source_dir'"
    ).fetchone()
    default_source_dir = (
        (last_scan_row["value"] if last_scan_row else "").strip()
        or (settings.myflo_api_source_dir or "").strip()
        or r"C:\myFloAPI"
    )

    return {
        "items": [_serialize_summary(r) for r in matched],
        "total": len(matched),
        "all_total": len(rows),
        "categories": categories_payload,
        "group_counts": group_counts,
        "method_counts": method_counts,
        "auth_counts": auth_counts,
        "controllers": sorted(controllers_set),
        "can_manage": has_permission(user, "api_catalog.manage"),
        "scan_enabled": _resolve_scan_allowed(settings),
        "default_source_dir": default_source_dir,
    }


@router.get("/export")
def export_api_catalog(
    user=Depends(require_menu("api_catalog")),
    conn=Depends(get_db),
):
    rows = conn.execute(
        "SELECT * FROM api_catalog_endpoints ORDER BY category ASC, api_group ASC, route ASC, http_method ASC"
    ).fetchall()
    items = [_serialize_detail(r) for r in rows]
    payload = {
        "version": 1,
        "exported_at": utc_now_iso(),
        "endpoints_count": len(items),
        "categories": API_CATEGORIES,
        "items": items,
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": 'attachment; filename="myflo-api-catalog-snapshot.json"'},
    )


@router.get("/{endpoint_id}")
def get_api_endpoint(
    endpoint_id: int,
    user=Depends(require_menu("api_catalog")),
    conn=Depends(get_db),
):
    row = conn.execute(
        "SELECT * FROM api_catalog_endpoints WHERE id = ?",
        (endpoint_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="API endpoint not found")
    return _serialize_detail(row)


@router.post("", status_code=201)
def create_api_endpoint(
    body: ApiCatalogCreateRequest,
    request: Request,
    user=Depends(require_menu("api_catalog")),
    _perm=Depends(require_permission("api_catalog.manage")),
    conn=Depends(get_db),
):
    route = body.route.strip()
    if not route.startswith("/"):
        route = "/" + route
    title = body.title.strip()
    category = body.category.strip().lower()
    if category not in CATEGORY_BY_SLUG:
        category = "system-diagnostics"

    slug_seed = body.slug.strip() if body.slug else f"{body.http_method.lower()}-{route}"
    slug = _unique_slug(conn, slug_seed)
    params_list = [p.model_dump(by_alias=True) for p in body.params]
    body_fields_list = [bf.model_dump() for bf in body.body_fields]
    tags = _clean_tags(body.tags)
    status_codes = [int(c) for c in (body.status_codes or [200]) if 100 <= int(c) <= 599] or [200]
    actor_name = str(user.get("full_name") or user.get("email") or "").strip()
    now = utc_now_iso()

    cur = conn.execute(
        """
        INSERT INTO api_catalog_endpoints (
            slug, http_method, route, title, category, api_group,
            controller_name, action_name, source_file, auth_mode,
            summary, usage_notes, params_json, body_schema_name,
            body_fields_json, sample_request, response_shape,
            status_codes_json, curl_example, tags_json,
            is_deprecated, is_builtin, is_custom_edited,
            created_by, created_by_name, updated_by, updated_by_name,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?, ?, ?, ?, ?, ?)
        """,
        (
            slug,
            body.http_method,
            route,
            title,
            category,
            body.api_group,
            body.controller_name.strip(),
            body.action_name.strip(),
            body.source_file.strip(),
            body.auth_mode,
            body.summary.strip(),
            body.usage_notes.strip(),
            json.dumps(params_list),
            body.body_schema_name.strip(),
            json.dumps(body_fields_list),
            body.sample_request,
            body.response_shape.strip(),
            json.dumps(status_codes),
            body.curl_example,
            json.dumps(tags),
            1 if body.is_deprecated else 0,
            user.get("id"),
            actor_name,
            user.get("id"),
            actor_name,
            now,
            now,
        ),
    )
    endpoint_id = int(cur.lastrowid)
    sync_api_catalog_fts(conn, endpoint_id)

    log_audit(
        conn,
        action="api_catalog.create",
        entity_type="api_catalog",
        entity_id=endpoint_id,
        target_label=f"{body.http_method} {route}",
        summary=f"Created API endpoint '{body.http_method} {route}' ({title})",
        user=user,
        request=request,
        details={"category": category, "api_group": body.api_group},
    )
    row = conn.execute("SELECT * FROM api_catalog_endpoints WHERE id = ?", (endpoint_id,)).fetchone()
    return _serialize_detail(row)


@router.patch("/{endpoint_id}")
def update_api_endpoint(
    endpoint_id: int,
    body: ApiCatalogUpdateRequest,
    request: Request,
    user=Depends(require_menu("api_catalog")),
    _perm=Depends(require_permission("api_catalog.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute(
        "SELECT * FROM api_catalog_endpoints WHERE id = ?",
        (endpoint_id,),
    ).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="API endpoint not found")

    current_version = int(existing["edit_version"] or 1)
    if body.expected_version is not None and int(body.expected_version) != current_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Edit conflict: this API endpoint was updated by another session "
                f"(server version {current_version}, your copy is version {body.expected_version})."
            ),
        )

    http_method = body.http_method if body.http_method is not None else str(existing["http_method"])
    route = body.route.strip() if body.route is not None else str(existing["route"])
    if route and not route.startswith("/"):
        route = "/" + route
    title = body.title.strip() if body.title is not None else str(existing["title"])
    slug = (
        _unique_slug(conn, body.slug.strip(), exclude_id=endpoint_id)
        if body.slug is not None and body.slug.strip()
        else str(existing["slug"])
    )
    category = (
        body.category.strip().lower()
        if body.category is not None
        else str(existing["category"])
    )
    if category not in CATEGORY_BY_SLUG:
        category = "system-diagnostics"
    api_group = body.api_group if body.api_group is not None else str(existing["api_group"])
    controller_name = (
        body.controller_name.strip()
        if body.controller_name is not None
        else str(existing["controller_name"])
    )
    action_name = (
        body.action_name.strip()
        if body.action_name is not None
        else str(existing["action_name"])
    )
    source_file = (
        body.source_file.strip()
        if body.source_file is not None
        else str(existing["source_file"])
    )
    auth_mode = body.auth_mode if body.auth_mode is not None else str(existing["auth_mode"])
    summary = body.summary.strip() if body.summary is not None else str(existing["summary"])
    usage_notes = body.usage_notes.strip() if body.usage_notes is not None else str(existing["usage_notes"])
    params_json = (
        json.dumps([p.model_dump(by_alias=True) for p in body.params])
        if body.params is not None
        else str(existing["params_json"])
    )
    body_schema_name = (
        body.body_schema_name.strip()
        if body.body_schema_name is not None
        else str(existing["body_schema_name"])
    )
    body_fields_json = (
        json.dumps([bf.model_dump() for bf in body.body_fields])
        if body.body_fields is not None
        else str(existing["body_fields_json"])
    )
    sample_request = (
        body.sample_request
        if body.sample_request is not None
        else str(existing["sample_request"])
    )
    response_shape = (
        body.response_shape.strip()
        if body.response_shape is not None
        else str(existing["response_shape"])
    )
    status_codes_json = (
        json.dumps([int(c) for c in body.status_codes if 100 <= int(c) <= 599] or [200])
        if body.status_codes is not None
        else str(existing["status_codes_json"])
    )
    curl_example = body.curl_example if body.curl_example is not None else str(existing["curl_example"])
    tags_json = (
        json.dumps(_clean_tags(body.tags))
        if body.tags is not None
        else str(existing["tags_json"])
    )
    is_deprecated = (
        (1 if body.is_deprecated else 0)
        if body.is_deprecated is not None
        else int(existing["is_deprecated"] or 0)
    )
    actor_name = str(user.get("full_name") or user.get("email") or "").strip()
    now = utc_now_iso()

    conn.execute(
        """
        UPDATE api_catalog_endpoints
        SET slug = ?, http_method = ?, route = ?, title = ?, category = ?, api_group = ?,
            controller_name = ?, action_name = ?, source_file = ?, auth_mode = ?,
            summary = ?, usage_notes = ?, params_json = ?, body_schema_name = ?,
            body_fields_json = ?, sample_request = ?, response_shape = ?,
            status_codes_json = ?, curl_example = ?, tags_json = ?,
            is_deprecated = ?, is_custom_edited = 1,
            updated_by = ?, updated_by_name = ?, updated_at = ?, edit_version = ?
        WHERE id = ?
        """,
        (
            slug,
            http_method,
            route,
            title,
            category,
            api_group,
            controller_name,
            action_name,
            source_file,
            auth_mode,
            summary,
            usage_notes,
            params_json,
            body_schema_name,
            body_fields_json,
            sample_request,
            response_shape,
            status_codes_json,
            curl_example,
            tags_json,
            is_deprecated,
            user.get("id"),
            actor_name,
            now,
            current_version + 1,
            endpoint_id,
        ),
    )
    sync_api_catalog_fts(conn, endpoint_id)

    field_changes = compute_field_changes(
        {
            "http_method": existing["http_method"],
            "route": existing["route"],
            "title": existing["title"],
            "category": existing["category"],
            "auth_mode": existing["auth_mode"],
            "summary": existing["summary"],
            "usage_notes": existing["usage_notes"],
            "is_deprecated": bool(existing["is_deprecated"]),
        },
        {
            "http_method": http_method,
            "route": route,
            "title": title,
            "category": category,
            "auth_mode": auth_mode,
            "summary": summary,
            "usage_notes": usage_notes,
            "is_deprecated": bool(is_deprecated),
        },
        fields=("http_method", "route", "title", "category", "auth_mode", "summary", "usage_notes", "is_deprecated"),
        labels={"http_method": "Method", "auth_mode": "Auth", "usage_notes": "Usage Notes", "is_deprecated": "Deprecated"},
        long_text_fields={"summary", "usage_notes"},
    )
    log_audit(
        conn,
        action="api_catalog.update",
        entity_type="api_catalog",
        entity_id=endpoint_id,
        target_label=f"{http_method} {route}",
        summary=format_changes_summary(f"Updated API endpoint '{http_method} {route}'", field_changes),
        user=user,
        request=request,
        details={"category": category, "changes": field_changes},
    )
    row = conn.execute("SELECT * FROM api_catalog_endpoints WHERE id = ?", (endpoint_id,)).fetchone()
    return _serialize_detail(row)


@router.delete("/{endpoint_id}")
def delete_api_endpoint(
    endpoint_id: int,
    request: Request,
    user=Depends(require_menu("api_catalog")),
    _perm=Depends(require_permission("api_catalog.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute(
        "SELECT id, http_method, route, title, category FROM api_catalog_endpoints WHERE id = ?",
        (endpoint_id,),
    ).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="API endpoint not found")

    conn.execute("DELETE FROM api_catalog_endpoints WHERE id = ?", (endpoint_id,))
    sync_api_catalog_fts(conn, endpoint_id)
    log_audit(
        conn,
        action="api_catalog.delete",
        entity_type="api_catalog",
        entity_id=endpoint_id,
        target_label=f"{existing['http_method']} {existing['route']}",
        summary=f"Deleted API endpoint '{existing['http_method']} {existing['route']}'",
        user=user,
        request=request,
        details={"category": existing["category"], "title": existing["title"]},
    )
    return {"deleted": True, "id": endpoint_id}


@router.post("/scan")
async def scan_api_project(
    body: ApiCatalogScanRequest,
    request: Request,
    user=Depends(require_menu("api_catalog")),
    _perm=Depends(require_permission("api_catalog.manage")),
    conn=Depends(get_db),
):
    settings = get_settings()
    resolved = _validate_api_source_path(body.source_dir, settings)
    try:
        scanned = await run_in_threadpool(scan_csharp_api_project, resolved)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    stats = _upsert_scanned_items(
        conn,
        scanned.get("items") or [],
        user,
        overwrite_custom_edits=bool(body.overwrite_custom_edits),
    )
    conn.execute(
        """
        INSERT INTO app_settings (key, value, updated_at) VALUES ('api_catalog_last_source_dir', ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (str(resolved), utc_now_iso()),
    )
    log_audit(
        conn,
        action="api_catalog.scan",
        entity_type="api_catalog",
        entity_id="scan",
        target_label=scanned.get("source_name") or "MyfloAPI",
        summary=(
            f"Scanned C# API controllers ({scanned.get('controllers_scanned', 0)} controllers, "
            f"{scanned.get('endpoints_count', 0)} endpoints)"
        ),
        user=user,
        request=request,
        details={**stats, "controllers_scanned": scanned.get("controllers_scanned", 0)},
    )
    return {
        "controllers_scanned": scanned.get("controllers_scanned", 0),
        "models_indexed": scanned.get("models_indexed", 0),
        "endpoints_discovered": scanned.get("endpoints_count", 0),
        **stats,
    }


@router.post("/import")
async def import_api_snapshot(
    request: Request,
    file: UploadFile = File(...),
    overwrite_custom_edits: bool = Query(default=False),
    user=Depends(require_menu("api_catalog")),
    _perm=Depends(require_permission("api_catalog.manage")),
    conn=Depends(get_db),
):
    raw_bytes = await file.read(MAX_IMPORT_BYTES + 1)
    if len(raw_bytes) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=413, detail="Snapshot file exceeds 25 MB limit.")
    try:
        parsed = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Uploaded file is not valid UTF-8 JSON.") from exc

    items = parsed.get("items") if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else None)
    if not isinstance(items, list) or not items:
        raise HTTPException(status_code=400, detail="Snapshot JSON must include a non-empty 'items' array.")

    stats = _upsert_scanned_items(
        conn,
        items,
        user,
        overwrite_custom_edits=overwrite_custom_edits,
    )
    log_audit(
        conn,
        action="api_catalog.import",
        entity_type="api_catalog",
        entity_id="import",
        target_label=file.filename or "snapshot.json",
        summary=f"Imported API Reference snapshot ({len(items)} endpoints)",
        user=user,
        request=request,
        details=stats,
    )
    return {"imported_total": len(items), **stats}


@router.post("/reseed")
def reseed_api_catalog(
    request: Request,
    user=Depends(require_menu("api_catalog")),
    _perm=Depends(require_permission("api_catalog.manage")),
    conn=Depends(get_db),
):
    now = utc_now_iso()
    result = seed_default_api_catalog(conn, now, user.get("id"), only_missing=True)
    log_audit(
        conn,
        action="api_catalog.reseed",
        entity_type="api_catalog",
        entity_id="seed",
        target_label="Built-in API Reference",
        summary=f"Restored {result.get('seeded', 0)} missing built-in API endpoints",
        user=user,
        request=request,
        details=result,
    )
    return result
