# Gene - Dec 30, 2026: OpenAPI 3.1 generator, contract drift auditor, cross-stack linker, and SSRF-safe Try-It runner for API Reference
from __future__ import annotations

import ipaddress
import json
import re
import sqlite3
import time
from typing import Any
from urllib.parse import quote, urlencode, urlsplit

import httpx

from .api_catalog_scanner import API_CATEGORIES, CATEGORY_BY_SLUG

_ROUTE_TOKEN_RE = re.compile(r"\{([^{}]+)\}")
_HOP_BY_HOP_HEADERS = frozenset(
    {
        "host",
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailers",
        "transfer-encoding",
        "upgrade",
        "content-length",
    }
)
MAX_TRY_IT_RESPONSE_BYTES = 256 * 1024


def _parse_route_token(raw_token: str) -> tuple[str, str]:
    """Split an ASP.NET route placeholder like 'jobId:int?' into ('jobId', 'int')."""
    cleaned = raw_token.strip().lstrip("*").rstrip("?")
    if ":" in cleaned:
        name, constraint = cleaned.split(":", 1)
        return name.strip(), constraint.strip().lower()
    return cleaned.strip(), "string"


def normalize_openapi_path(route: str) -> tuple[str, list[tuple[str, str]]]:
    """Convert ASP.NET Core constrained route template to OpenAPI '/path/{param}' and extracted (name, constraint) list."""
    raw = (route or "/").strip()
    if not raw.startswith("/"):
        raw = "/" + raw
    extracted: list[tuple[str, str]] = []

    def _repl(match: re.Match[str]) -> str:
        p_name, p_constraint = _parse_route_token(match.group(1))
        if not p_name:
            return match.group(0)
        extracted.append((p_name, p_constraint))
        return "{" + p_name + "}"

    normalized = _ROUTE_TOKEN_RE.sub(_repl, raw)
    return normalized, extracted


def _map_type_to_json_schema(raw_type: str, nullable: bool = False) -> dict[str, Any]:
    """Translate C# / catalog type strings into OpenAPI 3.1 JSON Schema objects."""
    t = (raw_type or "string").strip()
    low = t.lower().rstrip("?")
    if low.endswith("[]") or low.startswith(("list<", "ienumerable<", "icollection<", "array<")):
        inner = "string"
        if "<" in t and ">" in t:
            inner = t[t.find("<") + 1 : t.rfind(">")]
        elif low.endswith("[]"):
            inner = t[:-2]
        base: dict[str, Any] = {"type": "array", "items": _map_type_to_json_schema(inner, False)}
    elif low in ("int", "int32", "int64", "long", "short", "byte", "integer"):
        base = {"type": "integer", "format": "int64" if low in ("int64", "long") else "int32"}
    elif low in ("decimal", "double", "float", "number", "single"):
        base = {"type": "number", "format": "double"}
    elif low in ("bool", "boolean"):
        base = {"type": "boolean"}
    elif low in ("guid", "uuid"):
        base = {"type": "string", "format": "uuid"}
    elif low in ("datetime", "datetimeoffset"):
        base = {"type": "string", "format": "date-time"}
    elif low in ("dateonly", "date"):
        base = {"type": "string", "format": "date"}
    elif low in ("iformfile", "file", "stream", "byte[]"):
        base = {"type": "string", "contentMediaType": "application/octet-stream"}
    elif low in ("object", "json", "dictionary", "map"):
        base = {"type": "object", "additionalProperties": True}
    else:
        base = {"type": "string"}

    if nullable and isinstance(base.get("type"), str):
        base = {**base, "type": [base["type"], "null"]}
    return base


