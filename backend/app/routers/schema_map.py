# Gene - Dec 19, 2026: API router for Database & Table Map (uniPaaS XML scanner, SQL Server sync, graph, links, and program usage)
from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ..auth import require_menu, require_permission
from ..config import get_settings
from ..database import get_db, utc_now_iso
from ..services.audit_service import log_audit
from ..services.schema_scanner import export_scan_snapshot, ingest_scanner_payload, run_rust_scanner
from ..services.schema_sql_sync import (
    fetch_sql_server_metadata,
    find_sqlcmd_executable,
    merge_sql_metadata_into_scan,
)

router = APIRouter(prefix="/api/v1/schema-map", tags=["schema-map"])

MAX_IMPORT_SNAPSHOT_BYTES = 120 * 1024 * 1024
_CONF_RANK = {"high": 3, "medium": 2, "low": 1}


class SchemaScanRequest(BaseModel):
    source_dir: str = Field(..., min_length=1, max_length=500)
    include_unused: bool = False
    include_orphans: bool = False
    sync_sql: bool = True
    sql_server: str = Field(default="localhost", max_length=200)
    sql_database: str = Field(default="myFLODemo", max_length=150)
    sql_auth_mode: str = Field(default="windows", pattern="^(windows|sql)$")
    sql_user: str = Field(default="", max_length=120)
    sql_password: str = Field(default="", max_length=200)


class SqlSyncRequest(BaseModel):
    sql_server: str = Field(default="localhost", max_length=200)
    sql_database: str = Field(default="myFLODemo", max_length=150)
    sql_auth_mode: str = Field(default="windows", pattern="^(windows|sql)$")
    sql_user: str = Field(default="", max_length=120)
    sql_password: str = Field(default="", max_length=200)


def _get_latest_scan(conn) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM schema_scans ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d["warnings"] = json.loads(d.pop("warnings_json", "[]") or "[]")
    except json.JSONDecodeError:
        d["warnings"] = []
    return d


def _get_setting(conn, key: str, fallback: str = "") -> str:
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    val = (row["value"] if row else "").strip()
    return val or fallback


