# Gene - Dec 29, 2026: Developer and admin API Reference router with FTS5 search, CRUD, C# controller scan, and JSON snapshot sync
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from ..auth import allowed_audiences_for_user, has_menu, has_permission, require_menu, require_permission
from ..config import get_settings
from ..database import get_db, rebuild_api_catalog_fts, sync_api_catalog_fts, utc_now_iso
from ..init_db import seed_default_api_catalog
from ..markdown_utils import slugify
from ..models.schemas import (
    ApiCatalogCreateRequest,
    ApiCatalogScanRequest,
    ApiCatalogTryItRequest,
    ApiCatalogUpdateRequest,
    ApiCatalogUsageScanRequest,
)
from ..services.api_catalog_intelligence import (
    audit_api_catalog,
    build_openapi_spec,
    execute_try_it_request,
    resolve_endpoint_cross_links,
)
from ..services.api_catalog_scanner import (
    API_CATEGORIES,
    API_GROUP_LABELS,
    CATEGORY_BY_SLUG,
    scan_csharp_api_project,
)
from ..services.api_usage_scanner import (
    USAGE_SOURCE_LABELS,
    enrich_endpoints_with_usages,
)
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit
from ..services.runtime_config import resolve_api_try_it_config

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


# Gene - Dec 30, 2026: Normalize Where Used areas, entries, and surface badges for API Reference responses
def _clean_usage_areas(raw: list[str] | str | None, usages: list[dict[str, Any]] | None = None) -> list[str]:
    items = raw if isinstance(raw, list) else _safe_json_list(raw)
    out: list[str] = []
    seen: set[str] = set()
    for val in items:
        s = str(val or "").strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    if not out and usages:
        for u in usages:
            if not isinstance(u, dict):
                continue
            s = str(u.get("area") or "").strip()
            if s and s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
    return out[:12]


def _clean_usages(raw: list[Any] | str | None) -> list[dict[str, Any]]:
    items = raw if isinstance(raw, list) else _safe_json_list(raw)
    out: list[dict[str, Any]] = []
    valid_types = set(USAGE_SOURCE_LABELS.keys())
    for item in items:
        if not isinstance(item, dict):
            continue
        src = str(item.get("source_type") or "external").strip().lower()
        if src not in valid_types:
            src = "external"
        target = str(item.get("target") or "").strip()
        if not target:
            continue
        raw_line = item.get("line")
        line_val = int(raw_line) if isinstance(raw_line, int) and raw_line > 0 else None
        raw_pid = item.get("program_id")
        pid_val = int(raw_pid) if isinstance(raw_pid, int) and raw_pid > 0 else None
        out.append(
            {
                "source_type": src,
                "area": str(item.get("area") or "").strip(),
                "target": target,
                "file": str(item.get("file") or "").strip(),
                "symbol": str(item.get("symbol") or "").strip(),
                "line": line_val,
                "program_id": pid_val,
                "program_public": str(item.get("program_public") or "").strip(),
                "program_folder": str(item.get("program_folder") or "").strip(),
                "relation": str(item.get("relation") or "").strip(),
                "via": str(item.get("via") or "").strip(),
                "snippet": str(item.get("snippet") or "").strip(),
                "inferred": bool(item.get("inferred", False)),
            }
        )
    return out[:60]


def _extract_usage_surfaces(usages: list[dict[str, Any]]) -> list[str]:
    order = ("unipaas", "chips_html", "chips_js", "offline_app", "mobile_app", "external")
    present = {str(u.get("source_type") or "") for u in usages if isinstance(u, dict)}
    return [s for s in order if s in present]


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
    usages = _clean_usages(row["usages_json"] if "usages_json" in row.keys() else "[]")
    usage_areas = _clean_usage_areas(
        row["usage_areas_json"] if "usage_areas_json" in row.keys() else "[]",
        usages,
    )
    usage_surfaces = _extract_usage_surfaces(usages)
    verified_usage_count = sum(1 for u in usages if not u.get("inferred"))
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
        "usage_areas": usage_areas,
        "usage_surfaces": usage_surfaces,
        "usage_count": len(usages),
        "verified_usage_count": verified_usage_count,
        "is_deprecated": bool(row["is_deprecated"]),
        "is_builtin": bool(row["is_builtin"]),
        "is_custom_edited": bool(row["is_custom_edited"]),
        "updated_at": str(row["updated_at"] or ""),
        "edit_version": int(row["edit_version"] or 1),
    }