def _build_body_schema(fields: list[dict[str, Any]]) -> dict[str, Any]:
    """Recursively build an OpenAPI 3.1 object schema from DTO body_fields."""
    props: dict[str, Any] = {}
    required: list[str] = []
    for f in fields:
        if not isinstance(f, dict):
            continue
        fname = str(f.get("name") or "").strip()
        if not fname:
            continue
        nested = f.get("fields")
        is_nullable = bool(f.get("nullable"))
        raw_t = str(f.get("type") or "string")
        if isinstance(nested, list) and nested:
            if raw_t.endswith("[]") or raw_t.lower().startswith(("list<", "ienumerable<")):
                prop_schema: dict[str, Any] = {
                    "type": ["array", "null"] if is_nullable else "array",
                    "items": _build_body_schema(nested),
                }
            else:
                obj_s = _build_body_schema(nested)
                if is_nullable:
                    obj_s["type"] = ["object", "null"]
                prop_schema = obj_s
        else:
            prop_schema = _map_type_to_json_schema(raw_t, nullable=is_nullable)

        desc = str(f.get("description") or "").strip()
        if desc:
            prop_schema["description"] = desc
        default_val = str(f.get("default") or "").strip()
        if default_val:
            prop_schema["default"] = default_val
        props[fname] = prop_schema
        if bool(f.get("required")):
            required.append(fname)

    out: dict[str, Any] = {"type": "object", "properties": props}
    if required:
        out["required"] = required
    return out