def _save_setting(conn, key: str, value: str) -> None:
    conn.execute(
        """
        INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (key, value.strip(), utc_now_iso()),
    )


def _safe_json_list(raw: str | None) -> list[Any]:
    try:
        val = json.loads(raw or "[]")
        return val if isinstance(val, list) else []
    except json.JSONDecodeError:
        return []


def _mermaid_ident(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", (name or "").strip()).strip("_")
    return cleaned or "Table"


def _serialize_table_row(r) -> dict[str, Any]:
    return {
        "id": r["id"],
        "xml_id": r["xml_id"],
        "name": r["name"],
        "physical_name": r["physical_name"],
        "data_source": r["data_source"],
        "folder_name": r["folder_name"],
        "object_type": r["object_type"],
        "comment": r["comment"],
        "position_index": r["position_index"],
        "sql_schema": r["sql_schema"],
        "in_xml": bool(r["in_xml"]),
        "in_sql": bool(r["in_sql"]),
        "sql_row_count": r["sql_row_count"],
        "column_count": r["column_count"],
        "index_count": r["index_count"],
        "sql_index_count": r["sql_index_count"],
        "pk_columns": _safe_json_list(r["pk_columns_json"]),
        "outgoing_link_count": r["outgoing_link_count"],
        "incoming_link_count": r["incoming_link_count"],
        "program_usage_count": r["program_usage_count"],
    }


def _serialize_link_row(r, from_table: str, to_table: str, top_programs: list[str] | None = None) -> dict[str, Any]:
    return {
        "id": r["id"],
        "from_table_id": r["from_table_id"],
        "from_table": from_table,
        "from_column": r["from_col_name"],
        "from_col_xml_id": r["from_col_xml_id"],
        "to_table_id": r["to_table_id"],
        "to_table": to_table,
        "to_column": r["to_col_name"],
        "to_col_xml_id": r["to_col_xml_id"],
        "link_origin": r["link_origin"],
        "fk_name": r["fk_name"],
        "via_kinds": _safe_json_list(r["via_kinds_json"]),
        "link_modes": _safe_json_list(r["link_modes_json"]),
        "exact_count": r["exact_count"],
        "range_count": r["range_count"],
        "program_count": r["program_count"],
        "occurrence_count": r["occurrence_count"],
        "is_target_pk": bool(r["is_target_pk"]),
        "confidence": r["confidence"],
        "top_programs": top_programs or [],
    }


@router.get("/summary")
def get_schema_summary(
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    settings = get_settings()
    scan = _get_latest_scan(conn)
    data_sources: list[dict[str, Any]] = []
    folders: list[dict[str, Any]] = []
    if scan:
        scan_id = scan["id"]
        data_sources = [
            {"name": r["data_source"] or "(Unspecified)", "count": r["cnt"]}
            for r in conn.execute(
                """
                SELECT data_source, COUNT(*) AS cnt
                FROM schema_tables WHERE scan_id = ?
                GROUP BY data_source ORDER BY cnt DESC, data_source ASC
                """,
                (scan_id,),
            ).fetchall()
        ]
        folders = [
            {"name": r["folder_name"] or "(Root)", "raw": r["folder_name"], "count": r["cnt"]}
            for r in conn.execute(
                """
                SELECT folder_name, COUNT(*) AS cnt
                FROM schema_tables WHERE scan_id = ?
                GROUP BY folder_name ORDER BY folder_name ASC
                """,
                (scan_id,),
            ).fetchall()
        ]

    return {
        "scan": scan,
        "facets": {
            "data_sources": data_sources,
            "folders": folders,
        },
        "capabilities": {
            "local_scan_enabled": settings.folder_scan_enabled,
            "rust_scanner_available": settings.schema_scanner_path.is_file(),
            "sqlcmd_available": find_sqlcmd_executable() is not None,
        },
        "defaults": {
            "source_dir": _get_setting(conn, "schema_source_dir", settings.myflo_unipaas_source_dir),
            "sql_server": _get_setting(conn, "schema_sql_server", settings.myflo_schema_sql_server),
            "sql_database": _get_setting(conn, "schema_sql_database", settings.myflo_schema_sql_database),
        },
    }


def _fetch_top_peers_for_tables(
    conn,
    scan_id: int,
    table_ids: list[int],
    limit_per_table: int = 4,
) -> dict[int, list[dict[str, Any]]]:
    """Return top connected peer tables per table ID for Card Grid preview chips."""
    # Gene - Dec 19, 2026: Preload top connected tables so cards show clickable previews
    if not table_ids:
        return {}
    id_set = set(table_ids)
    agg: dict[tuple[int, int, str], dict[str, Any]] = {}
    for start in range(0, len(table_ids), 200):
        chunk = table_ids[start : start + 200]
        ph = ",".join("?" for _ in chunk)
        rows = conn.execute(
            f"""
            SELECT l.from_table_id, ft.name AS from_name,
                   l.to_table_id, tt.name AS to_name,
                   l.link_origin, l.confidence, l.program_count
            FROM schema_links l
            JOIN schema_tables ft ON ft.id = l.from_table_id
            JOIN schema_tables tt ON tt.id = l.to_table_id
            WHERE l.scan_id = ?
              AND (l.from_table_id IN ({ph}) OR l.to_table_id IN ({ph}))
            """,
            [scan_id, *chunk, *chunk],
        ).fetchall()
        for r in rows:
            fid, tid = int(r["from_table_id"]), int(r["to_table_id"])
            conf = r["confidence"] or "low"
            is_fk = r["link_origin"] in ("sql_fk", "both")
            rank = (4 if is_fk else _CONF_RANK.get(conf, 1))
            progs = int(r["program_count"] or 0)
            if fid == tid:
                if fid in id_set:
                    _bump_peer(agg, fid, fid, r["from_name"], "self", rank, conf, progs)
                continue
            if fid in id_set:
                _bump_peer(agg, fid, tid, r["to_name"], "out", rank, conf, progs)
            if tid in id_set:
                _bump_peer(agg, tid, fid, r["from_name"], "in", rank, conf, progs)

    grouped: dict[int, list[dict[str, Any]]] = {}
    for (owner_id, _peer_id, _direction), info in agg.items():
        grouped.setdefault(owner_id, []).append(info)

    result: dict[int, list[dict[str, Any]]] = {}
    for owner_id, items in grouped.items():
        items.sort(key=lambda x: (-x["_rank"], -x["_progs"], -x["link_count"], x["table_name"].lower()))
        result[owner_id] = [
            {
                "table_id": it["table_id"],
                "table_name": it["table_name"],
                "direction": it["direction"],
                "link_count": it["link_count"],
                "confidence": it["confidence"],
            }
            for it in items[:limit_per_table]
        ]
    return result


def _bump_peer(
    agg: dict[tuple[int, int, str], dict[str, Any]],
    owner_id: int,
    peer_id: int,
    peer_name: str,
    direction: str,
    rank: int,
    conf: str,
    progs: int,
) -> None:
    key = (owner_id, peer_id, direction)
    entry = agg.get(key)
    if entry is None:
        agg[key] = {
            "table_id": peer_id,
            "table_name": peer_name,
            "direction": direction,
            "link_count": 1,
            "confidence": conf,
            "_rank": rank,
            "_progs": progs,
        }
    else:
        entry["link_count"] += 1
        if rank > entry["_rank"]:
            entry["_rank"] = rank
            entry["confidence"] = conf
        if progs > entry["_progs"]:
            entry["_progs"] = progs


@router.get("/tables")
def list_schema_tables(
    q: str = Query(default="", max_length=150),
    data_source: str = Query(default=""),
    folder: str = Query(default=""),
    has_links: str = Query(default="all"),
    pk_status: str = Query(default="all"),
    sync_status: str = Query(default="all"),
    sort: str = Query(default="connections"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=10, le=200),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}
    scan_id = scan["id"]

    where = ["t.scan_id = ?"]
    params: list[Any] = [scan_id]

    term = q.strip()
    if term:
        like = f"%{term}%"
        where.append(
            "(t.name LIKE ? OR t.physical_name LIKE ? OR EXISTS ("
            "SELECT 1 FROM schema_columns c WHERE c.table_id = t.id AND (c.name LIKE ? OR c.db_column_name LIKE ?)"
            "))"
        )
        params.extend([like, like, like, like])

    if data_source:
        if data_source == "(Unspecified)":
            where.append("t.data_source = ''")
        else:
            where.append("t.data_source = ?")
            params.append(data_source)

    if folder:
        if folder == "__root__":
            where.append("t.folder_name = ''")
        else:
            where.append("t.folder_name = ?")
            params.append(folder)

    if has_links == "yes":
        where.append("(t.outgoing_link_count + t.incoming_link_count) > 0")
    elif has_links == "no":
        where.append("(t.outgoing_link_count + t.incoming_link_count) = 0")

    if pk_status == "with_pk":
        where.append("t.pk_columns_json != '[]'")
    elif pk_status == "missing_pk":
        where.append("t.pk_columns_json = '[]'")

    if sync_status == "both":
        where.append("t.in_xml = 1 AND t.in_sql = 1")
    elif sync_status == "xml_only":
        where.append("t.in_xml = 1 AND t.in_sql = 0")
    elif sync_status == "sql_only":
        where.append("t.in_xml = 0 AND t.in_sql = 1")

    order_sql = {
        "name": "t.name ASC",
        "programs": "t.program_usage_count DESC, t.name ASC",
        "columns": "t.column_count DESC, t.name ASC",
        "indexes": "t.index_count DESC, t.name ASC",
        "rows": "COALESCE(t.sql_row_count, -1) DESC, t.name ASC",
    }.get(sort, "(t.outgoing_link_count + t.incoming_link_count) DESC, t.program_usage_count DESC, t.name ASC")

    where_clause = " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) FROM schema_tables t WHERE {where_clause}", params).fetchone()[0]
    offset = (page - 1) * page_size
    rows = conn.execute(
        f"""
        SELECT t.* FROM schema_tables t
        WHERE {where_clause}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    ).fetchall()
    # Gene - Dec 19, 2026: Attach top connected peer tables for clickable Card Grid previews
    peers_map = _fetch_top_peers_for_tables(conn, scan_id, [int(r["id"]) for r in rows])
    items = []
    for r in rows:
        item = _serialize_table_row(r)
        item["connected_tables"] = peers_map.get(int(r["id"]), [])
        items.append(item)
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def _fetch_top_programs_for_links(conn, link_ids: list[int], limit_per_link: int = 4) -> dict[int, list[str]]:
    if not link_ids:
        return {}
    out: dict[int, list[str]] = {}
    # Chunk to stay well under SQLite parameter limit
    for start in range(0, len(link_ids), 400):
        chunk = link_ids[start : start + 400]
        ph = ",".join("?" for _ in chunk)
        rows = conn.execute(
            f"""
            SELECT DISTINCT link_id, program_name
            FROM schema_link_usages
            WHERE link_id IN ({ph})
            ORDER BY link_id ASC, program_name ASC
            """,
            chunk,
        ).fetchall()
        for r in rows:
            lst = out.setdefault(r["link_id"], [])
            if len(lst) < limit_per_link:
                lst.append(r["program_name"])
    return out