def _serialize_detail(row: Any) -> dict[str, Any]:
    base = _serialize_summary(row)
    usages = _clean_usages(row["usages_json"] if "usages_json" in row.keys() else "[]")
    base.update(
        {
            "usage_notes": str(row["usage_notes"] or ""),
            "params": _safe_json_list(row["params_json"]),
            "body_fields": _safe_json_list(row["body_fields_json"]),
            "sample_request": str(row["sample_request"] or ""),
            "response_shape": str(row["response_shape"] or ""),
            "curl_example": str(row["curl_example"] or ""),
            "usages": usages,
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
        cleaned_usages = _clean_usages(item.get("usages"))
        cleaned_areas = _clean_usage_areas(item.get("usage_areas"), cleaned_usages)
        usage_areas_json = json.dumps(cleaned_areas)
        usages_json = json.dumps(cleaned_usages)
        has_incoming_usages = bool(cleaned_usages or cleaned_areas)

        found = conn.execute(
            "SELECT id, is_custom_edited, usage_areas_json, usages_json FROM api_catalog_endpoints WHERE slug = ?",
            (slug,),
        ).fetchone()

        if found:
            if bool(found["is_custom_edited"]) and not overwrite_custom_edits:
                # Refresh structural params/DTO fields while keeping human-edited summary and usage notes intact
                next_areas_json = usage_areas_json if has_incoming_usages else str(found["usage_areas_json"] or "[]")
                next_usages_json = usages_json if has_incoming_usages else str(found["usages_json"] or "[]")
                conn.execute(
                    """
                    UPDATE api_catalog_endpoints
                    SET http_method = ?, route = ?, controller_name = ?, action_name = ?,
                        source_file = ?, auth_mode = ?, params_json = ?, body_schema_name = ?,
                        body_fields_json = ?, sample_request = ?, status_codes_json = ?,
                        curl_example = ?, usage_areas_json = ?, usages_json = ?, updated_at = ?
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
                        next_areas_json,
                        next_usages_json,
                        now,
                        int(found["id"]),
                    ),
                )
                skipped_custom += 1
                continue

            next_areas_json = usage_areas_json if has_incoming_usages else str(found["usage_areas_json"] or "[]")
            next_usages_json = usages_json if has_incoming_usages else str(found["usages_json"] or "[]")
            conn.execute(
                """
                UPDATE api_catalog_endpoints
                SET http_method = ?, route = ?, title = ?, category = ?, api_group = ?,
                    controller_name = ?, action_name = ?, source_file = ?, auth_mode = ?,
                    summary = ?, usage_notes = ?, params_json = ?, body_schema_name = ?,
                    body_fields_json = ?, sample_request = ?, response_shape = ?,
                    status_codes_json = ?, curl_example = ?, tags_json = ?,
                    usage_areas_json = ?, usages_json = ?,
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
                    next_areas_json,
                    next_usages_json,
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
                    usage_areas_json, usages_json,
                    is_deprecated, is_builtin, is_custom_edited,
                    created_by, created_by_name, updated_by, updated_by_name,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?, ?, ?, ?, ?)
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
                    usage_areas_json,
                    usages_json,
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
    used_in: str = Query(default="all"),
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
    # Gene - Dec 30, 2026: Track Where Used surface facets across all catalog endpoints
    usage_surface_counts: dict[str, int] = {
        "unipaas": 0,
        "web": 0,
        "chips_html": 0,
        "chips_js": 0,
        "offline_app": 0,
        "mobile_app": 0,
        "app": 0,
        "external": 0,
        "verified": 0,
        "inferred": 0,
    }
    row_surfaces_cache: dict[int, tuple[set[str], int]] = {}

    for r in rows:
        rid = int(r["id"])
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

        usages = _clean_usages(r["usages_json"] if "usages_json" in r.keys() else "[]")
        surfaces = set(_extract_usage_surfaces(usages))
        verified_cnt = sum(1 for u in usages if not u.get("inferred"))
        row_surfaces_cache[rid] = (surfaces, verified_cnt)

        for s_key in ("unipaas", "chips_html", "chips_js", "offline_app", "mobile_app", "external"):
            if s_key in surfaces:
                usage_surface_counts[s_key] += 1
        if "chips_html" in surfaces or "chips_js" in surfaces:
            usage_surface_counts["web"] += 1
        if "offline_app" in surfaces or "mobile_app" in surfaces:
            usage_surface_counts["app"] += 1
        if verified_cnt > 0:
            usage_surface_counts["verified"] += 1
        else:
            usage_surface_counts["inferred"] += 1

    term = q.strip().lower()
    cat_filter = category.strip().lower()
    group_filter = api_group.strip().lower()
    method_filter = method.strip().upper()
    auth_filter = auth_mode.strip().lower()
    ctrl_filter = controller.strip().lower()
    used_in_filter = used_in.strip().lower()

    fts_rank_map: dict[int, float] = {}
    if term:
        tokens = re.findall(r"[a-zA-Z0-9_]+", term)
        if tokens:
            fts_expr = " AND ".join(f'"{t}"*' for t in tokens[:8])
            try:
                fts_rows = conn.execute(
                    """
                    SELECT CAST(endpoint_id AS INTEGER) AS eid,
                           bm25(api_catalog_fts, 0.0, 6.0, 2.0, 10.0, 3.0, 3.0, 5.0, 5.0, 2.0, 6.0, 6.0, 4.0, 7.0) AS score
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
                               bm25(api_catalog_fts, 0.0, 6.0, 2.0, 10.0, 3.0, 3.0, 5.0, 5.0, 2.0, 6.0, 6.0, 4.0, 7.0) AS score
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
        if used_in_filter != "all":
            surfaces, verified_cnt = row_surfaces_cache.get(rid, (set(), 0))
            if used_in_filter == "web" and not ("chips_html" in surfaces or "chips_js" in surfaces):
                continue
            elif used_in_filter == "app" and not ("offline_app" in surfaces or "mobile_app" in surfaces):
                continue
            elif used_in_filter == "verified" and verified_cnt == 0:
                continue
            elif used_in_filter == "inferred" and verified_cnt > 0:
                continue
            elif used_in_filter in ("unipaas", "chips_html", "chips_js", "offline_app", "mobile_app", "external") and used_in_filter not in surfaces:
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
                    str(r["usage_areas_json"] if "usage_areas_json" in r.keys() else ""),
                    str(r["usages_json"] if "usages_json" in r.keys() else ""),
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

    def _setting_or_default(setting_key: str, env_val: str, fallback: str) -> str:
        row_s = conn.execute("SELECT value FROM app_settings WHERE key = ?", (setting_key,)).fetchone()
        return (row_s["value"] if row_s else "").strip() or (env_val or "").strip() or fallback

    default_source_dir = _setting_or_default(
        "api_catalog_last_source_dir", settings.myflo_api_source_dir, r"C:\myFloAPI"
    )
    default_chips_dir = _setting_or_default(
        "api_catalog_last_chips_dir", settings.myflo_chips_source_dir, r"C:\Data\Websites\Chips"
    )
    default_unipaas_dir = _setting_or_default(
        "api_catalog_last_unipaas_dir", settings.myflo_unipaas_source_dir, r"C:\Data\MV101Apps\MyFlo\source"
    )
    default_offline_app_dir = _setting_or_default(
        "api_catalog_last_offline_app_dir",
        settings.myflo_offline_app_source_dir,
        r"C:\Users\developer1\Documents\Documentation\offlineapp",
    )

    try_enabled, try_base_url = resolve_api_try_it_config(conn, settings)

    return {
        "items": [_serialize_summary(r) for r in matched],
        "total": len(matched),
        "all_total": len(rows),
        "categories": categories_payload,
        "group_counts": group_counts,
        "method_counts": method_counts,
        "auth_counts": auth_counts,
        "usage_surface_counts": usage_surface_counts,
        "controllers": sorted(controllers_set),
        "can_manage": has_permission(user, "api_catalog.manage"),
        "scan_enabled": _resolve_scan_allowed(settings),
        "try_it_enabled": try_enabled,
        "try_it_base_url": try_base_url,
        "default_source_dir": default_source_dir,
        "default_chips_dir": default_chips_dir,
        "default_unipaas_dir": default_unipaas_dir,
        "default_offline_app_dir": default_offline_app_dir,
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
        "version": 2,
        "exported_at": utc_now_iso(),
        "endpoints_count": len(items),
        "categories": API_CATEGORIES,
        "items": items,
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": 'attachment; filename="myflo-api-catalog-snapshot.json"'},
    )


# Gene - Dec 30, 2026: Dynamic OpenAPI 3.1.0 export across all or filtered API Reference endpoints
@router.get("/openapi.json")
def export_openapi_spec(
    api_group: str = Query(default="all"),
    category: str = Query(default="all"),
    user=Depends(require_menu("api_catalog")),
    conn=Depends(get_db),
):
    where: list[str] = []
    params: list[Any] = []
    if api_group.strip().lower() != "all":
        where.append("LOWER(api_group) = ?")
        params.append(api_group.strip().lower())
    if category.strip().lower() != "all":
        where.append("LOWER(category) = ?")
        params.append(category.strip().lower())
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""
    rows = conn.execute(
        f"SELECT * FROM api_catalog_endpoints {where_sql} ORDER BY route ASC, http_method ASC",
        params,
    ).fetchall()
    settings = get_settings()
    _, try_base_url = resolve_api_try_it_config(conn, settings)
    spec = build_openapi_spec(
        [_serialize_detail(r) for r in rows],
        server_url=try_base_url or "https://api.myflo.com.au",
        version=str(settings.release_info.get("version") or "1.0.0"),
    )
    suffix = f"-{api_group.strip().lower()}" if api_group.strip().lower() != "all" else ""
    return JSONResponse(
        content=spec,
        headers={"Content-Disposition": f'attachment; filename="myflo-openapi-3.1{suffix}.json"'},
    )


# Gene - Dec 30, 2026: Catalog completeness and contract drift audit endpoint
@router.get("/audit")
def get_api_catalog_audit(
    user=Depends(require_menu("api_catalog")),
    conn=Depends(get_db),
):
    rows = conn.execute(
        "SELECT * FROM api_catalog_endpoints ORDER BY category ASC, api_group ASC, route ASC, http_method ASC"
    ).fetchall()
    return audit_api_catalog([_serialize_detail(r) for r in rows])


@router.get("/{endpoint_id}/cross-links")
def get_api_endpoint_cross_links(
    endpoint_id: int,
    user=Depends(require_menu("api_catalog")),
    conn=Depends(get_db),
):
    row = conn.execute("SELECT * FROM api_catalog_endpoints WHERE id = ?", (endpoint_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="API endpoint not found")
    detail = _serialize_detail(row)
    return resolve_endpoint_cross_links(
        conn,
        detail,
        allowed_audiences=allowed_audiences_for_user(user),
        can_schema=has_menu(user, "schema_map"),
        can_playbook=has_menu(user, "dev_playbook"),
    )


@router.post("/{endpoint_id}/try")
async def try_api_endpoint(
    endpoint_id: int,
    body: ApiCatalogTryItRequest,
    request: Request,
    user=Depends(require_menu("api_catalog")),
    _perm=Depends(require_permission("api_catalog.manage")),
    conn=Depends(get_db),
):
    settings = get_settings()
    enabled, base_url = resolve_api_try_it_config(conn, settings)
    if not enabled or not base_url:
        raise HTTPException(
            status_code=403,
            detail="API Try-It is disabled. Enable MYFLO_API_TRY_IT_ENABLED and set MYFLO_API_TRY_IT_BASE_URL in Studio Settings first.",
        )
    row = conn.execute("SELECT * FROM api_catalog_endpoints WHERE id = ?", (endpoint_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="API endpoint not found")
    detail = _serialize_detail(row)
    try:
        result = await execute_try_it_request(
            detail,
            base_url=base_url,
            path_params=body.path_params,
            query_params=body.query_params,
            headers=body.headers,
            bearer_token=body.bearer_token,
            body_text=body.body_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    log_audit(
        conn,
        action="api_catalog.try_it",
        entity_type="api_catalog",
        entity_id=endpoint_id,
        target_label=f"{detail['http_method']} {detail['route']}",
        summary=f"Executed Try-It {detail['http_method']} {detail['route']} -> HTTP {result['status_code']} ({result['elapsed_ms']} ms)",
        user=user,
        request=request,
        details={
            "status_code": result["status_code"],
            "elapsed_ms": result["elapsed_ms"],
            "target_url": result["target_url"],
            "has_bearer": bool(body.bearer_token.strip()),
        },
    )
    return result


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
    usages_list = _clean_usages([u.model_dump() for u in body.usages])
    usage_areas = _clean_usage_areas(body.usage_areas, usages_list)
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
            usage_areas_json, usages_json,
            is_deprecated, is_builtin, is_custom_edited,
            created_by, created_by_name, updated_by, updated_by_name,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?, ?, ?, ?, ?, ?)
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
            json.dumps(usage_areas),
            json.dumps(usages_list),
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
    if body.usages is not None:
        cleaned_u = _clean_usages([u.model_dump() for u in body.usages])
        usages_json = json.dumps(cleaned_u)
        usage_areas_json = json.dumps(_clean_usage_areas(body.usage_areas, cleaned_u))
    elif body.usage_areas is not None:
        existing_u = _clean_usages(existing["usages_json"] if "usages_json" in existing.keys() else "[]")
        usages_json = json.dumps(existing_u)
        usage_areas_json = json.dumps(_clean_usage_areas(body.usage_areas, existing_u))
    else:
        usages_json = str(existing["usages_json"] if "usages_json" in existing.keys() else "[]")
        usage_areas_json = str(existing["usage_areas_json"] if "usage_areas_json" in existing.keys() else "[]")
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
            usage_areas_json = ?, usages_json = ?,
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
            usage_areas_json,
            usages_json,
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


def _validate_optional_usage_dir(raw_path: str, allowed_env_root: str, label: str, settings) -> Path | None:
    cleaned = (raw_path or "").strip()
    if not cleaned:
        return None
    resolved = Path(cleaned).expanduser().resolve()
    if settings.is_production:
        allowed_raw = (allowed_env_root or "").strip()
        if not allowed_raw:
            raise HTTPException(
                status_code=403,
                detail=f"{label} scan is disabled in production until its source directory env setting is configured.",
            )
        allowed_root = Path(allowed_raw).expanduser().resolve()
        if resolved != allowed_root and allowed_root not in resolved.parents:
            raise HTTPException(
                status_code=403,
                detail=f"{label} directory is outside the configured allowed root.",
            )
    return resolved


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
    chips_path = _validate_optional_usage_dir(body.chips_dir, settings.myflo_chips_source_dir, "Chips web", settings)
    unipaas_path = _validate_optional_usage_dir(
        body.unipaas_dir, settings.myflo_unipaas_source_dir, "uniPaaS source", settings
    )
    offline_path = _validate_optional_usage_dir(
        body.offline_app_dir, settings.myflo_offline_app_source_dir, "Offline Mobile App", settings
    )
    try:
        scanned = await run_in_threadpool(scan_csharp_api_project, resolved)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Gene - Dec 30, 2026: Always enrich scanned endpoints with Where Used references (or inferred areas)
    items = scanned.get("items") or []
    usage_stats = await run_in_threadpool(
        lambda: enrich_endpoints_with_usages(
            items,
            chips_dir=chips_path,
            unipaas_dir=unipaas_path,
            offline_app_dir=offline_path,
        )
    )

    stats = _upsert_scanned_items(
        conn,
        items,
        user,
        overwrite_custom_edits=bool(body.overwrite_custom_edits),
    )
    now_ts = utc_now_iso()
    for setting_k, val_path in (
        ("api_catalog_last_source_dir", resolved),
        ("api_catalog_last_chips_dir", chips_path),
        ("api_catalog_last_unipaas_dir", unipaas_path),
        ("api_catalog_last_offline_app_dir", offline_path),
    ):
        if val_path is not None:
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (setting_k, str(val_path), now_ts),
            )
    log_audit(
        conn,
        action="api_catalog.scan",
        entity_type="api_catalog",
        entity_id="scan",
        target_label=scanned.get("source_name") or "MyfloAPI",
        summary=(
            f"Scanned C# API controllers ({scanned.get('controllers_scanned', 0)} controllers, "
            f"{scanned.get('endpoints_count', 0)} endpoints, "
            f"{usage_stats.get('endpoints_with_verified_usages', 0)} with Where Used matches)"
        ),
        user=user,
        request=request,
        details={**stats, "controllers_scanned": scanned.get("controllers_scanned", 0), "usage_scan": usage_stats},
    )
    return {
        "controllers_scanned": scanned.get("controllers_scanned", 0),
        "models_indexed": scanned.get("models_indexed", 0),
        "endpoints_discovered": scanned.get("endpoints_count", 0),
        **stats,
        "usage_scan": usage_stats,
    }


# Gene - Dec 30, 2026: Dedicated cross-codebase Where Used refresh for existing catalog endpoints
@router.post("/scan-usages")
async def scan_api_usages(
    body: ApiCatalogUsageScanRequest,
    request: Request,
    user=Depends(require_menu("api_catalog")),
    _perm=Depends(require_permission("api_catalog.manage")),
    conn=Depends(get_db),
):
    settings = get_settings()
    if settings.is_production and not (
        settings.myflo_chips_source_dir
        or settings.myflo_unipaas_source_dir
        or settings.myflo_offline_app_source_dir
    ):
        raise HTTPException(
            status_code=403,
            detail="Where Used folder scan is disabled in production until source paths are configured. Use Import JSON instead.",
        )

    chips_path = _validate_optional_usage_dir(body.chips_dir, settings.myflo_chips_source_dir, "Chips web", settings)
    unipaas_path = _validate_optional_usage_dir(
        body.unipaas_dir, settings.myflo_unipaas_source_dir, "uniPaaS source", settings
    )
    offline_path = _validate_optional_usage_dir(
        body.offline_app_dir, settings.myflo_offline_app_source_dir, "Offline Mobile App", settings
    )

    rows = conn.execute(
        "SELECT id, slug, http_method, route, category, api_group, controller_name, action_name, is_custom_edited, usages_json FROM api_catalog_endpoints"
    ).fetchall()
    work_items = [
        {
            "id": int(r["id"]),
            "slug": str(r["slug"]),
            "http_method": str(r["http_method"]),
            "route": str(r["route"]),
            "category": str(r["category"]),
            "api_group": str(r["api_group"]),
            "controller_name": str(r["controller_name"]),
            "action_name": str(r["action_name"]),
            "is_custom_edited": bool(r["is_custom_edited"]),
            "existing_usages_json": str(r["usages_json"] or "[]"),
        }
        for r in rows
    ]

    usage_stats = await run_in_threadpool(
        lambda: enrich_endpoints_with_usages(
            work_items,
            chips_dir=chips_path,
            unipaas_dir=unipaas_path,
            offline_app_dir=offline_path,
        )
    )

    now_ts = utc_now_iso()
    updated = 0
    preserved = 0
    for item in work_items:
        if (
            item["is_custom_edited"]
            and not body.overwrite_custom_usages
            and item["existing_usages_json"].strip() not in ("", "[]")
        ):
            preserved += 1
            continue
        conn.execute(
            "UPDATE api_catalog_endpoints SET usage_areas_json = ?, usages_json = ?, updated_at = ? WHERE id = ?",
            (
                json.dumps(item.get("usage_areas") or []),
                json.dumps(item.get("usages") or []),
                now_ts,
                item["id"],
            ),
        )
        updated += 1

    rebuild_api_catalog_fts(conn)
    for setting_k, val_path in (
        ("api_catalog_last_chips_dir", chips_path),
        ("api_catalog_last_unipaas_dir", unipaas_path),
        ("api_catalog_last_offline_app_dir", offline_path),
    ):
        if val_path is not None:
            conn.execute(
                """
                INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (setting_k, str(val_path), now_ts),
            )

    log_audit(
        conn,
        action="api_catalog.scan_usages",
        entity_type="api_catalog",
        entity_id="scan-usages",
        target_label="Where Used Cross-Reference",
        summary=(
            f"Updated Where Used references for {updated} endpoints "
            f"({usage_stats.get('endpoints_with_verified_usages', 0)} verified across {', '.join(usage_stats.get('sources_scanned') or ['inferred'])})"
        ),
        user=user,
        request=request,
        details={"updated": updated, "preserved": preserved, **usage_stats},
    )
    return {"updated": updated, "preserved": preserved, **usage_stats}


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