def build_openapi_spec(
    endpoints: list[dict[str, Any]],
    *,
    server_url: str = "",
    title: str = "myFLO Platform API Reference",
    version: str = "1.0.0",
) -> dict[str, Any]:
    """Generate a valid OpenAPI 3.1.0 specification from serialized API catalog endpoints."""
    paths: dict[str, dict[str, Any]] = {}
    component_schemas: dict[str, dict[str, Any]] = {}
    signalr_hubs: list[dict[str, Any]] = []
    used_cat_slugs: set[str] = set()

    for ep in endpoints:
        method_raw = str(ep.get("http_method") or "GET").upper()
        cat_slug = str(ep.get("category") or "system-diagnostics")
        cat_meta = CATEGORY_BY_SLUG.get(cat_slug)
        tag_name = cat_meta["name"] if cat_meta else cat_slug
        used_cat_slugs.add(cat_slug)

        if method_raw == "SIGNALR":
            signalr_hubs.append(
                {
                    "route": ep.get("route"),
                    "title": ep.get("title"),
                    "summary": ep.get("summary"),
                    "auth_mode": ep.get("auth_mode"),
                    "params": ep.get("params") or [],
                }
            )
            continue

        oa_path, route_tokens = normalize_openapi_path(str(ep.get("route") or "/"))
        method_low = method_raw.lower()
        if method_low not in ("get", "post", "put", "patch", "delete", "head", "options"):
            continue

        parameters: list[dict[str, Any]] = []
        seen_params: set[tuple[str, str]] = set()
        raw_params = ep.get("params") if isinstance(ep.get("params"), list) else []

        for p in raw_params:
            if not isinstance(p, dict):
                continue
            p_name = str(p.get("name") or "").strip()
            p_in_raw = str(p.get("in") or "query").strip().lower()
            if not p_name or p_in_raw in ("body", "form", "hub_arg"):
                continue
            if p_in_raw == "header" and p_name.lower() == "authorization":
                continue
            oa_in = "path" if p_in_raw == "route" else ("header" if p_in_raw == "header" else "query")
            key = (oa_in, p_name.lower())
            if key in seen_params:
                continue
            seen_params.add(key)
            p_obj: dict[str, Any] = {
                "name": p_name,
                "in": oa_in,
                "required": True if oa_in == "path" else bool(p.get("required")),
                "schema": _map_type_to_json_schema(str(p.get("type") or "string")),
            }
            if p.get("description"):
                p_obj["description"] = str(p["description"])
            parameters.append(p_obj)

        # Gene - Dec 30, 2026: Backfill any route placeholder missing from explicit params list so OpenAPI path stays valid
        for token_name, token_constraint in route_tokens:
            if ("path", token_name.lower()) not in seen_params:
                seen_params.add(("path", token_name.lower()))
                parameters.append(
                    {
                        "name": token_name,
                        "in": "path",
                        "required": True,
                        "schema": _map_type_to_json_schema(token_constraint),
                    }
                )

        operation: dict[str, Any] = {
            "operationId": str(ep.get("slug") or f"{method_low}-{oa_path}"),
            "summary": str(ep.get("title") or oa_path),
            "tags": [tag_name],
        }
        desc_parts = [p for p in (ep.get("summary"), ep.get("usage_notes")) if p]
        if desc_parts:
            operation["description"] = "\n\n".join(str(p) for p in desc_parts)
        if parameters:
            operation["parameters"] = parameters
        if ep.get("is_deprecated"):
            operation["deprecated"] = True

        auth_mode = str(ep.get("auth_mode") or "jwt")
        if auth_mode == "jwt":
            operation["security"] = [{"bearerAuth": []}]
        elif auth_mode == "custom_auth":
            operation["security"] = [{"customAuthHeader": []}]
        else:
            operation["security"] = []

        body_fields = ep.get("body_fields") if isinstance(ep.get("body_fields"), list) else []
        sample_raw = str(ep.get("sample_request") or "").strip()
        schema_name = re.sub(r"[^A-Za-z0-9_]", "", str(ep.get("body_schema_name") or "").strip())
        form_params = [
            p for p in raw_params if isinstance(p, dict) and str(p.get("in") or "").lower() == "form"
        ]

        if form_params:
            form_props = {
                str(fp["name"]): _map_type_to_json_schema(str(fp.get("type") or "file"))
                for fp in form_params
                if fp.get("name")
            }
            operation["requestBody"] = {
                "required": any(bool(fp.get("required")) for fp in form_params),
                "content": {
                    "multipart/form-data": {
                        "schema": {"type": "object", "properties": form_props}
                    }
                },
            }
        elif body_fields or sample_raw:
            if body_fields:
                built_schema = _build_body_schema(body_fields)
                if schema_name:
                    component_schemas.setdefault(schema_name, built_schema)
                    body_schema_ref: dict[str, Any] = {"$ref": f"#/components/schemas/{schema_name}"}
                else:
                    body_schema_ref = built_schema
            else:
                body_schema_ref = {"type": "object", "additionalProperties": True}

            media_entry: dict[str, Any] = {"schema": body_schema_ref}
            if sample_raw:
                try:
                    media_entry["example"] = json.loads(sample_raw)
                except json.JSONDecodeError:
                    pass
            operation["requestBody"] = {
                "required": method_low in ("post", "put", "patch"),
                "content": {"application/json": media_entry},
            }

        status_codes = ep.get("status_codes") if isinstance(ep.get("status_codes"), list) else [200]
        responses: dict[str, Any] = {}
        resp_desc = str(ep.get("response_shape") or "JSON response")
        for code in (status_codes or [200]):
            responses[str(code)] = {"description": resp_desc if int(code) < 300 else f"HTTP {code}"}
        operation["responses"] = responses

        if ep.get("usage_areas"):
            operation["x-myflo-usage-areas"] = ep["usage_areas"]

        path_item = paths.setdefault(oa_path, {})
        if method_low in path_item:
            # Gene - Dec 30, 2026: Disambiguate rare overloaded routes by appending action slug query hint
            alt_path = f"{oa_path}#{ep.get('action_name') or ep.get('id')}"
            paths.setdefault(alt_path, {})[method_low] = operation
        else:
            path_item[method_low] = operation

    tags_list = [
        {"name": c["name"], "description": c["description"]}
        for c in API_CATEGORIES
        if c["slug"] in used_cat_slugs
    ]

    spec: dict[str, Any] = {
        "openapi": "3.1.0",
        "info": {
            "title": title,
            "version": version,
            "description": "Generated from the myFLO Help Center API Reference catalog.",
        },
        "servers": [{"url": server_url.strip() or "https://api.myflo.com.au"}],
        "tags": tags_list,
        "paths": paths,
        "components": {
            "securitySchemes": {
                "bearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                    "description": "myFLO JWT Bearer token",
                },
                "customAuthHeader": {
                    "type": "apiKey",
                    "in": "header",
                    "name": "X-API-Key",
                    "description": "Custom service or webhook authentication header",
                },
            },
            "schemas": component_schemas,
        },
    }
    if signalr_hubs:
        spec["x-signalr-hubs"] = signalr_hubs
    return spec


