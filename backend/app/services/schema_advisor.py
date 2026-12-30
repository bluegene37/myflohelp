# Gene - Dec 30, 2026: SQL Index & Schema Health Advisor plus cross-stack API, Help Guide, and Dev Playbook linker for Database Map
from __future__ import annotations

import json
import re
import sqlite3
from typing import Any


def _safe_json_list(raw: str | None) -> list[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def _extract_index_col_names(columns_json: str | None) -> list[str]:
    cols = _safe_json_list(columns_json)
    out: list[str] = []
    for item in cols:
        if isinstance(item, dict):
            name = str(item.get("name") or item.get("column") or "").strip()
        else:
            name = str(item or "").strip()
        if name:
            out.append(name)
    return out


def _safe_sql_ident(name: str, fallback: str = "Col") -> str:
    cleaned = (name or "").strip().replace("]", "]]")
    return cleaned or fallback


def _safe_index_token(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]+", "_", (name or "").strip()).strip("_")[:48] or "Col"


def _build_create_index_ddl(
    sql_schema: str,
    table_name: str,
    physical_name: str,
    col_names: list[str],
    is_unique: bool = False,
) -> str:
    schema_ident = _safe_sql_ident(sql_schema or "dbo", "dbo")
    phys_table = (physical_name or table_name or "Table").strip()
    tbl_ident = _safe_sql_ident(phys_table, "Table")
    clean_cols = [c for c in col_names if c]
    if not clean_cols:
        return ""
    idx_suffix = "_".join(_safe_index_token(c) for c in clean_cols[:3])
    idx_name = f"IX_{_safe_index_token(phys_table)}_{idx_suffix}"[:120]
    cols_sql = ", ".join(f"[{_safe_sql_ident(c)}]" for c in clean_cols)
    unique_kw = "UNIQUE " if is_unique else ""
    return f"CREATE {unique_kw}NONCLUSTERED INDEX [{idx_name}] ON [{schema_ident}].[{tbl_ident}] ({cols_sql});"


def compute_missing_indexes_for_scan(
    conn: sqlite3.Connection,
    scan_id: int,
    *,
    table_id: int | None = None,
    limit: int = 60,
) -> list[dict[str, Any]]:
    """Identify hot join, locate, range, and FK columns that lack a leading index key column."""
    tbl_filter_sql = "AND id = ?" if table_id is not None else ""
    tbl_params: tuple[Any, ...] = (scan_id, table_id) if table_id is not None else (scan_id,)

    table_rows = conn.execute(
        f"""
        SELECT id, name, physical_name, sql_schema, in_sql, sql_row_count, pk_columns_json, program_usage_count
        FROM schema_tables
        WHERE scan_id = ? {tbl_filter_sql}
        """,
        tbl_params,
    ).fetchall()
    if not table_rows:
        return []

    tables_by_id: dict[int, dict[str, Any]] = {}
    leading_indexed_by_table: dict[int, set[str]] = {}
    for tr in table_rows:
        tid = int(tr["id"])
        pks = {str(p).strip().lower() for p in _safe_json_list(tr["pk_columns_json"]) if str(p).strip()}
        tables_by_id[tid] = dict(tr)
        leading_indexed_by_table[tid] = set(pks)

    idx_filter_sql = "AND table_id = ?" if table_id is not None else ""
    for ir in conn.execute(
        f"SELECT table_id, columns_json, source, is_primary FROM schema_indexes WHERE scan_id = ? {idx_filter_sql}",
        tbl_params,
    ).fetchall():
        tid = int(ir["table_id"])
        if tid not in leading_indexed_by_table:
            continue
        t_info = tables_by_id[tid]
        # Gene - Dec 30, 2026: If table is synced with SQL Server, only trust indexes actually present in SQL ('sql_only' or 'both')
        if t_info["in_sql"] and ir["source"] == "xml_only" and not ir["is_primary"]:
            continue
        col_names = _extract_index_col_names(ir["columns_json"])
        if col_names:
            leading_indexed_by_table[tid].add(col_names[0].lower())

    col_lookup: dict[tuple[int, str], dict[str, Any]] = {}
    col_filter_sql = "AND table_id = ?" if table_id is not None else ""
    for cr in conn.execute(
        f"""
        SELECT id, table_id, name, db_column_name, data_type, sql_data_type, is_pk_xml, is_pk_sql
        FROM schema_columns
        WHERE scan_id = ? {col_filter_sql}
        """,
        tbl_params,
    ).fetchall():
        tid = int(cr["table_id"])
        c_dict = dict(cr)
        if cr["name"]:
            col_lookup[(tid, str(cr["name"]).strip().lower())] = c_dict
        if cr["db_column_name"]:
            col_lookup[(tid, str(cr["db_column_name"]).strip().lower())] = c_dict
        if (cr["is_pk_xml"] or cr["is_pk_sql"]) and tid in leading_indexed_by_table:
            if cr["name"]:
                leading_indexed_by_table[tid].add(str(cr["name"]).strip().lower())
            if cr["db_column_name"]:
                leading_indexed_by_table[tid].add(str(cr["db_column_name"]).strip().lower())

    if table_id is not None:
        link_rows = conn.execute(
            """
            SELECT from_table_id, from_col_name, to_table_id, to_col_name,
                   link_origin, exact_count, range_count, program_count, occurrence_count, confidence
            FROM schema_links
            WHERE scan_id = ? AND (to_table_id = ? OR from_table_id = ?)
            """,
            (scan_id, table_id, table_id),
        ).fetchall()
    else:
        link_rows = conn.execute(
            """
            SELECT from_table_id, from_col_name, to_table_id, to_col_name,
                   link_origin, exact_count, range_count, program_count, occurrence_count, confidence
            FROM schema_links
            WHERE scan_id = ?
            """,
            (scan_id,),
        ).fetchall()

    candidates: dict[tuple[int, str], dict[str, Any]] = {}

    def _accumulate(tid: int, raw_col: str, role: str, lr: sqlite3.Row) -> None:
        if tid not in tables_by_id:
            return
        col_clean = (raw_col or "").strip()
        if not col_clean:
            return
        col_low = col_clean.lower()
        c_meta = col_lookup.get((tid, col_low))
        db_col = str((c_meta or {}).get("db_column_name") or (c_meta or {}).get("name") or col_clean).strip()
        covered = leading_indexed_by_table.get(tid, set())
        if col_low in covered or db_col.lower() in covered:
            return
        # Gene - Dec 30, 2026: Skip low-confidence single-occurrence source columns that are only outgoing expressions
        prog_cnt = int(lr["program_count"] or 0)
        is_fk = lr["link_origin"] in ("sql_fk", "both")
        if role == "source" and not is_fk and prog_cnt < 2:
            return
        if role == "target" and not is_fk and prog_cnt < 1 and lr["confidence"] == "low":
            return

        key = (tid, db_col.lower())
        entry = candidates.get(key)
        if entry is None:
            entry = {
                "table_id": tid,
                "column_id": int(c_meta["id"]) if c_meta else None,
                "column_name": str((c_meta or {}).get("name") or col_clean),
                "db_column_name": db_col,
                "data_type": str((c_meta or {}).get("sql_data_type") or (c_meta or {}).get("data_type") or ""),
                "link_count": 0,
                "program_count_sum": 0,
                "exact_count_sum": 0,
                "range_count_sum": 0,
                "has_sql_fk": False,
                "roles": set(),
            }
            candidates[key] = entry
        entry["link_count"] += 1
        entry["program_count_sum"] += prog_cnt
        entry["exact_count_sum"] += int(lr["exact_count"] or 0)
        entry["range_count_sum"] += int(lr["range_count"] or 0)
        if is_fk:
            entry["has_sql_fk"] = True
        entry["roles"].add(role)

    for lr in link_rows:
        _accumulate(int(lr["to_table_id"]), str(lr["to_col_name"] or ""), "target", lr)
        _accumulate(int(lr["from_table_id"]), str(lr["from_col_name"] or ""), "source", lr)

    recommendations: list[dict[str, Any]] = []
    for entry in candidates.values():
        # Gene - Dec 30, 2026: Skip NVARCHAR(MAX) / TEXT / IMAGE columns which SQL Server cannot index as key columns
        dtype_low = entry["data_type"].lower()
        if "(max)" in dtype_low or dtype_low in ("text", "ntext", "image", "xml"):
            continue
        t_info = tables_by_id[entry["table_id"]]
        score = (
            entry["program_count_sum"] * 4
            + entry["exact_count_sum"] * 2
            + entry["range_count_sum"]
            + (12 if entry["has_sql_fk"] else 0)
            + (4 if "target" in entry["roles"] else 0)
        )
        if score <= 0:
            continue
        ddl = _build_create_index_ddl(
            str(t_info.get("sql_schema") or "dbo"),
            str(t_info.get("name") or ""),
            str(t_info.get("physical_name") or t_info.get("name") or ""),
            [entry["db_column_name"]],
        )
        recommendations.append(
            {
                "table_id": entry["table_id"],
                "table_name": t_info["name"],
                "physical_name": t_info["physical_name"] or t_info["name"],
                "sql_row_count": t_info["sql_row_count"],
                "column_id": entry["column_id"],
                "column_name": entry["column_name"],
                "db_column_name": entry["db_column_name"],
                "data_type": entry["data_type"],
                "link_count": entry["link_count"],
                "program_hits": entry["program_count_sum"],
                "exact_lookups": entry["exact_count_sum"],
                "range_scans": entry["range_count_sum"],
                "has_sql_fk": entry["has_sql_fk"],
                "roles": sorted(entry["roles"]),
                "impact_score": score,
                "ddl": ddl,
            }
        )

    recommendations.sort(
        key=lambda r: (
            -r["impact_score"],
            -(int(r["sql_row_count"]) if r["sql_row_count"] is not None else 0),
            r["table_name"].lower(),
            r["column_name"].lower(),
        )
    )
    return recommendations[:limit]


def compute_schema_advisor(conn: sqlite3.Connection, scan_id: int) -> dict[str, Any]:
    """Run full SQL Index & Schema Health Advisor across the active Database Map scan."""
    scan = conn.execute("SELECT * FROM schema_scans WHERE id = ?", (scan_id,)).fetchone()
    if not scan:
        raise ValueError("Schema scan not found")

    has_sql_sync = bool(scan["sql_database"] or scan["sql_synced_at"])
    missing_indexes = compute_missing_indexes_for_scan(conn, scan_id, limit=60)

    # Gene - Dec 30, 2026: XML-only indexes on tables that ARE present in SQL Server
    xml_only_indexes: list[dict[str, Any]] = []
    if has_sql_sync:
        for ir in conn.execute(
            """
            SELECT i.id, i.table_id, i.name AS index_name, i.is_unique, i.columns_json,
                   t.name AS table_name, t.physical_name, t.sql_schema, t.sql_row_count, t.program_usage_count
            FROM schema_indexes i
            JOIN schema_tables t ON t.id = i.table_id
            WHERE i.scan_id = ? AND i.source = 'xml_only' AND t.in_sql = 1
            ORDER BY t.program_usage_count DESC, COALESCE(t.sql_row_count, 0) DESC, t.name ASC
            LIMIT 50
            """,
            (scan_id,),
        ).fetchall():
            cols = _extract_index_col_names(ir["columns_json"])
            if not cols:
                continue
            xml_only_indexes.append(
                {
                    "index_id": int(ir["id"]),
                    "table_id": int(ir["table_id"]),
                    "table_name": ir["table_name"],
                    "physical_name": ir["physical_name"] or ir["table_name"],
                    "index_name": ir["index_name"],
                    "is_unique": bool(ir["is_unique"]),
                    "columns": cols,
                    "program_usage_count": int(ir["program_usage_count"] or 0),
                    "sql_row_count": ir["sql_row_count"],
                    "ddl": _build_create_index_ddl(
                        str(ir["sql_schema"] or "dbo"),
                        str(ir["table_name"] or ""),
                        str(ir["physical_name"] or ir["table_name"] or ""),
                        cols,
                        is_unique=bool(ir["is_unique"]),
                    ),
                }
            )

    missing_pk_tables = [
        {
            "table_id": int(r["id"]),
            "table_name": r["name"],
            "physical_name": r["physical_name"] or r["name"],
            "column_count": int(r["column_count"] or 0),
            "program_usage_count": int(r["program_usage_count"] or 0),
            "sql_row_count": r["sql_row_count"],
            "in_sql": bool(r["in_sql"]),
        }
        for r in conn.execute(
            """
            SELECT id, name, physical_name, column_count, program_usage_count, sql_row_count, in_sql
            FROM schema_tables
            WHERE scan_id = ?
              AND (pk_columns_json = '[]' OR pk_columns_json = '')
              AND (program_usage_count > 0 OR COALESCE(sql_row_count, 0) > 0)
            ORDER BY program_usage_count DESC, COALESCE(sql_row_count, 0) DESC, name ASC
            LIMIT 50
            """,
            (scan_id,),
        ).fetchall()
    ]

    write_hotspots = [
        {
            "table_id": int(r["table_id"]),
            "table_name": r["name"],
            "physical_name": r["physical_name"] or r["name"],
            "write_programs": int(r["write_programs"]),
            "total_programs": int(r["program_usage_count"] or 0),
            "index_count": int(r["index_count"] or 0),
            "sql_row_count": r["sql_row_count"],
            "has_pk": r["pk_columns_json"] not in ("[]", ""),
        }
        for r in conn.execute(
            """
            SELECT u.table_id, t.name, t.physical_name, t.program_usage_count,
                   t.index_count, t.sql_row_count, t.pk_columns_json,
                   COUNT(DISTINCT u.program_id) AS write_programs
            FROM schema_table_usages u
            JOIN schema_tables t ON t.id = u.table_id
            WHERE u.scan_id = ? AND u.access_mode = 'W'
            GROUP BY u.table_id
            ORDER BY write_programs DESC, t.program_usage_count DESC, t.name ASC
            LIMIT 35
            """,
            (scan_id,),
        ).fetchall()
    ]

    drift_tables: list[dict[str, Any]] = []
    if has_sql_sync:
        for dr in conn.execute(
            """
            SELECT id, name, physical_name, in_xml, in_sql, program_usage_count, sql_row_count
            FROM schema_tables
            WHERE scan_id = ? AND ((in_xml = 1 AND in_sql = 0) OR (in_xml = 0 AND in_sql = 1))
            ORDER BY program_usage_count DESC, COALESCE(sql_row_count, 0) DESC, name ASC
            LIMIT 60
            """,
            (scan_id,),
        ).fetchall():
            drift_tables.append(
                {
                    "table_id": int(dr["id"]),
                    "table_name": dr["name"],
                    "physical_name": dr["physical_name"] or dr["name"],
                    "drift_kind": "xml_only" if dr["in_xml"] and not dr["in_sql"] else "sql_only",
                    "program_usage_count": int(dr["program_usage_count"] or 0),
                    "sql_row_count": dr["sql_row_count"],
                }
            )

    return {
        "scan_id": scan_id,
        "has_sql_sync": has_sql_sync,
        "summary": {
            "missing_indexes_count": len(missing_indexes),
            "xml_only_indexes_count": len(xml_only_indexes),
            "missing_pk_count": len(missing_pk_tables),
            "write_hotspots_count": len(write_hotspots),
            "drift_tables_count": len(drift_tables),
        },
        "missing_indexes": missing_indexes,
        "xml_only_indexes": xml_only_indexes,
        "missing_pk_tables": missing_pk_tables,
        "write_hotspots": write_hotspots,
        "drift_tables": drift_tables,
    }


def resolve_table_cross_links(
    conn: sqlite3.Connection,
    scan_id: int,
    table_id: int,
    *,
    can_apis: bool,
    can_playbook: bool,
) -> dict[str, Any]:
    """Return missing index recommendations, linked API endpoints, and Dev Playbook items for a single table."""
    trow = conn.execute(
        "SELECT id, name, physical_name FROM schema_tables WHERE scan_id = ? AND id = ?",
        (scan_id, table_id),
    ).fetchone()
    if not trow:
        raise ValueError("Table not found")

    missing_idx = compute_missing_indexes_for_scan(conn, scan_id, table_id=table_id, limit=8)

    api_endpoints: list[dict[str, Any]] = []
    if can_apis:
        prog_ids = {
            int(r["program_id"])
            for r in conn.execute(
                "SELECT DISTINCT program_id FROM schema_table_usages WHERE scan_id = ? AND table_id = ? LIMIT 80",
                (scan_id, table_id),
            ).fetchall()
        }
        tname_low = str(trow["name"] or "").strip().lower()
        phys_low = str(trow["physical_name"] or "").strip().lower()
        for er in conn.execute(
            "SELECT id, http_method, route, title, api_group, usages_json FROM api_catalog_endpoints ORDER BY route ASC"
        ).fetchall():
            raw_u = str(er["usages_json"] or "")
            matched = False
            if prog_ids and '"program_id":' in raw_u:
                try:
                    usages = json.loads(raw_u)
                    if any(isinstance(u, dict) and u.get("program_id") in prog_ids for u in usages):
                        matched = True
                except json.JSONDecodeError:
                    pass
            if not matched and len(tname_low) >= 4:
                hay = f"{er['route']} {er['title']}".lower()
                if tname_low in hay or (len(phys_low) >= 4 and phys_low in hay):
                    matched = True
            if matched:
                api_endpoints.append(
                    {
                        "id": int(er["id"]),
                        "http_method": er["http_method"],
                        "route": er["route"],
                        "title": er["title"],
                        "api_group": er["api_group"],
                    }
                )
                if len(api_endpoints) >= 8:
                    break

    playbook_items: list[dict[str, Any]] = []
    if can_playbook:
        probes = [p for p in {str(trow["name"] or "").strip(), str(trow["physical_name"] or "").strip()} if len(p) >= 3]
        if probes:
            like_sql = " OR ".join("(code_snippet LIKE ? OR content_md LIKE ? OR title LIKE ?)" for _ in probes)
            params: list[str] = []
            for p in probes:
                params.extend([f"%{p}%", f"%{p}%", f"%{p}%"])
            for pr in conn.execute(
                f"SELECT id, slug, title, section FROM dev_playbook_items WHERE {like_sql} LIMIT 5",
                params,
            ).fetchall():
                playbook_items.append(dict(pr))

    return {
        "missing_indexes": missing_idx,
        "api_endpoints": api_endpoints,
        "playbook": playbook_items,
    }


def resolve_program_cross_links(
    conn: sqlite3.Connection,
    scan_id: int,
    program_id: int,
    *,
    allowed_audiences: list[str],
    can_apis: bool,
    can_broker: bool,
    can_edit_articles: bool,
) -> dict[str, Any]:
    """Return linked API Reference endpoints, Help Center guides, draft shortcut, and Broker search key for a program."""
    prow = conn.execute(
        "SELECT program_id, name, public_name, folder_name FROM schema_programs WHERE scan_id = ? AND program_id = ?",
        (scan_id, program_id),
    ).fetchone()
    if not prow:
        raise ValueError("Program not found")

    pub_name = str(prow["public_name"] or "").strip()
    prog_name = str(prow["name"] or "").strip()
    pub_upper = pub_name.upper()
    name_upper = prog_name.upper()

    api_endpoints: list[dict[str, Any]] = []
    if can_apis:
        for er in conn.execute(
            "SELECT id, http_method, route, title, api_group, usages_json FROM api_catalog_endpoints ORDER BY route ASC"
        ).fetchall():
            raw_u = str(er["usages_json"] or "")
            if not raw_u or raw_u == "[]":
                continue
            try:
                usages = json.loads(raw_u)
            except json.JSONDecodeError:
                continue
            hit = False
            for u in usages:
                if not isinstance(u, dict):
                    continue
                if u.get("program_id") == program_id:
                    hit = True
                    break
                if pub_upper and str(u.get("program_public") or "").strip().upper() == pub_upper:
                    hit = True
                    break
                if name_upper and len(name_upper) >= 5 and str(u.get("target") or "").strip().upper() == name_upper:
                    hit = True
                    break
            if hit:
                api_endpoints.append(
                    {
                        "id": int(er["id"]),
                        "http_method": er["http_method"],
                        "route": er["route"],
                        "title": er["title"],
                        "api_group": er["api_group"],
                    }
                )
                if len(api_endpoints) >= 10:
                    break

    help_guides: list[dict[str, Any]] = []
    screen_candidates = [s for s in dict.fromkeys([pub_upper, name_upper]) if s]
    if allowed_audiences and screen_candidates:
        aud_ph = ",".join("?" for _ in allowed_audiences)
        sk_ph = ",".join("?" for _ in screen_candidates)
        for ar in conn.execute(
            f"""
            SELECT DISTINCT a.id, a.slug, a.title, a.status, a.audience, sk.screen_key
            FROM article_screen_keys sk
            JOIN articles a ON a.id = sk.article_id
            WHERE UPPER(sk.screen_key) IN ({sk_ph})
              AND a.status != 'archived'
              AND a.audience IN ({aud_ph})
            ORDER BY CASE WHEN a.status = 'published' THEN 0 ELSE 1 END, a.updated_at DESC
            LIMIT 6
            """,
            (*screen_candidates, *allowed_audiences),
        ).fetchall():
            help_guides.append(dict(ar))

    screen_code = pub_upper or (name_upper if re.match(r"^[A-Z0-9_]{3,40}$", name_upper) else "")
    draft_shortcut = None
    if can_edit_articles and not help_guides:
        draft_shortcut = {
            "title": f"{prog_name or pub_name} User Guide",
            "screen": screen_code,
            "tags": (prow["folder_name"] or "unipaas").lower(),
        }

    return {
        "api_endpoints": api_endpoints,
        "help_guides": help_guides,
        "draft_guide_query": draft_shortcut,
        "broker_query": (pub_name or prog_name) if can_broker else "",
    }