@router.get("/tables/{table_id}")
def get_schema_table_detail(
    table_id: int,
    usage_q: str = Query(default="", max_length=120),
    usage_kind: str = Query(default="all"),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available yet")
    scan_id = scan["id"]

    trow = conn.execute(
        "SELECT * FROM schema_tables WHERE id = ? AND scan_id = ?",
        (table_id, scan_id),
    ).fetchone()
    if not trow:
        raise HTTPException(status_code=404, detail="Table not found")

    table_info = _serialize_table_row(trow)

    # Fetch outgoing & incoming links first so we can enrich column rows inline
    out_rows = conn.execute(
        """
        SELECT l.*, tt.name AS peer_name
        FROM schema_links l
        JOIN schema_tables tt ON tt.id = l.to_table_id
        WHERE l.scan_id = ? AND l.from_table_id = ?
        ORDER BY CASE l.confidence WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                 l.program_count DESC, tt.name ASC, l.from_col_name ASC
        """,
        (scan_id, table_id),
    ).fetchall()
    in_rows = conn.execute(
        """
        SELECT l.*, ft.name AS peer_name
        FROM schema_links l
        JOIN schema_tables ft ON ft.id = l.from_table_id
        WHERE l.scan_id = ? AND l.to_table_id = ?
        ORDER BY CASE l.confidence WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                 l.program_count DESC, ft.name ASC, l.from_col_name ASC
        """,
        (scan_id, table_id),
    ).fetchall()

    all_link_ids = [r["id"] for r in out_rows] + [r["id"] for r in in_rows]
    top_progs = _fetch_top_programs_for_links(conn, all_link_ids)

    outgoing = [_serialize_link_row(r, table_info["name"], r["peer_name"], top_progs.get(r["id"], [])) for r in out_rows]
    incoming = [_serialize_link_row(r, r["peer_name"], table_info["name"], top_progs.get(r["id"], [])) for r in in_rows]

    out_by_col: dict[str, list[dict[str, Any]]] = {}
    for l in outgoing:
        out_by_col.setdefault(l["from_column"].lower(), []).append(
            {
                "link_id": l["id"],
                "table_id": l["to_table_id"],
                "table": l["to_table"],
                "column": l["to_column"],
                "confidence": l["confidence"],
                "link_origin": l["link_origin"],
                "program_count": l["program_count"],
            }
        )
    in_by_col: dict[str, list[dict[str, Any]]] = {}
    for l in incoming:
        in_by_col.setdefault(l["to_column"].lower(), []).append(
            {
                "link_id": l["id"],
                "table_id": l["from_table_id"],
                "table": l["from_table"],
                "column": l["from_column"],
                "confidence": l["confidence"],
                "link_origin": l["link_origin"],
                "program_count": l["program_count"],
            }
        )

    col_rows = conn.execute(
        "SELECT * FROM schema_columns WHERE scan_id = ? AND table_id = ? ORDER BY ordinal ASC, id ASC",
        (scan_id, table_id),
    ).fetchall()
    columns = []
    for c in col_rows:
        cname_low = c["name"].lower()
        columns.append(
            {
                "id": c["id"],
                "xml_col_id": c["xml_col_id"],
                "ordinal": c["ordinal"],
                "name": c["name"],
                "db_column_name": c["db_column_name"],
                "data_type": c["data_type"],
                "sql_data_type": c["sql_data_type"],
                "picture": c["picture"],
                "size_len": c["size_len"],
                "decimals": c["decimals"],
                "nullable": bool(c["nullable"]),
                "default_value": c["default_value"],
                "is_pk_xml": bool(c["is_pk_xml"]),
                "is_pk_sql": bool(c["is_pk_sql"]),
                "is_fk_sql": bool(c["is_fk_sql"]),
                "outgoing_links": out_by_col.get(cname_low, []),
                "incoming_links": in_by_col.get(cname_low, []),
            }
        )

    idx_rows = conn.execute(
        """
        SELECT * FROM schema_indexes
        WHERE scan_id = ? AND table_id = ?
        ORDER BY is_primary DESC,
                 CASE source WHEN 'both' THEN 0 WHEN 'sql_only' THEN 1 ELSE 2 END,
                 name ASC
        """,
        (scan_id, table_id),
    ).fetchall()
    indexes = [
        {
            "id": i["id"],
            "xml_index_id": i["xml_index_id"],
            "name": i["name"],
            "physical_name": i["physical_name"],
            "source": i["source"],
            "index_type": i["index_type"],
            "is_primary": bool(i["is_primary"]),
            "is_position_index": bool(i["is_position_index"]),
            "is_unique": bool(i["is_unique"]),
            "is_unique_constraint": bool(i["is_unique_constraint"]),
            "is_clustered": bool(i["is_clustered"]),
            "columns": _safe_json_list(i["columns_json"]),
            "included_columns": _safe_json_list(i["included_columns_json"]),
            "filter_definition": i["filter_definition"],
        }
        for i in idx_rows
    ]

    # Table usages ("where used")
    u_where = ["scan_id = ?", "table_id = ?"]
    u_params: list[Any] = [scan_id, table_id]
    if usage_kind and usage_kind != "all":
        u_where.append("usage_kind = ?")
        u_params.append(usage_kind)
    if usage_q.strip():
        like = f"%{usage_q.strip()}%"
        u_where.append("(program_name LIKE ? OR program_file LIKE ? OR task_path LIKE ? OR program_folder LIKE ?)")
        u_params.extend([like, like, like, like])
    usage_rows = conn.execute(
        f"""
        SELECT * FROM schema_table_usages
        WHERE {' AND '.join(u_where)}
        ORDER BY program_name ASC, task_path ASC, usage_kind ASC
        LIMIT 500
        """,
        u_params,
    ).fetchall()
    usages_total = conn.execute(
        f"SELECT COUNT(*) FROM schema_table_usages WHERE {' AND '.join(u_where)}",
        u_params,
    ).fetchone()[0]
    usages = [
        {
            "program_id": u["program_id"],
            "program_name": u["program_name"],
            "program_file": u["program_file"],
            "program_folder": u["program_folder"],
            "task_path": u["task_path"],
            "usage_kind": u["usage_kind"],
            "access_mode": u["access_mode"],
            "initial_mode": u["initial_mode"],
            "is_unused": bool(u["is_unused"]),
        }
        for u in usage_rows
    ]

    return {
        "table": table_info,
        "columns": columns,
        "indexes": indexes,
        "outgoing_links": outgoing,
        "incoming_links": incoming,
        "usages": usages,
        "usages_total": usages_total,
    }


@router.get("/tables/{table_id}/graph")
def get_table_graph(
    table_id: int,
    min_confidence: str = Query(default="medium", pattern="^(high|medium|low)$"),
    max_neighbors: int = Query(default=14, ge=4, le=60),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available yet")
    scan_id = scan["id"]

    center = conn.execute(
        "SELECT * FROM schema_tables WHERE id = ? AND scan_id = ?",
        (table_id, scan_id),
    ).fetchone()
    if not center:
        raise HTTPException(status_code=404, detail="Table not found")

    allowed = [k for k, v in _CONF_RANK.items() if v >= _CONF_RANK[min_confidence]]
    ph = ",".join("?" for _ in allowed)

    raw_links = conn.execute(
        f"""
        SELECT l.*, ft.name AS from_name, tt.name AS to_name,
               ft.column_count AS from_cols, tt.column_count AS to_cols,
               ft.pk_columns_json AS from_pk, tt.pk_columns_json AS to_pk
        FROM schema_links l
        JOIN schema_tables ft ON ft.id = l.from_table_id
        JOIN schema_tables tt ON tt.id = l.to_table_id
        WHERE l.scan_id = ?
          AND (l.from_table_id = ? OR l.to_table_id = ?)
          AND (l.confidence IN ({ph}) OR l.link_origin IN ('sql_fk','both'))
        ORDER BY CASE l.link_origin WHEN 'both' THEN 0 WHEN 'sql_fk' THEN 1 ELSE 2 END,
                 CASE l.confidence WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                 l.program_count DESC
        """,
        [scan_id, table_id, table_id, *allowed],
    ).fetchall()

    # Rank neighbors separately for incoming & outgoing
    in_score: dict[int, int] = {}
    out_score: dict[int, int] = {}
    node_meta: dict[int, dict[str, Any]] = {
        center["id"]: {
            "id": center["id"],
            "name": center["name"],
            "column_count": center["column_count"],
            "pk_columns": _safe_json_list(center["pk_columns_json"]),
            "role": "center",
        }
    }
    for r in raw_links:
        score = (_CONF_RANK.get(r["confidence"], 1) * 100) + int(r["program_count"] or 0)
        if r["from_table_id"] == table_id and r["to_table_id"] != table_id:
            tid = r["to_table_id"]
            out_score[tid] = max(out_score.get(tid, 0), score)
            node_meta.setdefault(
                tid,
                {
                    "id": tid,
                    "name": r["to_name"],
                    "column_count": r["to_cols"],
                    "pk_columns": _safe_json_list(r["to_pk"]),
                    "role": "outgoing",
                },
            )
        elif r["to_table_id"] == table_id and r["from_table_id"] != table_id:
            fid = r["from_table_id"]
            in_score[fid] = max(in_score.get(fid, 0), score)
            node_meta.setdefault(
                fid,
                {
                    "id": fid,
                    "name": r["from_name"],
                    "column_count": r["from_cols"],
                    "pk_columns": _safe_json_list(r["from_pk"]),
                    "role": "incoming",
                },
            )

    half = max(2, max_neighbors // 2)
    top_out = [tid for tid, _ in sorted(out_score.items(), key=lambda kv: -kv[1])[:half]]
    top_in = [fid for fid, _ in sorted(in_score.items(), key=lambda kv: -kv[1])[: max_neighbors - len(top_out)]]
    keep_ids = {table_id, *top_out, *top_in}

    # Mark nodes connected both ways cleanly
    nodes = []
    for nid in keep_ids:
        meta = dict(node_meta[nid])
        if nid != table_id:
            if nid in out_score and nid in in_score:
                meta["role"] = "both"
            elif nid in out_score:
                meta["role"] = "outgoing"
            else:
                meta["role"] = "incoming"
        nodes.append(meta)

    edges = []
    for r in raw_links:
        if r["from_table_id"] not in keep_ids or r["to_table_id"] not in keep_ids:
            continue
        edges.append(
            {
                "id": r["id"],
                "from_table_id": r["from_table_id"],
                "from_table": r["from_name"],
                "from_column": r["from_col_name"],
                "to_table_id": r["to_table_id"],
                "to_table": r["to_name"],
                "to_column": r["to_col_name"],
                "confidence": r["confidence"],
                "link_origin": r["link_origin"],
                "via_kinds": _safe_json_list(r["via_kinds_json"]),
                "program_count": r["program_count"],
                "fk_name": r["fk_name"],
            }
        )

    # Build Mermaid ER diagram snippet
    m_lines = ["erDiagram"]
    seen_pairs: set[tuple[str, str, str, str]] = set()
    for e in edges[:24]:
        a = _mermaid_ident(e["from_table"])
        b = _mermaid_ident(e["to_table"])
        lbl = f"{e['from_column']} -> {e['to_column']}"
        if e["link_origin"] in ("sql_fk", "both"):
            lbl += " (FK)"
        key = (a, b, e["from_column"], e["to_column"])
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        m_lines.append(f'  {a} }}o--|| {b} : "{lbl}"')

    return {
        "center_table_id": center["id"],
        "nodes": sorted(nodes, key=lambda n: (0 if n["role"] == "center" else 1, n["name"])),
        "edges": edges,
        "total_matching_edges": len(raw_links),
        "mermaid": "\n".join(m_lines),
    }


@router.get("/links")
def list_schema_links(
    q: str = Query(default="", max_length=150),
    table: str = Query(default="", max_length=120),
    program: str = Query(default="", max_length=150),
    via: str = Query(default="all"),
    origin: str = Query(default="all"),
    confidence: str = Query(default="all"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=10, le=200),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}
    scan_id = scan["id"]

    where = ["l.scan_id = ?"]
    params: list[Any] = [scan_id]

    if q.strip():
        like = f"%{q.strip()}%"
        where.append(
            "(ft.name LIKE ? OR l.from_col_name LIKE ? OR tt.name LIKE ? OR l.to_col_name LIKE ? OR l.fk_name LIKE ?)"
        )
        params.extend([like, like, like, like, like])
    if table.strip():
        tlike = f"%{table.strip()}%"
        where.append("(ft.name LIKE ? OR tt.name LIKE ?)")
        params.extend([tlike, tlike])
    if program.strip():
        plike = f"%{program.strip()}%"
        where.append(
            "EXISTS (SELECT 1 FROM schema_link_usages u WHERE u.link_id = l.id AND (u.program_name LIKE ? OR u.program_file LIKE ?))"
        )
        params.extend([plike, plike])
    if via and via != "all":
        where.append("l.via_kinds_json LIKE ?")
        params.append(f'%"{via}"%')
    if origin and origin != "all":
        where.append("l.link_origin = ?")
        params.append(origin)
    if confidence and confidence != "all":
        where.append("l.confidence = ?")
        params.append(confidence)

    where_clause = " AND ".join(where)
    total = conn.execute(
        f"""
        SELECT COUNT(*)
        FROM schema_links l
        JOIN schema_tables ft ON ft.id = l.from_table_id
        JOIN schema_tables tt ON tt.id = l.to_table_id
        WHERE {where_clause}
        """,
        params,
    ).fetchone()[0]
    offset = (page - 1) * page_size
    rows = conn.execute(
        f"""
        SELECT l.*, ft.name AS from_table, tt.name AS to_table
        FROM schema_links l
        JOIN schema_tables ft ON ft.id = l.from_table_id
        JOIN schema_tables tt ON tt.id = l.to_table_id
        WHERE {where_clause}
        ORDER BY CASE l.link_origin WHEN 'both' THEN 0 WHEN 'sql_fk' THEN 1 ELSE 2 END,
                 CASE l.confidence WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                 l.program_count DESC, ft.name ASC
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    ).fetchall()
    top_progs = _fetch_top_programs_for_links(conn, [r["id"] for r in rows])
    return {
        "items": [_serialize_link_row(r, r["from_table"], r["to_table"], top_progs.get(r["id"], [])) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/links/{link_id}/usages")
def get_link_usages(
    link_id: int,
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available yet")
    rows = conn.execute(
        """
        SELECT * FROM schema_link_usages
        WHERE scan_id = ? AND link_id = ?
        ORDER BY program_name ASC, task_path ASC, via ASC
        LIMIT 500
        """,
        (scan["id"], link_id),
    ).fetchall()
    return {
        "items": [
            {
                "program_id": r["program_id"],
                "program_name": r["program_name"],
                "program_file": r["program_file"],
                "program_folder": r["program_folder"],
                "task_path": r["task_path"],
                "via": r["via"],
                "link_mode": r["link_mode"],
                "match_kind": r["match_kind"],
                "resolution": r["resolution"],
                "expression_snippet": r["expression_snippet"],
                "is_unused": bool(r["is_unused"]),
            }
            for r in rows
        ],
        "total": len(rows),
    }


@router.get("/programs")
def list_schema_programs(
    q: str = Query(default="", max_length=150),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=10, le=200),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}
    scan_id = scan["id"]

    where = ["p.scan_id = ?"]
    params: list[Any] = [scan_id]
    if q.strip():
        like = f"%{q.strip()}%"
        where.append("(p.name LIKE ? OR p.filename LIKE ? OR p.folder_name LIKE ? OR p.public_name LIKE ? OR CAST(p.program_id AS TEXT) = ?)")
        params.extend([like, like, like, like, q.strip()])

    where_clause = " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) FROM schema_programs p WHERE {where_clause}", params).fetchone()[0]
    offset = (page - 1) * page_size
    rows = conn.execute(
        f"""
        SELECT p.*,
               (SELECT COUNT(DISTINCT u.table_id) FROM schema_table_usages u WHERE u.scan_id = p.scan_id AND u.program_id = p.program_id) AS table_count,
               (SELECT COUNT(DISTINCT lu.link_id) FROM schema_link_usages lu WHERE lu.scan_id = p.scan_id AND lu.program_id = p.program_id) AS link_count
        FROM schema_programs p
        WHERE {where_clause}
        ORDER BY table_count DESC, link_count DESC, p.name ASC
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    ).fetchall()
    return {
        "items": [
            {
                "program_id": r["program_id"],
                "name": r["name"],
                "public_name": r["public_name"],
                "folder_name": r["folder_name"],
                "filename": r["filename"],
                "task_type": r["task_type"],
                "last_modified": r["last_modified"],
                "is_unused": bool(r["is_unused"]),
                "is_orphan": bool(r["is_orphan"]),
                "table_count": r["table_count"],
                "link_count": r["link_count"],
            }
            for r in rows
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/programs/{program_id}")
def get_schema_program_detail(
    program_id: int,
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available yet")
    scan_id = scan["id"]

    prow = conn.execute(
        "SELECT * FROM schema_programs WHERE scan_id = ? AND program_id = ?",
        (scan_id, program_id),
    ).fetchone()
    if not prow:
        raise HTTPException(status_code=404, detail="Program not found")

    table_rows = conn.execute(
        """
        SELECT u.*, t.name AS table_name, t.data_source, t.id AS table_id
        FROM schema_table_usages u
        JOIN schema_tables t ON t.id = u.table_id
        WHERE u.scan_id = ? AND u.program_id = ?
        ORDER BY t.name ASC, u.task_path ASC, u.usage_kind ASC
        """,
        (scan_id, program_id),
    ).fetchall()
    link_rows = conn.execute(
        """
        SELECT lu.*, l.from_table_id, l.from_col_name, l.to_table_id, l.to_col_name,
               l.confidence, l.link_origin, ft.name AS from_table, tt.name AS to_table
        FROM schema_link_usages lu
        JOIN schema_links l ON l.id = lu.link_id
        JOIN schema_tables ft ON ft.id = l.from_table_id
        JOIN schema_tables tt ON tt.id = l.to_table_id
        WHERE lu.scan_id = ? AND lu.program_id = ?
        ORDER BY ft.name ASC, l.from_col_name ASC, tt.name ASC
        """,
        (scan_id, program_id),
    ).fetchall()

    return {
        "program": {
            "program_id": prow["program_id"],
            "name": prow["name"],
            "public_name": prow["public_name"],
            "folder_name": prow["folder_name"],
            "filename": prow["filename"],
            "task_type": prow["task_type"],
            "last_modified": prow["last_modified"],
            "is_unused": bool(prow["is_unused"]),
            "is_orphan": bool(prow["is_orphan"]),
        },
        "tables": [
            {
                "table_id": r["table_id"],
                "table_name": r["table_name"],
                "data_source": r["data_source"],
                "task_path": r["task_path"],
                "usage_kind": r["usage_kind"],
                "access_mode": r["access_mode"],
                "initial_mode": r["initial_mode"],
            }
            for r in table_rows
        ],
        "links": [
            {
                "link_id": r["link_id"],
                "from_table_id": r["from_table_id"],
                "from_table": r["from_table"],
                "from_column": r["from_col_name"],
                "to_table_id": r["to_table_id"],
                "to_table": r["to_table"],
                "to_column": r["to_col_name"],
                "confidence": r["confidence"],
                "link_origin": r["link_origin"],
                "task_path": r["task_path"],
                "via": r["via"],
                "link_mode": r["link_mode"],
                "match_kind": r["match_kind"],
                "resolution": r["resolution"],
                "expression_snippet": r["expression_snippet"],
            }
            for r in link_rows
        ],
    }


@router.post("/scan")
def run_schema_scan(
    body: SchemaScanRequest,
    request: Request,
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    settings = get_settings()
    if settings.is_vercel:
        raise HTTPException(
            status_code=400,
            detail="Local Rust scanning is unavailable in serverless staging. Import a JSON snapshot instead.",
        )
    if not settings.folder_scan_enabled:
        raise HTTPException(
            status_code=403,
            detail="Local server scanning is disabled in production. Import a JSON snapshot instead.",
        )

    try:
        payload = run_rust_scanner(
            source_dir=body.source_dir,
            include_unused=body.include_unused,
            include_orphans=body.include_orphans,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    sql_meta = None
    sql_warning = ""
    if body.sync_sql:
        try:
            sql_meta = fetch_sql_server_metadata(
                server=body.sql_server,
                database=body.sql_database,
                auth_mode=body.sql_auth_mode,
                sql_user=body.sql_user,
                sql_password=body.sql_password,
            )
        except (ValueError, RuntimeError) as exc:
            sql_warning = str(exc)

    result = ingest_scanner_payload(conn, payload, user_id=user["id"], sql_meta=sql_meta, replace_previous=True)
    # Save non-secret defaults only
    _save_setting(conn, "schema_source_dir", body.source_dir)
    _save_setting(conn, "schema_sql_server", body.sql_server)
    _save_setting(conn, "schema_sql_database", body.sql_database)

    log_audit(
        conn,
        action="schema_map.scan",
        entity_type="schema_scan",
        entity_id=str(result["scan"].get("id", "")),
        target_label=body.source_dir,
        summary=(
            f"Scanned uniPaaS XML ({result['scan'].get('tables_count', 0)} tables, "
            f"{result['scan'].get('links_count', 0)} links, "
            f"{result['scan'].get('programs_scanned', 0)} programs)"
            + (f" + SQL {body.sql_server}/{body.sql_database}" if sql_meta else "")
        ),
        user=user,
        request=request,
        details={"include_unused": body.include_unused, "sync_sql": bool(sql_meta), "sql_warning": sql_warning},
    )
    return {**result, "sql_warning": sql_warning}


@router.post("/sync-sql")
def sync_sql_metadata(
    body: SqlSyncRequest,
    request: Request,
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    settings = get_settings()
    if settings.is_vercel:
        raise HTTPException(
            status_code=400,
            detail="Direct SQL Server sync is unavailable in serverless staging. Import a JSON snapshot instead.",
        )
    if not settings.folder_scan_enabled:
        raise HTTPException(
            status_code=403,
            detail="Direct SQL Server sync is disabled in production. Import a JSON snapshot instead.",
        )

    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=400, detail="Run an XML scan or import a snapshot before syncing SQL Server.")

    try:
        sql_meta = fetch_sql_server_metadata(
            server=body.sql_server,
            database=body.sql_database,
            auth_mode=body.sql_auth_mode,
            sql_user=body.sql_user,
            sql_password=body.sql_password,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    sql_summary = merge_sql_metadata_into_scan(conn, scan["id"], sql_meta)
    _save_setting(conn, "schema_sql_server", body.sql_server)
    _save_setting(conn, "schema_sql_database", body.sql_database)

    log_audit(
        conn,
        action="schema_map.sql_sync",
        entity_type="schema_scan",
        entity_id=str(scan["id"]),
        target_label=f"{body.sql_server}/{body.sql_database}",
        summary=(
            f"Synced SQL metadata ({sql_summary['sql_tables']} tables, "
            f"{sql_summary['sql_indexes']} indexes, {sql_summary['sql_foreign_keys']} FKs)"
        ),
        user=user,
        request=request,
    )
    updated_scan = _get_latest_scan(conn)
    return {"scan": updated_scan, "sql_sync": sql_summary}


@router.get("/export-json")
def export_schema_json(
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available to export")
    snapshot = export_scan_snapshot(conn, scan["id"])
    raw = json.dumps(snapshot, separators=(",", ":"))
    return Response(
        content=raw,
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="myflo-schema-map.json"'},
    )


@router.post("/import-json")
async def import_schema_json(
    request: Request,
    file: UploadFile = File(...),
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    raw = await file.read(MAX_IMPORT_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_IMPORT_SNAPSHOT_BYTES:
        raise HTTPException(status_code=413, detail="Snapshot exceeds the 120 MB limit")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON snapshot file")
    if not isinstance(payload, dict) or not isinstance(payload.get("tables"), list):
        raise HTTPException(status_code=400, detail="JSON snapshot must contain a 'tables' array")

    result = ingest_scanner_payload(conn, payload, user_id=user["id"], sql_meta=None, replace_previous=True)
    log_audit(
        conn,
        action="schema_map.import_json",
        entity_type="schema_scan",
        entity_id=str(result["scan"].get("id", "")),
        target_label=file.filename or "snapshot.json",
        summary=(
            f"Imported schema snapshot ({result['scan'].get('tables_count', 0)} tables, "
            f"{result['scan'].get('links_count', 0)} links)"
        ),
        user=user,
        request=request,
    )
    return result