def audit_api_catalog(endpoints: list[dict[str, Any]]) -> dict[str, Any]:
    """Analyze API catalog completeness, contract drift, active deprecated calls, and route collisions."""
    total = len(endpoints)
    if total == 0:
        return {
            "health_score": 100,
            "summary": {
                "total_endpoints": 0,
                "with_summary_count": 0,
                "verified_usage_count": 0,
                "deprecated_count": 0,
                "anonymous_count": 0,
                "critical_count": 0,
                "warning_count": 0,
                "info_count": 0,
            },
            "findings": [],
        }

    findings: list[dict[str, Any]] = []
    route_buckets: dict[tuple[str, str], list[dict[str, Any]]] = {}
    with_summary = 0
    with_verified = 0
    deprecated_cnt = 0
    anonymous_cnt = 0

    for ep in endpoints:
        eid = int(ep.get("id") or 0)
        method = str(ep.get("http_method") or "GET").upper()
        route = str(ep.get("route") or "")
        title = str(ep.get("title") or "")
        oa_path, route_tokens = normalize_openapi_path(route)
        canonical_shape = re.sub(r"\{[^{}]+\}", "{}", oa_path.lower().rstrip("/") or "/")
        if method != "SIGNALR":
            route_buckets.setdefault((method, canonical_shape), []).append(ep)

        if str(ep.get("summary") or "").strip():
            with_summary += 1
        verified_u = int(ep.get("verified_usage_count") or 0)
        if verified_u > 0:
            with_verified += 1
        is_dep = bool(ep.get("is_deprecated"))
        if is_dep:
            deprecated_cnt += 1
        if str(ep.get("auth_mode") or "") == "anonymous":
            anonymous_cnt += 1

        if is_dep and verified_u > 0:
            findings.append(
                {
                    "severity": "critical",
                    "kind": "deprecated_active_callers",
                    "endpoint_id": eid,
                    "http_method": method,
                    "route": route,
                    "title": title,
                    "message": f"Deprecated endpoint still has {verified_u} verified code reference(s) in Where Used.",
                }
            )

        raw_params = ep.get("params") if isinstance(ep.get("params"), list) else []
        doc_route_params = {
            str(p.get("name") or "").strip().lower()
            for p in raw_params
            if isinstance(p, dict) and str(p.get("in") or "").lower() == "route" and p.get("name")
        }
        url_route_params = {name.lower() for name, _ in route_tokens if name}
        missing_in_doc = sorted(url_route_params - doc_route_params)
        extra_in_doc = sorted(doc_route_params - url_route_params)
        if missing_in_doc or extra_in_doc:
            parts: list[str] = []
            if missing_in_doc:
                parts.append(f"undocumented URL param(s): {', '.join(missing_in_doc)}")
            if extra_in_doc:
                parts.append(f"param(s) not in route template: {', '.join(extra_in_doc)}")
            findings.append(
                {
                    "severity": "warning",
                    "kind": "route_param_mismatch",
                    "endpoint_id": eid,
                    "http_method": method,
                    "route": route,
                    "title": title,
                    "message": "Route parameter mismatch (" + "; ".join(parts) + ").",
                }
            )

        if method in ("POST", "PUT", "PATCH"):
            has_body = bool(ep.get("body_fields")) or bool(str(ep.get("sample_request") or "").strip())
            has_form_or_query = any(
                isinstance(p, dict) and str(p.get("in") or "").lower() in ("form", "query", "body")
                for p in raw_params
            )
            if not has_body and not has_form_or_query:
                findings.append(
                    {
                        "severity": "warning",
                        "kind": "missing_mutation_body",
                        "endpoint_id": eid,
                        "http_method": method,
                        "route": route,
                        "title": title,
                        "message": f"{method} endpoint has no request body fields, sample JSON, or form/query parameters.",
                    }
                )

        if str(ep.get("auth_mode") or "") == "anonymous":
            findings.append(
                {
                    "severity": "info",
                    "kind": "anonymous_surface",
                    "endpoint_id": eid,
                    "http_method": method,
                    "route": route,
                    "title": title,
                    "message": "Public / anonymous endpoint without [Authorize]; confirm rate limits and input validation.",
                }
            )

    for (method, _shape), group in route_buckets.items():
        if len(group) > 1:
            routes_str = ", ".join(f"#{g['id']} ({g['route']})" for g in group[:4])
            for g in group:
                findings.append(
                    {
                        "severity": "critical",
                        "kind": "duplicate_route",
                        "endpoint_id": int(g["id"]),
                        "http_method": method,
                        "route": str(g["route"]),
                        "title": str(g["title"]),
                        "message": f"Colliding {method} route template shared by {len(group)} catalog entries: {routes_str}.",
                    }
                )

    sev_order = {"critical": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: (sev_order.get(f["severity"], 9), f["route"].lower(), f["http_method"]))

    crit_cnt = sum(1 for f in findings if f["severity"] == "critical")
    warn_cnt = sum(1 for f in findings if f["severity"] == "warning")
    info_cnt = sum(1 for f in findings if f["severity"] == "info")

    penalty = min(85, crit_cnt * 12 + warn_cnt * 3)
    doc_bonus = round((with_summary / max(1, total)) * 10)
    health_score = max(15, min(100, 90 - penalty + doc_bonus))

    return {
        "health_score": health_score,
        "summary": {
            "total_endpoints": total,
            "with_summary_count": with_summary,
            "verified_usage_count": with_verified,
            "deprecated_count": deprecated_cnt,
            "anonymous_count": anonymous_cnt,
            "critical_count": crit_cnt,
            "warning_count": warn_cnt,
            "info_count": info_cnt,
        },
        "findings": findings[:250],
    }


def resolve_endpoint_cross_links(
    conn: sqlite3.Connection,
    endpoint: dict[str, Any],
    *,
    allowed_audiences: list[str],
    can_schema: bool,
    can_playbook: bool,
) -> dict[str, Any]:
    """Connect an API endpoint to Database Map programs/tables, Help Center guides, and Dev Playbook items."""
    usages = endpoint.get("usages") if isinstance(endpoint.get("usages"), list) else []
    programs: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    matched_pids: list[int] = []

    if can_schema:
        scan_row = conn.execute("SELECT id FROM schema_scans ORDER BY id DESC LIMIT 1").fetchone()
        if scan_row:
            scan_id = int(scan_row["id"])
            explicit_pids = sorted(
                {
                    int(u["program_id"])
                    for u in usages
                    if isinstance(u, dict) and isinstance(u.get("program_id"), int) and int(u["program_id"]) > 0
                }
            )
            public_names = sorted(
                {
                    str(u.get("program_public") or "").strip().upper()
                    for u in usages
                    if isinstance(u, dict) and str(u.get("program_public") or "").strip()
                }
            )
            seen_pids: set[int] = set()
            if explicit_pids:
                ph = ",".join("?" for _ in explicit_pids)
                for pr in conn.execute(
                    f"""
                    SELECT program_id, name, public_name, folder_name, filename, table_count, sql_task_count
                    FROM schema_programs
                    WHERE scan_id = ? AND program_id IN ({ph})
                    ORDER BY program_id ASC
                    """,
                    (scan_id, *explicit_pids),
                ).fetchall():
                    pid = int(pr["program_id"])
                    seen_pids.add(pid)
                    matched_pids.append(pid)
                    programs.append(dict(pr))

            if public_names and len(programs) < 10:
                ph = ",".join("?" for _ in public_names)
                for pr in conn.execute(
                    f"""
                    SELECT program_id, name, public_name, folder_name, filename, table_count, sql_task_count
                    FROM schema_programs
                    WHERE scan_id = ? AND UPPER(public_name) IN ({ph})
                    ORDER BY program_id ASC
                    LIMIT 10
                    """,
                    (scan_id, *public_names),
                ).fetchall():
                    pid = int(pr["program_id"])
                    if pid not in seen_pids:
                        seen_pids.add(pid)
                        matched_pids.append(pid)
                        programs.append(dict(pr))

            if matched_pids:
                pph = ",".join("?" for _ in matched_pids[:20])
                for tr in conn.execute(
                    f"""
                    SELECT t.id, t.name, t.physical_name,
                           MAX(CASE WHEN u.access_mode = 'W' THEN 1 ELSE 0 END) AS has_write,
                           COUNT(DISTINCT u.program_id) AS program_hits
                    FROM schema_table_usages u
                    JOIN schema_tables t ON t.id = u.table_id
                    WHERE u.scan_id = ? AND u.program_id IN ({pph})
                    GROUP BY t.id
                    ORDER BY has_write DESC, program_hits DESC, t.name ASC
                    LIMIT 10
                    """,
                    (scan_id, *matched_pids[:20]),
                ).fetchall():
                    tables.append(
                        {
                            "id": int(tr["id"]),
                            "name": tr["name"],
                            "physical_name": tr["physical_name"],
                            "has_write": bool(tr["has_write"]),
                            "via": "program",
                        }
                    )

            # Gene - Dec 30, 2026: Fallback entity stem match from controller/route tokens when no uniPaaS bridge exists (e.g. V2 direct EF Core)
            if not tables:
                ctrl_stem = re.sub(r"(V\d+)?Controller$", "", str(endpoint.get("controller_name") or ""), flags=re.IGNORECASE)
                ctrl_stem = re.sub(r"^Offline", "", ctrl_stem, flags=re.IGNORECASE).strip()
                route_words = [
                    w for w in re.findall(r"[A-Za-z]{4,}", str(endpoint.get("route") or ""))
                    if w.lower() not in ("api", "offline", "v1", "v2", "list", "sync", "items", "data", "bootstrap")
                ]
                probes = [p.lower() for p in ([ctrl_stem] if len(ctrl_stem) >= 4 else []) + route_words[:2]]
                seen_tids: set[int] = set()
                for probe in probes[:3]:
                    stem = probe.rstrip("s")
                    if len(stem) < 4:
                        continue
                    for tr in conn.execute(
                        """
                        SELECT id, name, physical_name, program_usage_count
                        FROM schema_tables
                        WHERE scan_id = ? AND (LOWER(name) LIKE ? OR LOWER(physical_name) LIKE ?)
                        ORDER BY program_usage_count DESC, name ASC
                        LIMIT 4
                        """,
                        (scan_id, f"%{stem}%", f"%{stem}%"),
                    ).fetchall():
                        tid = int(tr["id"])
                        if tid not in seen_tids:
                            seen_tids.add(tid)
                            tables.append(
                                {
                                    "id": tid,
                                    "name": tr["name"],
                                    "physical_name": tr["physical_name"],
                                    "has_write": str(endpoint.get("http_method") or "GET").upper() != "GET",
                                    "via": "entity_match",
                                }
                            )
                    if len(tables) >= 6:
                        break

    # Gene - Dec 30, 2026: Match related Help Center guides
    guides: list[dict[str, Any]] = []
    if allowed_audiences:
        aud_ph = ",".join("?" for _ in allowed_audiences)
        public_screen_keys = [
            str(p.get("public_name") or "").strip().upper()
            for p in programs
            if str(p.get("public_name") or "").strip()
        ]
        seen_aids: set[int] = set()
        if public_screen_keys:
            sk_ph = ",".join("?" for _ in public_screen_keys)
            for ar in conn.execute(
                f"""
                SELECT DISTINCT a.id, a.slug, a.title, a.audience, COALESCE(c.name, 'General') AS category_name
                FROM article_screen_keys sk
                JOIN articles a ON a.id = sk.article_id
                LEFT JOIN categories c ON c.id = a.category_id
                WHERE UPPER(sk.screen_key) IN ({sk_ph})
                  AND a.status = 'published'
                  AND a.audience IN ({aud_ph})
                LIMIT 5
                """,
                (*public_screen_keys, *allowed_audiences),
            ).fetchall():
                seen_aids.add(int(ar["id"]))
                guides.append(dict(ar))

        if len(guides) < 4:
            kw_tokens = [
                t for t in re.findall(r"[A-Za-z0-9]{4,}", f"{endpoint.get('title', '')} {endpoint.get('category_name', '')}")
                if t.lower() not in ("endpoint", "offline", "controller", "request", "response")
            ][:4]
            if kw_tokens:
                or_q = " OR ".join(f'"{t}"*' for t in kw_tokens)
                try:
                    for ar in conn.execute(
                        f"""
                        SELECT a.id, a.slug, a.title, a.audience, COALESCE(c.name, 'General') AS category_name
                        FROM articles_fts
                        JOIN articles a ON a.id = CAST(articles_fts.article_id AS INTEGER)
                        LEFT JOIN categories c ON c.id = a.category_id
                        WHERE articles_fts MATCH ?
                          AND a.status = 'published'
                          AND a.audience IN ({aud_ph})
                        ORDER BY bm25(articles_fts, 0.0, 10.0, 5.0, 4.0, 6.0, 6.0, 1.0)
                        LIMIT 4
                        """,
                        (or_q, *allowed_audiences),
                    ).fetchall():
                        aid = int(ar["id"])
                        if aid not in seen_aids:
                            seen_aids.add(aid)
                            guides.append(dict(ar))
                except Exception:
                    pass

    playbook_items: list[dict[str, Any]] = []
    if can_playbook:
        kw_tokens = [
            t for t in re.findall(r"[A-Za-z0-9]{4,}", f"{endpoint.get('title', '')} {endpoint.get('api_group', '')}")
        ][:3]
        if kw_tokens:
            or_q = " OR ".join(f'"{t}"*' for t in kw_tokens)
            try:
                for pr in conn.execute(
                    """
                    SELECT p.id, p.slug, p.title, p.section
                    FROM dev_playbook_fts
                    JOIN dev_playbook_items p ON p.id = CAST(dev_playbook_fts.item_id AS INTEGER)
                    WHERE dev_playbook_fts MATCH ?
                    ORDER BY bm25(dev_playbook_fts, 0.0, 8.0, 3.0, 5.0, 2.0, 3.0, 4.0, 2.0)
                    LIMIT 4
                    """,
                    (or_q,),
                ).fetchall():
                    playbook_items.append(dict(pr))
            except Exception:
                pass

    return {
        "programs": programs[:10],
        "tables": tables[:10],
        "guides": guides[:5],
        "playbook": playbook_items[:4],
    }


def _validate_try_it_base_url(base_url: str) -> tuple[str, str]:
    """Validate configured Try-It target origin and reject cloud metadata / link-local hosts."""
    cleaned = (base_url or "").strip().rstrip("/")
    if not cleaned:
        raise ValueError("API Try-It target base URL is not configured (MYFLO_API_TRY_IT_BASE_URL).")
    parsed = urlsplit(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise ValueError("MYFLO_API_TRY_IT_BASE_URL must be a valid http:// or https:// base URL.")
    host = parsed.hostname.strip().lower()
    if host in ("metadata.google.internal", "metadata"):
        raise ValueError("Target host is not permitted for API Try-It requests.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_link_local or ip.is_multicast or ip.is_unspecified:
            raise ValueError("Link-local or unspecified IP addresses are not permitted.")
    except ValueError as exc:
        if "not permitted" in str(exc):
            raise
    origin = f"{parsed.scheme}://{parsed.netloc}"
    base_path = parsed.path.rstrip("/")
    return origin, base_path


async def execute_try_it_request(
    endpoint: dict[str, Any],
    *,
    base_url: str,
    path_params: dict[str, str],
    query_params: dict[str, str],
    headers: dict[str, str],
    bearer_token: str,
    body_text: str,
    timeout_sec: float = 15.0,
) -> dict[str, Any]:
    """Execute a strictly origin-locked HTTP test request against the configured MyFloAPI base URL."""
    method = str(endpoint.get("http_method") or "GET").upper()
    if method == "SIGNALR":
        raise ValueError("SignalR hubs use persistent WebSocket negotiation and cannot be invoked as a single REST call.")
    if method not in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"):
        raise ValueError(f"Unsupported HTTP method: {method}")

    origin, base_path = _validate_try_it_base_url(base_url)
    oa_path, route_tokens = normalize_openapi_path(str(endpoint.get("route") or "/"))

    # Gene - Dec 30, 2026: Substitute path parameters safely with URL segment encoding (blocks '../' or '?' injection)
    resolved_path = oa_path
    missing_tokens: list[str] = []
    provided_lower = {str(k).strip().lower(): str(v).strip() for k, v in (path_params or {}).items()}
    for token_name, _ in route_tokens:
        val = provided_lower.get(token_name.lower(), "")
        if not val:
            missing_tokens.append(token_name)
            continue
        if "/" in val or "\\" in val or ".." in val:
            raise ValueError(f"Invalid path parameter value for '{token_name}'.")
        resolved_path = resolved_path.replace("{" + token_name + "}", quote(val, safe="-._~"))

    if missing_tokens:
        raise ValueError(f"Missing required path parameter(s): {', '.join(missing_tokens)}")

    # Gene - Dec 30, 2026: Avoid double '/api' if base_url already ends with '/api' and route starts with '/api/'
    if base_path.lower().endswith("/api") and resolved_path.lower().startswith("/api/"):
        full_path = base_path + resolved_path[4:]
    else:
        full_path = f"{base_path}{resolved_path}"

    clean_query = {
        str(k).strip(): str(v)
        for k, v in (query_params or {}).items()
        if str(k).strip() and v is not None and str(v) != ""
    }
    qs = f"?{urlencode(clean_query)}" if clean_query else ""
    target_url = f"{origin}{full_path}{qs}"

    out_headers: dict[str, str] = {"Accept": "application/json, text/plain, */*"}
    for hk, hv in (headers or {}).items():
        k_clean = str(hk or "").strip()
        v_clean = str(hv or "").strip()
        if not k_clean or not v_clean:
            continue
        if k_clean.lower() in _HOP_BY_HOP_HEADERS or "\r" in k_clean or "\n" in k_clean or "\r" in v_clean or "\n" in v_clean:
            continue
        out_headers[k_clean] = v_clean

    token_clean = (bearer_token or "").strip()
    if token_clean:
        if "\r" in token_clean or "\n" in token_clean:
            raise ValueError("Invalid bearer token.")
        if token_clean.lower().startswith("bearer "):
            out_headers["Authorization"] = token_clean
        else:
            out_headers["Authorization"] = f"Bearer {token_clean}"

    content_bytes: bytes | None = None
    if method in ("POST", "PUT", "PATCH", "DELETE") and (body_text or "").strip():
        content_bytes = body_text.encode("utf-8")
        if not any(k.lower() == "content-type" for k in out_headers):
            out_headers["Content-Type"] = "application/json"

    started = time.perf_counter()
    chunks: list[bytes] = []
    total_bytes = 0
    truncated = False

    try:
        async with httpx.AsyncClient(timeout=timeout_sec, follow_redirects=False) as client:
            async with client.stream(method, target_url, headers=out_headers, content=content_bytes) as resp:
                status_code = resp.status_code
                reason = resp.reason_phrase or ""
                resp_headers = {
                    k: v
                    for k, v in resp.headers.items()
                    if k.lower() not in ("set-cookie", "www-authenticate")
                }
                async for chunk in resp.aiter_bytes():
                    remaining = MAX_TRY_IT_RESPONSE_BYTES - total_bytes
                    if remaining <= 0:
                        truncated = True
                        break
                    if len(chunk) > remaining:
                        chunks.append(chunk[:remaining])
                        total_bytes += remaining
                        truncated = True
                        break
                    chunks.append(chunk)
                    total_bytes += len(chunk)
    except httpx.TimeoutException as exc:
        raise RuntimeError(f"Request timed out after {int(timeout_sec)}s reaching {origin}.") from exc
    except httpx.RequestError as exc:
        raise RuntimeError(f"Unable to reach {origin}: {exc}") from exc

    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    raw_body = b"".join(chunks).decode("utf-8", errors="replace")
    is_json = False
    formatted_body = raw_body
    ctype = (resp_headers.get("content-type") or resp_headers.get("Content-Type") or "").lower()
    if not truncated and ("json" in ctype or raw_body.lstrip().startswith(("{", "["))):
        try:
            parsed_json = json.loads(raw_body)
            formatted_body = json.dumps(parsed_json, indent=2, ensure_ascii=False)
            is_json = True
        except json.JSONDecodeError:
            pass

    return {
        "status_code": status_code,
        "reason_phrase": reason,
        "elapsed_ms": elapsed_ms,
        "target_url": target_url,
        "response_headers": resp_headers,
        "body_text": formatted_body,
        "is_json": is_json,
        "truncated": truncated,
    }
