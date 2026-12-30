# Gene - Dec 19, 2026: API router for Database & Table Map (uniPaaS XML scanner, SQL Server sync, graph, links, and program usage)
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
# from fastapi.responses import Response
# Gene - Dec, 25, 2026: import JSONResponse and background job runner for async schema scans and SQL syncs
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
# Gene - Dec, 25, 2026: run large snapshot JSON parsing and SQLite ingest in threadpool
from starlette.concurrency import run_in_threadpool

from ..auth import allowed_audiences_for_user, has_menu, has_permission, require_menu, require_permission
from ..config import get_settings
from ..database import get_db, utc_now_iso
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit
from ..services.job_runner import JobConflictError, submit_background_job
# Gene - Dec 21, 2026: resolve DB-overridden schema scan paths and scanner binary at request time
from ..services.runtime_config import (
    resolve_schema_scan_allowed_root,
    resolve_schema_scan_enabled,
    resolve_schema_scan_root,
    resolve_schema_scanner_path,
    resolve_schema_source_dir,
)
from ..services.schema_scanner import export_scan_snapshot, ingest_scanner_payload, run_rust_scanner
# Gene - Dec, 25, 2026: import modular scan diff and change blast-radius services
from ..services.schema_diff import (
    build_digest_from_payload,
    build_digest_from_scan,
    compute_schema_diff,
    list_scan_digests,
    load_scan_digest,
    save_scan_digest,
)
from ..services.schema_impact import compute_column_impact, compute_table_impact
# Gene - Dec 30, 2026: Import SQL Index & Schema Health Advisor and cross-stack link resolvers
from ..services.schema_advisor import (
    compute_schema_advisor,
    resolve_program_cross_links,
    resolve_table_cross_links,
)
from ..services.schema_sql_sync import (
    fetch_sql_server_metadata,
    find_sqlcmd_executable,
    merge_sql_metadata_into_scan,
)

router = APIRouter(prefix="/api/v1/schema-map", tags=["schema-map"])

# Gene - Dec 21, 2026: raise snapshot import limit to 250 MB to accommodate full SQL conversion exports (121 MB+)
MAX_IMPORT_SNAPSHOT_BYTES = 250 * 1024 * 1024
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
    save_folder: bool = False
    folder_name: str = Field(default="", max_length=120)


# Gene - Dec 19, 2026: Saved scan folder payload and optional password trigger body
class SchemaScanFolderPayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    source_dir: str = Field(..., min_length=1, max_length=500)
    include_unused: bool = False
    include_orphans: bool = False
    sync_sql: bool = True
    sql_server: str = Field(default="localhost", max_length=200)
    sql_database: str = Field(default="myFLODemo", max_length=150)
    sql_auth_mode: str = Field(default="windows", pattern="^(windows|sql)$")
    sql_user: str = Field(default="", max_length=120)
    is_default: bool = False


class FolderScanTriggerRequest(BaseModel):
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
    # Gene - Dec 22, 2026: Handle None and TypeError consistently with the removed duplicate helper
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def _mermaid_ident(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", (name or "").strip()).strip("_")
    return cleaned or "Table"


# Gene - Dec 26, 2026: Escape Mermaid node and edge labels so quotes, pipes, and newlines never break diagrams
def _mermaid_label(text: Any) -> str:
    s = str(text or "")
    s = s.replace("\r", " ").replace("\n", " ").replace('"', "'").replace("|", "/").replace("`", "'")
    s = re.sub(r"\s+", " ", s).strip()
    return s


# Gene - Dec 19, 2026: Enforce allowed root directory in production or when MYFLO_SCHEMA_SCAN_ROOT is set
def _is_path_allowed(resolved: Path, settings, conn=None) -> bool:
    if not (settings.is_production or resolve_schema_scan_root(conn, settings)):
        return True
    root_raw = resolve_schema_scan_allowed_root(conn, settings)
    if not root_raw:
        return False
    allowed_root = Path(root_raw).expanduser().resolve()
    return resolved == allowed_root or allowed_root in resolved.parents


def _validate_schema_source_path(raw_path: str, settings, conn=None) -> Path:
    resolved = Path(raw_path).expanduser().resolve()
    if not _is_path_allowed(resolved, settings, conn):
        raise HTTPException(
            status_code=403,
            detail="Source folder path is outside the allowed schema scan directory.",
        )
    return resolved


def _serialize_folder_row(r, settings, conn=None) -> dict[str, Any]:
    path_exists = False
    has_datasources_xml = False
    allowed = False
    if resolve_schema_scan_enabled(conn, settings) and r["source_dir"]:
        try:
            resolved = Path(r["source_dir"]).expanduser().resolve()
            allowed = _is_path_allowed(resolved, settings, conn)
            if allowed and resolved.is_dir():
                path_exists = True
                has_datasources_xml = (resolved / "DataSources.xml").is_file()
        except (OSError, ValueError):
            path_exists = False
            has_datasources_xml = False
            allowed = False
    return {
        "id": r["id"],
        "name": r["name"],
        "source_dir": r["source_dir"],
        "include_unused": bool(r["include_unused"]),
        "include_orphans": bool(r["include_orphans"]),
        "sync_sql": bool(r["sync_sql"]),
        "sql_server": r["sql_server"],
        "sql_database": r["sql_database"],
        "sql_auth_mode": r["sql_auth_mode"],
        "sql_user": r["sql_user"],
        "is_default": bool(r["is_default"]),
        "last_scanned_at": r["last_scanned_at"],
        "last_tables_count": r["last_tables_count"],
        "last_programs_count": r["last_programs_count"],
        "last_links_count": r["last_links_count"],
        "created_at": r["created_at"],
        "updated_at": r["updated_at"],
        "path_exists": path_exists,
        "has_datasources_xml": has_datasources_xml,
        "allowed": allowed,
    }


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
    program_folders: list[dict[str, Any]] = []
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
        # Gene - Dec 19, 2026: Provide program folder facets for the Programs tab filter bar
        program_folders = [
            {"name": r["folder_name"] or "(Root)", "raw": r["folder_name"], "count": r["cnt"]}
            for r in conn.execute(
                """
                SELECT folder_name, COUNT(*) AS cnt
                FROM schema_programs WHERE scan_id = ?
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
            "program_folders": program_folders,
        },
        "capabilities": {
            "local_scan_enabled": resolve_schema_scan_enabled(conn, settings),
            "scan_root_restricted": bool(settings.is_production and resolve_schema_scan_allowed_root(conn, settings)),
            "rust_scanner_available": resolve_schema_scanner_path(conn, settings).is_file(),
            "sqlcmd_available": find_sqlcmd_executable() is not None,
        },
        "defaults": {
            "source_dir": resolve_schema_source_dir(conn, settings),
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
    # Gene - Dec 22, 2026: Allow Split List and Full Map to skip Card Grid preview queries
    include_previews: bool = Query(default=True),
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
    like = ""
    if term:
        like = f"%{term}%"
        # Gene - Dec 22, 2026: Pre-resolve matching column table_ids using idx_schema_cols_table instead of correlated EXISTS
        col_tids = [
            int(r[0])
            for r in conn.execute(
                "SELECT DISTINCT table_id FROM schema_columns WHERE scan_id = ? AND (name LIKE ? OR db_column_name LIKE ?)",
                (scan_id, like, like),
            ).fetchall()
        ]
        if 0 < len(col_tids) <= 400:
            cph = ",".join("?" for _ in col_tids)
            where.append(f"(t.name LIKE ? OR t.physical_name LIKE ? OR t.id IN ({cph}))")
            params.extend([like, like, *col_tids])
        elif len(col_tids) > 400:
            where.append(
                "(t.name LIKE ? OR t.physical_name LIKE ? OR t.id IN ("
                "SELECT DISTINCT c.table_id FROM schema_columns c "
                "WHERE c.scan_id = ? AND (c.name LIKE ? OR c.db_column_name LIKE ?)"
                "))"
            )
            params.extend([like, like, scan_id, like, like])
        else:
            where.append("(t.name LIKE ? OR t.physical_name LIKE ?)")
            params.extend([like, like])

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

    # order_sql = {
    #     "name": "t.name ASC",
    #     "programs": "t.program_usage_count DESC, t.name ASC",
    #     "columns": "t.column_count DESC, t.name ASC",
    #     "indexes": "t.index_count DESC, t.name ASC",
    #     "rows": "COALESCE(t.sql_row_count, -1) DESC, t.name ASC",
    # }.get(sort, "(t.outgoing_link_count + t.incoming_link_count) DESC, t.program_usage_count DESC, t.name ASC")
    # Gene - Dec, 22, 2026: add t.id tie-breaker so offset pages stay stable during scroll loads
    order_sql = {
        "name": "t.name ASC, t.id ASC",
        "programs": "t.program_usage_count DESC, t.name ASC, t.id ASC",
        "columns": "t.column_count DESC, t.name ASC, t.id ASC",
        "indexes": "t.index_count DESC, t.name ASC, t.id ASC",
        "rows": "COALESCE(t.sql_row_count, -1) DESC, t.name ASC, t.id ASC",
    }.get(
        sort,
        "(t.outgoing_link_count + t.incoming_link_count) DESC, t.program_usage_count DESC, t.name ASC, t.id ASC",
    )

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
    # Gene - Dec 19, 2026: Attach top connected peer tables and top using programs for Card Grid previews
    table_ids = [int(r["id"]) for r in rows]
    # Gene - Dec 22, 2026: Skip peer/program previews when not requested and attach matched columns when searching
    peers_map = _fetch_top_peers_for_tables(conn, scan_id, table_ids) if include_previews else {}
    top_progs_map = _fetch_top_programs_for_tables(conn, scan_id, table_ids) if include_previews else {}
    matched_cols_map, matched_cols_totals = (
        _fetch_matched_columns_for_tables(conn, scan_id, table_ids, like, limit_per_table=5)
        if term
        else ({}, {})
    )
    items = []
    for r in rows:
        tid = int(r["id"])
        item = _serialize_table_row(r)
        item["connected_tables"] = peers_map.get(tid, [])
        item["top_programs"] = top_progs_map.get(tid, [])
        item["matched_columns"] = matched_cols_map.get(tid, [])
        item["matched_columns_total"] = matched_cols_totals.get(tid, 0)
        items.append(item)
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# Gene - Dec 19, 2026: Preload top programs per table ID for clickable Table Card chips
def _fetch_top_programs_for_tables(
    conn,
    scan_id: int,
    table_ids: list[int],
    limit_per_table: int = 3,
) -> dict[int, list[dict[str, Any]]]:
    if not table_ids:
        return {}
    grouped: dict[int, dict[int, dict[str, Any]]] = {}
    for start in range(0, len(table_ids), 200):
        chunk = table_ids[start : start + 200]
        ph = ",".join("?" for _ in chunk)
        rows = conn.execute(
            f"""
            SELECT table_id, program_id, program_name, access_mode, usage_kind
            FROM schema_table_usages
            WHERE scan_id = ? AND table_id IN ({ph})
            """,
            [scan_id, *chunk],
        ).fetchall()
        for r in rows:
            tid = int(r["table_id"])
            pid = int(r["program_id"])
            by_prog = grouped.setdefault(tid, {})
            entry = by_prog.get(pid)
            is_write = r["access_mode"] == "W"
            if entry is None:
                by_prog[pid] = {
                    "program_id": pid,
                    "program_name": r["program_name"],
                    "access_mode": "W" if is_write else "R",
                    "usage_kind": r["usage_kind"],
                }
            elif is_write:
                entry["access_mode"] = "W"

    result: dict[int, list[dict[str, Any]]] = {}
    for tid, by_prog in grouped.items():
        items = sorted(
            by_prog.values(),
            key=lambda x: (0 if x["access_mode"] == "W" else 1, x["program_name"].lower()),
        )
        result[tid] = items[:limit_per_table]
    return result


def _fetch_matched_columns_for_tables(
    conn,
    scan_id: int,
    table_ids: list[int],
    like: str,
    limit_per_table: int = 5,
) -> tuple[dict[int, list[dict[str, Any]]], dict[int, int]]:
    # Gene - Dec 22, 2026: Load matching column chips for the current page of searched tables
    if not table_ids or not like:
        return {}, {}
    matched_map: dict[int, list[dict[str, Any]]] = {}
    totals_map: dict[int, int] = {}
    for start in range(0, len(table_ids), 400):
        chunk = table_ids[start : start + 400]
        ph = ",".join("?" for _ in chunk)
        rows = conn.execute(
            f"""
            SELECT *
            FROM schema_columns
            WHERE scan_id = ? AND table_id IN ({ph})
              AND (name LIKE ? OR db_column_name LIKE ?)
            ORDER BY table_id ASC, ordinal ASC, id ASC
            """,
            [scan_id, *chunk, like, like],
        ).fetchall()
        for r in rows:
            tid = int(r["table_id"])
            totals_map[tid] = totals_map.get(tid, 0) + 1
            lst = matched_map.setdefault(tid, [])
            if len(lst) < limit_per_table:
                # Gene - Dec 22, 2026: Tolerate pre-migration snapshots lacking cached column counters
                rkeys = r.keys() if hasattr(r, "keys") else ()
                lst.append(
                    {
                        "id": int(r["id"]),
                        "name": r["name"],
                        "db_column_name": r["db_column_name"] or "",
                        "ordinal": int(r["ordinal"] or 0),
                        "outgoing_link_count": int(r["outgoing_link_count"] or 0) if "outgoing_link_count" in rkeys else 0,
                        "incoming_link_count": int(r["incoming_link_count"] or 0) if "incoming_link_count" in rkeys else 0,
                        "program_usage_count": int(r["program_usage_count"] or 0) if "program_usage_count" in rkeys else 0,
                        "write_program_count": int(r["write_program_count"] or 0) if "write_program_count" in rkeys else 0,
                    }
                )
    return matched_map, totals_map


def _fetch_top_programs_for_links(
    conn,
    link_ids: list[int],
    limit_per_link: int = 4,
    scan_id: int | None = None,
) -> dict[int, list[str]]:
    if not link_ids:
        return {}
    out: dict[int, list[str]] = {}
    # Chunk to stay well under SQLite parameter limit
    for start in range(0, len(link_ids), 400):
        chunk = link_ids[start : start + 400]
        ph = ",".join("?" for _ in chunk)
        # Gene - Dec 22, 2026: Include scan_id predicate when provided to hit idx_schema_link_usages_link
        if scan_id is not None:
            rows = conn.execute(
                f"""
                SELECT DISTINCT link_id, program_name
                FROM schema_link_usages
                WHERE scan_id = ? AND link_id IN ({ph})
                ORDER BY link_id ASC, program_name ASC
                """,
                [scan_id, *chunk],
            ).fetchall()
        else:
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


def _column_match_names(col_row) -> list[str]:
    """Return unique lowercased logical and physical column names for matching links/usages."""
    # Gene - Dec 22, 2026: Match both logical and db_column_name without double-counting
    out: list[str] = []
    for raw in (col_row["name"], col_row["db_column_name"]):
        val = str(raw or "").strip().lower()
        if val and val not in out:
            out.append(val)
    return out


def _resolve_column_ids_for_links(
    conn,
    scan_id: int,
    links: list[dict[str, Any]],
) -> dict[tuple[int, str], int]:
    """Build a (table_id, lower_col_name) -> schema_columns.id lookup for all tables in links."""
    # Gene - Dec 22, 2026: Resolve target/source column IDs so link pills jump straight to Column Focus
    tids = sorted(
        {
            int(tid)
            for l in links
            for tid in (l.get("from_table_id"), l.get("to_table_id"))
            if tid is not None
        }
    )
    if not tids:
        return {}
    lookup: dict[tuple[int, str], int] = {}
    for start in range(0, len(tids), 200):
        chunk = tids[start : start + 200]
        ph = ",".join("?" for _ in chunk)
        rows = conn.execute(
            f"SELECT id, table_id, name, db_column_name FROM schema_columns WHERE scan_id = ? AND table_id IN ({ph})",
            [scan_id, *chunk],
        ).fetchall()
        for r in rows:
            cid = int(r["id"])
            tid = int(r["table_id"])
            if r["name"]:
                lookup[(tid, str(r["name"]).strip().lower())] = cid
            if r["db_column_name"]:
                lookup.setdefault((tid, str(r["db_column_name"]).strip().lower()), cid)
    return lookup


def _serialize_column_row(c) -> dict[str, Any]:
    # Gene - Dec 22, 2026: Include cached link/program counts for TableColumnTree and Columns tab
    keys = c.keys() if hasattr(c, "keys") else ()
    return {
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
        "outgoing_link_count": int(c["outgoing_link_count"] or 0) if "outgoing_link_count" in keys else 0,
        "incoming_link_count": int(c["incoming_link_count"] or 0) if "incoming_link_count" in keys else 0,
        "program_usage_count": int(c["program_usage_count"] or 0) if "program_usage_count" in keys else 0,
        "write_program_count": int(c["write_program_count"] or 0) if "write_program_count" in keys else 0,
    }


# Gene - Dec 22, 2026: SQL literal stripper and write-column matchers for pre-rescan fallback matching
_SQL_SET_CLAUSE_RE = re.compile(r"(?is)\bUPDATE\b.*?\bSET\b(.*?)(?:\bWHERE\b|\bFROM\b|;|$)")
_SQL_SET_ASSIGN_RE = re.compile(r"(?i)(?:\[?[a-zA-Z_][a-zA-Z0-9_]*\]?\.)?\[?([a-zA-Z_][a-zA-Z0-9_]*)\]?\s*=")
_SQL_INSERT_COLS_RE = re.compile(
    r"(?is)\bINSERT\s+(?:INTO\s+)?(?:\[?[a-zA-Z_][a-zA-Z0-9_]*\]?\.)?\[?[a-zA-Z_][a-zA-Z0-9_]*\]?\s*\(([^)]*)\)\s*(?:VALUES|SELECT)\b"
)
_SQL_IDENT_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]*")


def _strip_sql_literals(text: str) -> str:
    """Replace single-quoted SQL string literals with spaces to avoid false column name matches."""
    if not text or "'" not in text:
        return text or ""
    out: list[str] = []
    in_quote = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "'":
            if in_quote and i + 1 < n and text[i + 1] == "'":
                out.append("  ")
                i += 2
                continue
            in_quote = not in_quote
            out.append(" ")
        elif in_quote:
            out.append(" ")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _extract_sql_write_cols(cleaned: str) -> set[str]:
    cols: set[str] = set()
    for m in _SQL_SET_CLAUSE_RE.finditer(cleaned):
        for assign in _SQL_SET_ASSIGN_RE.finditer(m.group(1)):
            cols.add(assign.group(1).lower())
    for m in _SQL_INSERT_COLS_RE.finditer(cleaned):
        for ident in _SQL_IDENT_RE.finditer(m.group(1)):
            cols.add(ident.group(0).lower())
    return cols


def _fetch_callers_for_programs(
    conn,
    scan_id: int,
    direct_programs: list[dict[str, Any]],
) -> tuple[dict[int, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Return per-target callers and deduplicated calling programs for direct column users."""
    if not direct_programs:
        return {}, []
    direct_map = {int(p["program_id"]): p for p in direct_programs}
    direct_ids = sorted(direct_map.keys())

    per_target: dict[int, dict[int, dict[str, Any]]] = {}
    caller_agg: dict[int, dict[str, Any]] = {}

    for start in range(0, len(direct_ids), 300):
        chunk = direct_ids[start : start + 300]
        ph = ",".join("?" for _ in chunk)
        rows = conn.execute(
            f"""
            SELECT c.from_program_id, c.from_program_name, c.from_program_file,
                   c.from_program_folder, c.to_program_id, c.call_kind,
                   p.task_type, p.sql_task_count
            FROM schema_program_calls c
            LEFT JOIN schema_programs p
                ON p.scan_id = c.scan_id AND p.program_id = c.from_program_id
            WHERE c.scan_id = ? AND c.to_program_id IN ({ph})
            """,
            [scan_id, *chunk],
        ).fetchall()
        for r in rows:
            from_pid = int(r["from_program_id"])
            to_pid = int(r["to_program_id"])
            if from_pid == to_pid:
                continue
            call_kind = str(r["call_kind"] or "call_prog")
            from_name = str(r["from_program_name"] or f"Program {from_pid}")
            from_file = str(r["from_program_file"] or f"Prg_{from_pid}.xml")
            from_folder = str(r["from_program_folder"] or "")

            tgt_map = per_target.setdefault(to_pid, {})
            t_entry = tgt_map.get(from_pid)
            if t_entry is None:
                tgt_map[from_pid] = {
                    "program_id": from_pid,
                    "program_name": from_name,
                    "program_file": from_file,
                    "program_folder": from_folder,
                    "call_kinds": {call_kind},
                }
            else:
                t_entry["call_kinds"].add(call_kind)

            c_entry = caller_agg.get(from_pid)
            target_info = direct_map.get(to_pid)
            target_access = str(target_info["access_mode"]) if target_info else "R"
            target_name = str(target_info["program_name"]) if target_info else f"Program {to_pid}"
            if c_entry is None:
                caller_agg[from_pid] = {
                    "program_id": from_pid,
                    "program_name": from_name,
                    "program_file": from_file,
                    "program_folder": from_folder,
                    "task_type": str(r["task_type"] or ""),
                    "sql_task_count": int(r["sql_task_count"] or 0),
                    "is_also_direct": from_pid in direct_map,
                    "called_targets": {
                        to_pid: {
                            "program_id": to_pid,
                            "program_name": target_name,
                            "access_mode": target_access,
                        }
                    },
                }
            else:
                c_entry["called_targets"].setdefault(
                    to_pid,
                    {
                        "program_id": to_pid,
                        "program_name": target_name,
                        "access_mode": target_access,
                    },
                )

    callers_by_prog: dict[int, list[dict[str, Any]]] = {}
    for to_pid, cmap in per_target.items():
        items = [
            {
                "program_id": e["program_id"],
                "program_name": e["program_name"],
                "program_file": e["program_file"],
                "program_folder": e["program_folder"],
                "call_kinds": sorted(e["call_kinds"]),
            }
            for e in cmap.values()
        ]
        items.sort(key=lambda x: x["program_name"].lower())
        callers_by_prog[to_pid] = items

    caller_programs: list[dict[str, Any]] = []
    for c in caller_agg.values():
        targets = sorted(
            c["called_targets"].values(),
            key=lambda x: (-int(x["access_mode"] == "W"), x["program_name"].lower()),
        )
        write_cnt = sum(1 for t in targets if t["access_mode"] == "W")
        caller_programs.append(
            {
                "program_id": c["program_id"],
                "program_name": c["program_name"],
                "program_file": c["program_file"],
                "program_folder": c["program_folder"],
                "task_type": c["task_type"],
                "sql_task_count": c["sql_task_count"],
                "called_count": len(targets),
                "called_write_count": write_cnt,
                "is_also_direct": c["is_also_direct"],
                "called_programs": targets,
            }
        )
    caller_programs.sort(
        key=lambda x: (-x["called_write_count"], -x["called_count"], x["program_name"].lower())
    )
    return callers_by_prog, caller_programs


def _fetch_column_program_usages(
    conn,
    scan_id: int,
    table_id: int,
    col_row,
    has_full_scan: bool,
) -> list[dict[str, Any]]:
    """Return deduplicated per-program usages for a column (full scan or legacy link-usage fallback)."""
    # Gene - Dec 22, 2026: Share full/fallback column program lookup between detail and graph endpoints
    match_names = _column_match_names(col_row)
    col_id = int(col_row["id"])
    by_prog: dict[int, dict[str, Any]] = {}

    if has_full_scan:
        if match_names:
            ph = ",".join("?" for _ in match_names)
            rows = conn.execute(
                f"""
                SELECT u.program_id, u.usage_kinds, u.access_mode, u.task_count,
                       u.sample_tasks_json, u.is_unused,
                       p.name AS program_name, p.filename AS program_file,
                       p.folder_name AS program_folder, p.task_type, p.sql_task_count
                FROM schema_column_usages u
                LEFT JOIN schema_programs p
                    ON p.scan_id = u.scan_id AND p.program_id = u.program_id
                WHERE u.scan_id = ? AND u.table_id = ?
                  AND (u.column_id = ? OR (u.column_id IS NULL AND LOWER(u.col_name) IN ({ph})))
                """,
                [scan_id, table_id, col_id, *match_names],
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT u.program_id, u.usage_kinds, u.access_mode, u.task_count,
                       u.sample_tasks_json, u.is_unused,
                       p.name AS program_name, p.filename AS program_file,
                       p.folder_name AS program_folder, p.task_type, p.sql_task_count
                FROM schema_column_usages u
                LEFT JOIN schema_programs p
                    ON p.scan_id = u.scan_id AND p.program_id = u.program_id
                WHERE u.scan_id = ? AND u.table_id = ? AND u.column_id = ?
                """,
                (scan_id, table_id, col_id),
            ).fetchall()

        for r in rows:
            pid = int(r["program_id"])
            kinds = [k for k in str(r["usage_kinds"] or "").split(",") if k]
            sample_tasks = _safe_json_list(r["sample_tasks_json"])
            is_write = r["access_mode"] == "W"
            entry = by_prog.get(pid)
            if entry is None:
                by_prog[pid] = {
                    "program_id": pid,
                    "program_name": r["program_name"] or f"Program {pid}",
                    "program_file": r["program_file"] or f"Prg_{pid}.xml",
                    "program_folder": r["program_folder"] or "",
                    "task_type": r["task_type"] or "",
                    "sql_task_count": int(r["sql_task_count"] or 0),
                    "usage_kinds": set(kinds),
                    "has_write": is_write,
                    "task_count": max(1, int(r["task_count"] or 1)),
                    "sample_tasks": set(sample_tasks),
                    "is_unused": bool(r["is_unused"]),
                }
            else:
                entry["usage_kinds"].update(kinds)
                if is_write:
                    entry["has_write"] = True
                entry["task_count"] = max(entry["task_count"], int(r["task_count"] or 1))
                entry["sample_tasks"].update(sample_tasks)
                if not r["is_unused"]:
                    entry["is_unused"] = False
    elif match_names:
        ph = ",".join("?" for _ in match_names)
        rows = conn.execute(
            f"""
            SELECT lu.program_id, lu.program_name, lu.program_file, lu.program_folder,
                   lu.task_path, lu.via, lu.is_unused,
                   p.task_type, p.sql_task_count
            FROM schema_link_usages lu
            JOIN schema_links l ON l.id = lu.link_id
            LEFT JOIN schema_programs p
                ON p.scan_id = lu.scan_id AND p.program_id = lu.program_id
            WHERE l.scan_id = ?
              AND ((l.from_table_id = ? AND LOWER(l.from_col_name) IN ({ph}))
                   OR (l.to_table_id = ? AND LOWER(l.to_col_name) IN ({ph})))
            """,
            [scan_id, table_id, *match_names, table_id, *match_names],
        ).fetchall()
        for r in rows:
            pid = int(r["program_id"])
            via = str(r["via"] or "").strip().lower()
            kinds = {"link"}
            if via == "link_write_init":
                kinds.add("init")
            elif via in ("range", "locate"):
                kinds.add(via)
            is_write = via == "link_write_init"
            task_path = str(r["task_path"] or "").strip()
            entry = by_prog.get(pid)
            if entry is None:
                by_prog[pid] = {
                    "program_id": pid,
                    "program_name": r["program_name"] or f"Program {pid}",
                    "program_file": r["program_file"] or f"Prg_{pid}.xml",
                    "program_folder": r["program_folder"] or "",
                    "task_type": r["task_type"] or "",
                    "sql_task_count": int(r["sql_task_count"] or 0),
                    "usage_kinds": kinds,
                    "has_write": is_write,
                    "task_count": 0,
                    "sample_tasks": {task_path} if task_path else set(),
                    "is_unused": bool(r["is_unused"]),
                }
            else:
                entry["usage_kinds"].update(kinds)
                if is_write:
                    entry["has_write"] = True
                if task_path:
                    entry["sample_tasks"].add(task_path)
                if not r["is_unused"]:
                    entry["is_unused"] = False

        # Gene - Dec 22, 2026: Pre-rescan fallback via schema_program_tasks.sql_text for non-linked columns
        tu_pids = [
            int(r["program_id"])
            for r in conn.execute(
                "SELECT DISTINCT program_id FROM schema_table_usages WHERE scan_id = ? AND table_id = ?",
                (scan_id, table_id),
            ).fetchall()
        ]
        if tu_pids:
            col_re = re.compile(
                r"(?i)(?:^|[^A-Za-z0-9_])(?:" + "|".join(re.escape(n) for n in match_names) + r")(?=$|[^A-Za-z0-9_])"
            )
            # Gene - Dec 22, 2026: SQLite LIKE is ASCII case-insensitive; avoid LOWER(sql_text) allocation
            like_clause = " OR ".join("pt.sql_text LIKE ?" for _ in match_names)
            like_params = [f"%{n}%" for n in match_names]
            match_set = set(match_names)
            for start in range(0, len(tu_pids), 300):
                chunk = tu_pids[start : start + 300]
                pid_ph = ",".join("?" for _ in chunk)
                sql_rows = conn.execute(
                    f"""
                    SELECT pt.program_id, pt.task_path, pt.description, pt.task_kind,
                           pt.is_direct_sql, pt.is_unused, pt.sql_text,
                           p.name AS program_name, p.filename AS program_file,
                           p.folder_name AS program_folder, p.task_type, p.sql_task_count
                    FROM schema_program_tasks pt
                    LEFT JOIN schema_programs p
                        ON p.scan_id = pt.scan_id AND p.program_id = pt.program_id
                    WHERE pt.scan_id = ? AND pt.has_data_source = 1
                      AND pt.program_id IN ({pid_ph})
                      AND ({like_clause})
                    """,
                    [scan_id, *chunk, *like_params],
                ).fetchall()
                for r in sql_rows:
                    # Gene - Dec 22, 2026: Reject substring false positives before stripping SQL literals
                    raw_sql = str(r["sql_text"] or "")
                    if not col_re.search(raw_sql):
                        continue
                    cleaned = _strip_sql_literals(raw_sql)
                    if not col_re.search(cleaned):
                        continue
                    pid = int(r["program_id"])
                    kind = "direct_sql" if r["is_direct_sql"] else "select"
                    is_write = False
                    if str(r["task_kind"] or "").lower() in ("update", "insert", "upsert"):
                        if _extract_sql_write_cols(cleaned) & match_set:
                            is_write = True
                    task_path = str(r["task_path"] or r["description"] or "").strip()
                    entry = by_prog.get(pid)
                    if entry is None:
                        by_prog[pid] = {
                            "program_id": pid,
                            "program_name": r["program_name"] or f"Program {pid}",
                            "program_file": r["program_file"] or f"Prg_{pid}.xml",
                            "program_folder": r["program_folder"] or "",
                            "task_type": r["task_type"] or "",
                            "sql_task_count": int(r["sql_task_count"] or 0),
                            "usage_kinds": {kind},
                            "has_write": is_write,
                            "task_count": 0,
                            "sample_tasks": {task_path} if task_path else set(),
                            "is_unused": bool(r["is_unused"]),
                        }
                    else:
                        entry["usage_kinds"].add(kind)
                        if is_write:
                            entry["has_write"] = True
                        if task_path:
                            entry["sample_tasks"].add(task_path)
                        if not r["is_unused"]:
                            entry["is_unused"] = False

    items = []
    for e in by_prog.values():
        sorted_tasks = sorted(t for t in e["sample_tasks"] if t)
        t_cnt = e["task_count"] if has_full_scan else max(1, len(sorted_tasks))
        items.append(
            {
                "program_id": e["program_id"],
                "program_name": e["program_name"],
                "program_file": e["program_file"],
                "program_folder": e["program_folder"],
                "task_type": e["task_type"],
                "sql_task_count": e["sql_task_count"],
                "usage_kinds": sorted(e["usage_kinds"]),
                "access_mode": "W" if e["has_write"] else "R",
                "task_count": t_cnt,
                "sample_tasks": sorted_tasks[:8],
                "is_unused": e["is_unused"],
            }
        )
    items.sort(key=lambda x: (-int(x["access_mode"] == "W"), -x["task_count"], x["program_name"].lower()))
    return items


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
    # Gene - Dec 22, 2026: Pass scan_id to use idx_schema_link_usages_link
    top_progs = _fetch_top_programs_for_links(conn, all_link_ids, scan_id=scan_id)

    outgoing = [_serialize_link_row(r, table_info["name"], r["peer_name"], top_progs.get(r["id"], [])) for r in out_rows]
    incoming = [_serialize_link_row(r, r["peer_name"], table_info["name"], top_progs.get(r["id"], [])) for r in in_rows]

    # Gene - Dec 22, 2026: Resolve source/target column IDs and match both logical and DB column names
    col_id_lookup = _resolve_column_ids_for_links(conn, scan_id, outgoing + incoming)
    for l in outgoing:
        l["from_column_id"] = col_id_lookup.get((int(l["from_table_id"]), l["from_column"].lower()))
        l["to_column_id"] = col_id_lookup.get((int(l["to_table_id"]), l["to_column"].lower()))
    for l in incoming:
        l["from_column_id"] = col_id_lookup.get((int(l["from_table_id"]), l["from_column"].lower()))
        l["to_column_id"] = col_id_lookup.get((int(l["to_table_id"]), l["to_column"].lower()))

    out_by_col: dict[str, list[dict[str, Any]]] = {}
    for l in outgoing:
        out_by_col.setdefault(l["from_column"].lower(), []).append(
            {
                "link_id": l["id"],
                "table_id": l["to_table_id"],
                "table": l["to_table"],
                "column": l["to_column"],
                "column_id": l["to_column_id"],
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
                "column_id": l["from_column_id"],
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
        match_names = _column_match_names(c)
        col_out: list[dict[str, Any]] = []
        seen_out: set[int] = set()
        col_in: list[dict[str, Any]] = []
        seen_in: set[int] = set()
        for nm in match_names:
            for item in out_by_col.get(nm, []):
                if item["link_id"] not in seen_out:
                    seen_out.add(item["link_id"])
                    col_out.append(item)
            for item in in_by_col.get(nm, []):
                if item["link_id"] not in seen_in:
                    seen_in.add(item["link_id"])
                    col_in.append(item)
        col_obj = _serialize_column_row(c)
        col_obj["outgoing_links"] = col_out
        col_obj["incoming_links"] = col_in
        columns.append(col_obj)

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
        "has_full_column_scan": bool(scan.get("column_usages_count") or 0),
    }


# Gene - Dec 22, 2026: Lightweight table columns endpoint for expanding child columns in the Split List
@router.get("/tables/{table_id}/columns")
def list_table_columns(
    table_id: int,
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available yet")
    scan_id = scan["id"]

    trow = conn.execute(
        "SELECT id, name FROM schema_tables WHERE id = ? AND scan_id = ?",
        (table_id, scan_id),
    ).fetchone()
    if not trow:
        raise HTTPException(status_code=404, detail="Table not found")

    col_rows = conn.execute(
        "SELECT * FROM schema_columns WHERE scan_id = ? AND table_id = ? ORDER BY ordinal ASC, id ASC",
        (scan_id, table_id),
    ).fetchall()
    return {
        "table_id": int(trow["id"]),
        "table_name": trow["name"],
        "has_full_column_scan": bool(scan.get("column_usages_count") or 0),
        "items": [_serialize_column_row(c) for c in col_rows],
    }


# Gene - Dec 22, 2026: Column focus detail showing connected table columns, indexes, and all programs using the column
@router.get("/tables/{table_id}/columns/{column_id}")
def get_column_detail(
    table_id: int,
    column_id: int,
    usage_q: str = Query(default="", max_length=120),
    usage_role: str = Query(default="all"),
    access: str = Query(default="all"),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available yet")
    scan_id = scan["id"]
    has_full_scan = bool(scan.get("column_usages_count") or 0)

    trow = conn.execute(
        "SELECT * FROM schema_tables WHERE id = ? AND scan_id = ?",
        (table_id, scan_id),
    ).fetchone()
    if not trow:
        raise HTTPException(status_code=404, detail="Table not found")

    crow = conn.execute(
        "SELECT * FROM schema_columns WHERE id = ? AND table_id = ? AND scan_id = ?",
        (column_id, table_id, scan_id),
    ).fetchone()
    if not crow:
        raise HTTPException(status_code=404, detail="Column not found")

    table_info = _serialize_table_row(trow)
    col_info = _serialize_column_row(crow)
    match_names = _column_match_names(crow)
    match_set = set(match_names)

    out_rows = []
    in_rows = []
    if match_names:
        ph = ",".join("?" for _ in match_names)
        out_rows = conn.execute(
            f"""
            SELECT l.*, tt.name AS peer_name
            FROM schema_links l
            JOIN schema_tables tt ON tt.id = l.to_table_id
            WHERE l.scan_id = ? AND l.from_table_id = ? AND LOWER(l.from_col_name) IN ({ph})
            ORDER BY CASE l.confidence WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                     l.program_count DESC, tt.name ASC, l.to_col_name ASC
            """,
            [scan_id, table_id, *match_names],
        ).fetchall()
        in_rows = conn.execute(
            f"""
            SELECT l.*, ft.name AS peer_name
            FROM schema_links l
            JOIN schema_tables ft ON ft.id = l.from_table_id
            WHERE l.scan_id = ? AND l.to_table_id = ? AND LOWER(l.to_col_name) IN ({ph})
            ORDER BY CASE l.confidence WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                     l.program_count DESC, ft.name ASC, l.from_col_name ASC
            """,
            [scan_id, table_id, *match_names],
        ).fetchall()

    all_link_ids = [r["id"] for r in out_rows] + [r["id"] for r in in_rows]
    # Gene - Dec 22, 2026: Pass scan_id to use idx_schema_link_usages_link
    top_progs = _fetch_top_programs_for_links(conn, all_link_ids, scan_id=scan_id)
    outgoing = [_serialize_link_row(r, table_info["name"], r["peer_name"], top_progs.get(r["id"], [])) for r in out_rows]
    incoming = [_serialize_link_row(r, r["peer_name"], table_info["name"], top_progs.get(r["id"], [])) for r in in_rows]

    col_id_lookup = _resolve_column_ids_for_links(conn, scan_id, outgoing + incoming)
    for l in outgoing + incoming:
        l["from_column_id"] = col_id_lookup.get((int(l["from_table_id"]), l["from_column"].lower()))
        l["to_column_id"] = col_id_lookup.get((int(l["to_table_id"]), l["to_column"].lower()))

    # Indexes referencing this column as a key or included column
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
    indexes = []
    for idx in idx_rows:
        key_cols = _safe_json_list(idx["columns_json"])
        inc_cols = _safe_json_list(idx["included_columns_json"])
        matched_role = None
        key_ordinal = None
        key_order = ""
        for pos, kc in enumerate(key_cols, start=1):
            k_name = str(kc.get("name") or "").strip().lower()
            k_db = str(kc.get("db_column_name") or "").strip().lower()
            if (k_name and k_name in match_set) or (k_db and k_db in match_set):
                matched_role = "key"
                key_ordinal = int(kc.get("ordinal") or pos)
                key_order = str(kc.get("order") or "ASC")
                break
        if matched_role is None:
            for ic in inc_cols:
                if str(ic or "").strip().lower() in match_set:
                    matched_role = "included"
                    break
        if matched_role is not None:
            indexes.append(
                {
                    "id": idx["id"],
                    "xml_index_id": idx["xml_index_id"],
                    "name": idx["name"],
                    "physical_name": idx["physical_name"],
                    "source": idx["source"],
                    "index_type": idx["index_type"],
                    "is_primary": bool(idx["is_primary"]),
                    "is_position_index": bool(idx["is_position_index"]),
                    "is_unique": bool(idx["is_unique"]),
                    "is_unique_constraint": bool(idx["is_unique_constraint"]),
                    "is_clustered": bool(idx["is_clustered"]),
                    "columns": key_cols,
                    "included_columns": inc_cols,
                    "filter_definition": idx["filter_definition"],
                    "column_role": matched_role,
                    "key_ordinal": key_ordinal,
                    "key_order": key_order,
                }
            )

    all_programs = _fetch_column_program_usages(conn, scan_id, table_id, crow, has_full_scan)
    # Gene - Dec 22, 2026: Attach calling programs (Called By) for every program using this column
    callers_by_prog, caller_programs = _fetch_callers_for_programs(conn, scan_id, all_programs)
    for p in all_programs:
        p_callers = callers_by_prog.get(int(p["program_id"]), [])
        p["called_by"] = p_callers[:6]
        p["called_by_count"] = len(p_callers)

    role_counts = {
        "all": len(all_programs),
        "write": 0,
        "update": 0,
        "filter": 0,
        "link": 0,
        "init": 0,
        "form": 0,
        "call_arg": 0,
        "sql_where": 0,
        "expr_ref": 0,
        "direct_sql": 0,
        "select_only": 0,
        "called": 0,
    }
    for p in all_programs:
        kinds = set(p["usage_kinds"])
        if p["access_mode"] == "W":
            role_counts["write"] += 1
        if "update" in kinds:
            role_counts["update"] += 1
        if "range" in kinds or "locate" in kinds:
            role_counts["filter"] += 1
        if "link" in kinds:
            role_counts["link"] += 1
        if "init" in kinds:
            role_counts["init"] += 1
        if "form" in kinds:
            role_counts["form"] += 1
        if "call_arg" in kinds:
            role_counts["call_arg"] += 1
        if "sql_where" in kinds:
            role_counts["sql_where"] += 1
        if "expr_ref" in kinds:
            role_counts["expr_ref"] += 1
        if "direct_sql" in kinds:
            role_counts["direct_sql"] += 1
        if kinds == {"select"}:
            role_counts["select_only"] += 1
        if p["called_by_count"] > 0:
            role_counts["called"] += 1

    term = usage_q.strip().lower()
    id_term = term[1:].strip() if term.startswith("#") else term
    filtered_programs = []
    for p in all_programs:
        if access in ("W", "R") and p["access_mode"] != access:
            continue
        kinds = set(p["usage_kinds"])
        if usage_role == "write" and p["access_mode"] != "W":
            continue
        elif usage_role == "update" and "update" not in kinds:
            continue
        elif usage_role == "filter" and not ("range" in kinds or "locate" in kinds):
            continue
        elif usage_role == "link" and "link" not in kinds:
            continue
        elif usage_role == "init" and "init" not in kinds:
            continue
        elif usage_role == "form" and "form" not in kinds:
            continue
        elif usage_role == "call_arg" and "call_arg" not in kinds:
            continue
        elif usage_role == "sql_where" and "sql_where" not in kinds:
            continue
        elif usage_role == "expr_ref" and "expr_ref" not in kinds:
            continue
        elif usage_role == "direct_sql" and "direct_sql" not in kinds:
            continue
        elif usage_role == "select_only" and kinds != {"select"}:
            continue
        elif usage_role == "called" and p["called_by_count"] == 0:
            continue
        if term:
            callers_hay = " ".join(
                f"{c['program_name']} {c['program_id']}" for c in p["called_by"]
            )
            hay = f"{p['program_name']} {p['program_file']} {p['program_folder']} {' '.join(p['sample_tasks'])} {callers_hay}".lower()
            caller_id_match = any(str(c["program_id"]) == id_term for c in p["called_by"])
            if term not in hay and str(p["program_id"]) != id_term and not caller_id_match:
                continue
        filtered_programs.append(p)

    return {
        "table": table_info,
        "column": col_info,
        "has_full_column_scan": has_full_scan,
        "outgoing_links": outgoing,
        "incoming_links": incoming,
        "indexes": indexes,
        "programs": filtered_programs[:500],
        "programs_total": len(filtered_programs),
        "caller_programs": caller_programs[:200],
        "caller_programs_total": len(caller_programs),
        "role_counts": role_counts,
    }


# Gene - Dec 22, 2026: Interactive column ego-network showing incoming/outgoing table columns and programs using the column
@router.get("/tables/{table_id}/columns/{column_id}/graph")
def get_column_graph(
    table_id: int,
    column_id: int,
    scope: str = Query(default="all", pattern="^(all|tables|programs)$"),
    min_confidence: str = Query(default="low", pattern="^(high|medium|low)$"),
    program_filter: str = Query(default="all", pattern="^(all|write|active)$"),
    include_callers: bool = Query(default=True),
    max_tables: int = Query(default=16, ge=4, le=40),
    max_programs: int = Query(default=14, ge=4, le=30),
    max_callers: int = Query(default=10, ge=2, le=20),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available yet")
    scan_id = scan["id"]
    has_full_scan = bool(scan.get("column_usages_count") or 0)

    trow = conn.execute(
        "SELECT id, name FROM schema_tables WHERE id = ? AND scan_id = ?",
        (table_id, scan_id),
    ).fetchone()
    if not trow:
        raise HTTPException(status_code=404, detail="Table not found")

    crow = conn.execute(
        "SELECT * FROM schema_columns WHERE id = ? AND table_id = ? AND scan_id = ?",
        (column_id, table_id, scan_id),
    ).fetchone()
    if not crow:
        raise HTTPException(status_code=404, detail="Column not found")

    center_key = f"col:{table_id}:{column_id}"
    col_type = str(crow["sql_data_type"] or crow["data_type"] or "").strip()
    nodes: list[dict[str, Any]] = [
        {
            "key": center_key,
            "kind": "column",
            "table_id": int(trow["id"]),
            "column_id": int(crow["id"]),
            "table_name": trow["name"],
            "column_name": crow["name"],
            "name": f"{trow['name']}.{crow['name']}",
            "meta": f"{trow['name']} · {col_type}" if col_type else trow["name"],
            "role": "center",
            "has_write": False,
        }
    ]
    edges: list[dict[str, Any]] = []
    match_names = _column_match_names(crow)
    allowed = [k for k, v in _CONF_RANK.items() if v >= _CONF_RANK[min_confidence]]

    incoming_links_total = 0
    outgoing_links_total = 0
    node_by_key: dict[str, dict[str, Any]] = {center_key: nodes[0]}

    if match_names:
        m_ph = ",".join("?" for _ in match_names)
        c_ph = ",".join("?" for _ in allowed)
        raw_links = conn.execute(
            f"""
            SELECT l.*, ft.name AS from_name, tt.name AS to_name
            FROM schema_links l
            JOIN schema_tables ft ON ft.id = l.from_table_id
            JOIN schema_tables tt ON tt.id = l.to_table_id
            WHERE l.scan_id = ?
              AND ((l.from_table_id = ? AND LOWER(l.from_col_name) IN ({m_ph}))
                   OR (l.to_table_id = ? AND LOWER(l.to_col_name) IN ({m_ph})))
              AND (l.confidence IN ({c_ph}) OR l.link_origin IN ('sql_fk','both'))
            ORDER BY CASE l.link_origin WHEN 'both' THEN 0 WHEN 'sql_fk' THEN 1 ELSE 2 END,
                     CASE l.confidence WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                     l.program_count DESC
            """,
            [scan_id, table_id, *match_names, table_id, *match_names, *allowed],
        ).fetchall()
        out_raw = [r for r in raw_links if int(r["from_table_id"]) == table_id and str(r["from_col_name"]).lower() in match_names]
        in_raw = [r for r in raw_links if int(r["to_table_id"]) == table_id and str(r["to_col_name"]).lower() in match_names]
        outgoing_links_total = len(out_raw)
        incoming_links_total = len(in_raw)

        if scope in ("all", "tables"):
            col_id_lookup = _resolve_column_ids_for_links(conn, scan_id, [dict(r) for r in raw_links])
            half = max(2, max_tables // 2)
            selected_out = out_raw[:half]
            selected_in = in_raw[: max(2, max_tables - len(selected_out))]

            for r in selected_in:
                ftid = int(r["from_table_id"])
                fcname = str(r["from_col_name"])
                fcid = col_id_lookup.get((ftid, fcname.lower()))
                nkey = f"col:{ftid}:{fcid if fcid is not None else fcname.lower()}"
                if nkey != center_key and nkey not in node_by_key:
                    n_obj = {
                        "key": nkey,
                        "kind": "column",
                        "table_id": ftid,
                        "column_id": fcid,
                        "table_name": r["from_name"],
                        "column_name": fcname,
                        "name": f"{r['from_name']}.{fcname}",
                        "meta": r["from_name"],
                        "role": "incoming",
                        "has_write": False,
                    }
                    node_by_key[nkey] = n_obj
                    nodes.append(n_obj)
                edges.append(
                    {
                        "id": f"cl-in-{r['id']}",
                        "kind": "table_link",
                        "direction": "in",
                        "link_id": int(r["id"]),
                        "from_key": nkey,
                        "to_key": center_key,
                        "from_table_id": ftid,
                        "from_table": r["from_name"],
                        "from_column": fcname,
                        "from_column_id": fcid,
                        "to_table_id": table_id,
                        "to_table": trow["name"],
                        "to_column": r["to_col_name"],
                        "to_column_id": column_id,
                        "confidence": r["confidence"],
                        "link_origin": r["link_origin"],
                        "via_kinds": _safe_json_list(r["via_kinds_json"]),
                        "program_count": int(r["program_count"] or 0),
                        "fk_name": r["fk_name"],
                        "label": f"{r['program_count']}p" if int(r["program_count"] or 0) > 0 else "FK",
                    }
                )

            for r in selected_out:
                ttid = int(r["to_table_id"])
                tcname = str(r["to_col_name"])
                tcid = col_id_lookup.get((ttid, tcname.lower()))
                nkey = f"col:{ttid}:{tcid if tcid is not None else tcname.lower()}"
                if nkey != center_key:
                    if nkey in node_by_key:
                        node_by_key[nkey]["role"] = "both"
                    else:
                        n_obj = {
                            "key": nkey,
                            "kind": "column",
                            "table_id": ttid,
                            "column_id": tcid,
                            "table_name": r["to_name"],
                            "column_name": tcname,
                            "name": f"{r['to_name']}.{tcname}",
                            "meta": r["to_name"],
                            "role": "outgoing",
                            "has_write": False,
                        }
                        node_by_key[nkey] = n_obj
                        nodes.append(n_obj)
                edges.append(
                    {
                        "id": f"cl-out-{r['id']}",
                        "kind": "table_link",
                        "direction": "out",
                        "link_id": int(r["id"]),
                        "from_key": center_key,
                        "to_key": nkey,
                        "from_table_id": table_id,
                        "from_table": trow["name"],
                        "from_column": r["from_col_name"],
                        "from_column_id": column_id,
                        "to_table_id": ttid,
                        "to_table": r["to_name"],
                        "to_column": tcname,
                        "to_column_id": tcid,
                        "confidence": r["confidence"],
                        "link_origin": r["link_origin"],
                        "via_kinds": _safe_json_list(r["via_kinds_json"]),
                        "program_count": int(r["program_count"] or 0),
                        "fk_name": r["fk_name"],
                        "label": f"{r['program_count']}p" if int(r["program_count"] or 0) > 0 else "FK",
                    }
                )

    all_programs = _fetch_column_program_usages(conn, scan_id, table_id, crow, has_full_scan)
    callers_by_prog, caller_programs = _fetch_callers_for_programs(conn, scan_id, all_programs)
    write_programs_total = sum(1 for p in all_programs if p["access_mode"] == "W")
    if program_filter == "write":
        prog_candidates = [p for p in all_programs if p["access_mode"] == "W"]
    elif program_filter == "active":
        prog_candidates = [p for p in all_programs if any(k != "select" for k in p["usage_kinds"])]
    else:
        prog_candidates = all_programs

    shown_progs: dict[int, dict[str, Any]] = {}
    if scope in ("all", "programs"):
        for p in prog_candidates[:max_programs]:
            pid = int(p["program_id"])
            shown_progs[pid] = p
            pkey = f"prog:{pid}"
            is_write = p["access_mode"] == "W"
            kinds = p["usage_kinds"]
            label = "WRITE" if is_write else (kinds[0].upper() if kinds else "READ")
            if pkey not in node_by_key:
                n_obj = {
                    "key": pkey,
                    "kind": "program",
                    "id": pid,
                    "name": p["program_name"],
                    "meta": f"{p['program_file']} · {p['task_count']}t",
                    "role": "program",
                    "has_write": is_write,
                }
                node_by_key[pkey] = n_obj
                nodes.append(n_obj)
            edges.append(
                {
                    "id": f"cp-{pid}",
                    "kind": "program_usage",
                    "from_key": center_key,
                    "to_key": pkey,
                    "program_id": pid,
                    "program_name": p["program_name"],
                    "program_file": p["program_file"],
                    "has_write": is_write,
                    "usage_kinds": kinds,
                    "task_count": p["task_count"],
                    "sample_tasks": p["sample_tasks"],
                    "label": label,
                }
            )

        # Gene - Dec 22, 2026: Add upstream caller programs (Called By) connected to displayed direct programs
        if include_callers and shown_progs:
            shown_ids = set(shown_progs.keys())
            caller_candidates: dict[int, dict[str, Any]] = {}
            for tpid, c_list in callers_by_prog.items():
                if tpid not in shown_ids:
                    continue
                t_is_write = shown_progs[tpid]["access_mode"] == "W"
                for c in c_list:
                    cid = int(c["program_id"])
                    if cid == tpid:
                        continue
                    ce = caller_candidates.get(cid)
                    if ce is None:
                        caller_candidates[cid] = {
                            "program_id": cid,
                            "program_name": c["program_name"],
                            "program_file": c["program_file"],
                            "targets": {tpid: list(c["call_kinds"])},
                            "write_count": 1 if t_is_write else 0,
                        }
                    else:
                        if tpid not in ce["targets"]:
                            ce["targets"][tpid] = list(c["call_kinds"])
                            if t_is_write:
                                ce["write_count"] += 1
            ranked_callers = sorted(
                caller_candidates.values(),
                key=lambda x: (-x["write_count"], -len(x["targets"]), x["program_name"].lower()),
            )[:max_callers]
            for c in ranked_callers:
                cid = int(c["program_id"])
                direct_key = f"prog:{cid}"
                if direct_key in node_by_key:
                    from_key = direct_key
                else:
                    from_key = f"caller:{cid}"
                    if from_key not in node_by_key:
                        n_obj = {
                            "key": from_key,
                            "kind": "caller",
                            "id": cid,
                            "name": c["program_name"],
                            "meta": f"{c['program_file']} · calls {len(c['targets'])}p",
                            "role": "caller",
                            "has_write": c["write_count"] > 0,
                        }
                        node_by_key[from_key] = n_obj
                        nodes.append(n_obj)
                for tpid, ckinds in c["targets"].items():
                    tp = shown_progs[tpid]
                    edges.append(
                        {
                            "id": f"cc-{cid}-{tpid}",
                            "kind": "program_call",
                            "from_key": from_key,
                            "to_key": f"prog:{tpid}",
                            "caller_id": cid,
                            "caller_name": c["program_name"],
                            "caller_file": c["program_file"],
                            "program_id": tpid,
                            "program_name": tp["program_name"],
                            "program_file": tp["program_file"],
                            "call_kinds": ckinds,
                            "label": "calls",
                        }
                    )

    m_lines = ["flowchart LR"]
    center_mid = f"C_{table_id}_{column_id}"
    m_lines.append(f'  {center_mid}["{_mermaid_label(f"{trow["name"]}.{crow["name"]}")}"]')
    emitted_mids: set[str] = {center_mid}
    for n in nodes:
        if n["role"] == "center":
            continue
        safe_n = _mermaid_label(n["name"])
        if n["kind"] == "column":
            nid = f"C_{n['table_id']}_{n['column_id'] or _mermaid_ident(n['column_name'])}"
            if nid not in emitted_mids:
                emitted_mids.add(nid)
                m_lines.append(f'  {nid}[("{safe_n}")]')
        else:
            nid = f"P_{n['id']}"
            if nid not in emitted_mids:
                emitted_mids.add(nid)
                m_lines.append(f'  {nid}["{safe_n}"]')
    for e in edges[:30]:
        if e["kind"] == "program_call":
            f_id = f"P_{e['caller_id']}"
            t_id = f"P_{e['program_id']}"
        else:
            f_id = (
                center_mid
                if e["from_key"] == center_key
                else (
                    f"P_{e['program_id']}"
                    if e["from_key"].startswith("prog:")
                    else f"C_{e['from_table_id']}_{e['from_column_id'] or _mermaid_ident(e['from_column'])}"
                )
            )
            t_id = (
                center_mid
                if e["to_key"] == center_key
                else (
                    f"P_{e['program_id']}"
                    if e["to_key"].startswith("prog:")
                    else f"C_{e['to_table_id']}_{e['to_column_id'] or _mermaid_ident(e['to_column'])}"
                )
            )
        m_lines.append(f'  {f_id} -->|"{_mermaid_label(e["label"])}"| {t_id}')

    return {
        "center_column": {
            "table_id": int(trow["id"]),
            "table_name": trow["name"],
            "column_id": int(crow["id"]),
            "column_name": crow["name"],
            "data_type": crow["data_type"],
            "sql_data_type": crow["sql_data_type"],
        },
        "has_full_column_scan": has_full_scan,
        "nodes": nodes,
        "edges": edges,
        "totals": {
            "incoming_links": incoming_links_total,
            "outgoing_links": outgoing_links_total,
            "programs": len(all_programs),
            "write_programs": write_programs_total,
            "filtered_programs": len(prog_candidates),
            "caller_programs": len(caller_programs),
        },
        "mermaid": "\n".join(m_lines),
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
        m_lines.append(f'  {a} }}o--|| {b} : "{_mermaid_label(lbl)}"')

    # Gene - Dec 19, 2026: Include top 15 linked programs using this table for Full Map view
    usage_rows = conn.execute(
        """
        SELECT program_id, program_name, program_file, program_folder, access_mode, usage_kind
        FROM schema_table_usages
        WHERE scan_id = ? AND table_id = ?
        """,
        (scan_id, table_id),
    ).fetchall()
    prog_agg: dict[int, dict[str, Any]] = {}
    for ur in usage_rows:
        pid = int(ur["program_id"])
        entry = prog_agg.get(pid)
        if entry is None:
            prog_agg[pid] = {
                "program_id": pid,
                "program_name": ur["program_name"],
                "program_file": ur["program_file"],
                "program_folder": ur["program_folder"],
                "access_modes": set(),
                "usage_kinds": set(),
                "has_write": False,
                "subtask_count": 0,
            }
            entry = prog_agg[pid]
        if ur["access_mode"]:
            entry["access_modes"].add(ur["access_mode"])
            if ur["access_mode"] == "W":
                entry["has_write"] = True
        if ur["usage_kind"]:
            entry["usage_kinds"].add(ur["usage_kind"])
        entry["subtask_count"] += 1
    linked_programs = [
        {
            "program_id": p["program_id"],
            "program_name": p["program_name"],
            "program_file": p["program_file"],
            "program_folder": p["program_folder"],
            "access_modes": sorted(p["access_modes"]),
            "usage_kinds": sorted(p["usage_kinds"]),
            "has_write": p["has_write"],
            "subtask_count": p["subtask_count"],
        }
        for p in sorted(
            prog_agg.values(),
            key=lambda x: (-int(x["has_write"]), -x["subtask_count"], x["program_name"].lower()),
        )[:15]
    ]

    return {
        "center_table_id": center["id"],
        "nodes": sorted(nodes, key=lambda n: (0 if n["role"] == "center" else 1, n["name"])),
        "edges": edges,
        "total_matching_edges": len(raw_links),
        "linked_programs": linked_programs,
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
        # Gene - Dec 22, 2026: Filter by scan_id in IN subquery so SQLite uses idx_schema_link_usages_link
        where.append(
            "l.id IN (SELECT DISTINCT lu.link_id FROM schema_link_usages lu WHERE lu.scan_id = ? AND (lu.program_name LIKE ? OR lu.program_file LIKE ?))"
        )
        params.extend([scan_id, plike, plike])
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
    # Gene - Dec 22, 2026: Pass scan_id to use idx_schema_link_usages_link
    top_progs = _fetch_top_programs_for_links(conn, [r["id"] for r in rows], scan_id=scan_id)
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


# Gene - Dec 19, 2026: Preload top tables and called/caller programs for Programs list & Card Grid
def _fetch_program_previews(
    conn,
    scan_id: int,
    program_ids: list[int],
    limit_tables: int = 4,
    limit_programs: int = 4,
) -> tuple[dict[int, list[dict[str, Any]]], dict[int, list[dict[str, Any]]]]:
    if not program_ids:
        return {}, {}
    tables_by_prog: dict[int, dict[int, dict[str, Any]]] = {}
    calls_by_prog: dict[int, dict[tuple[int, str], dict[str, Any]]] = {}
    for start in range(0, len(program_ids), 200):
        chunk = program_ids[start : start + 200]
        ph = ",".join("?" for _ in chunk)
        trows = conn.execute(
            f"""
            SELECT u.program_id, u.table_id, t.name AS table_name, u.access_mode, u.usage_kind
            FROM schema_table_usages u
            JOIN schema_tables t ON t.id = u.table_id
            WHERE u.scan_id = ? AND u.program_id IN ({ph})
            """,
            [scan_id, *chunk],
        ).fetchall()
        for r in trows:
            pid = int(r["program_id"])
            tid = int(r["table_id"])
            tmap = tables_by_prog.setdefault(pid, {})
            entry = tmap.get(tid)
            is_write = r["access_mode"] == "W"
            if entry is None:
                tmap[tid] = {
                    "table_id": tid,
                    "table_name": r["table_name"],
                    "access_mode": "W" if is_write else "R",
                    "usage_kind": r["usage_kind"],
                }
            elif is_write:
                entry["access_mode"] = "W"

        # Gene - Dec 22, 2026: Split OR into UNION ALL so SQLite hits both from/to indexes, then dedupe by call id
        crows = conn.execute(
            f"""
            SELECT id, from_program_id, from_program_name, to_program_id, to_program_name, call_kind
            FROM schema_program_calls
            WHERE scan_id = ? AND from_program_id IN ({ph})
            UNION ALL
            SELECT id, from_program_id, from_program_name, to_program_id, to_program_name, call_kind
            FROM schema_program_calls
            WHERE scan_id = ? AND to_program_id IN ({ph})
            """,
            [scan_id, *chunk, scan_id, *chunk],
        ).fetchall()
        chunk_set = set(chunk)
        seen_call_ids: set[int] = set()
        for r in crows:
            cid = int(r["id"])
            if cid in seen_call_ids:
                continue
            seen_call_ids.add(cid)
            fid = int(r["from_program_id"])
            tid = int(r["to_program_id"])
            if fid in chunk_set:
                direction = "self" if fid == tid else "out"
                cmap = calls_by_prog.setdefault(fid, {})
                ckey = (tid, direction)
                if ckey not in cmap:
                    cmap[ckey] = {
                        "program_id": tid,
                        "program_name": r["to_program_name"],
                        "direction": direction,
                        "call_count": 1,
                        "call_kind": r["call_kind"],
                    }
                else:
                    cmap[ckey]["call_count"] += 1
            if tid in chunk_set and fid != tid:
                cmap = calls_by_prog.setdefault(tid, {})
                ckey = (fid, "in")
                if ckey not in cmap:
                    cmap[ckey] = {
                        "program_id": fid,
                        "program_name": r["from_program_name"],
                        "direction": "in",
                        "call_count": 1,
                        "call_kind": r["call_kind"],
                    }
                else:
                    cmap[ckey]["call_count"] += 1

    out_tables = {
        pid: sorted(
            tmap.values(),
            key=lambda x: (0 if x["access_mode"] == "W" else 1, x["table_name"].lower()),
        )[:limit_tables]
        for pid, tmap in tables_by_prog.items()
    }
    out_calls = {
        pid: sorted(
            cmap.values(),
            key=lambda x: (-x["call_count"], 0 if x["direction"] == "out" else 1, x["program_name"].lower()),
        )[:limit_programs]
        for pid, cmap in calls_by_prog.items()
    }
    return out_tables, out_calls


@router.get("/programs")
def list_schema_programs(
    q: str = Query(default="", max_length=150),
    folder: str = Query(default=""),
    task_type: str = Query(default="all"),
    has_tables: str = Query(default="all"),
    has_calls: str = Query(default="all"),
    # Gene - Dec, 19, 2026: filter programs by whether they have converted SQL tasks
    has_sql: str = Query(default="all"),
    write_only: str = Query(default="all"),
    # Gene - Dec 21, 2026: default program list sort to ascending program ID
    sort: str = Query(default="id"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=40, ge=10, le=200),
    # Gene - Dec 22, 2026: Allow Split List and SQL Converter picker to skip Card Grid preview queries
    include_previews: bool = Query(default=True),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        return {"items": [], "total": 0, "page": page, "page_size": page_size}
    scan_id = scan["id"]

    where = ["p.scan_id = ?"]
    params: list[Any] = [scan_id]
    term = q.strip()
    if term:
        # Gene - Dec 21, 2026: allow '#1234' style program ID lookups in search
        id_term = term[1:].strip() if term.startswith("#") else term
        like = f"%{term}%"
        # Gene - Dec 22, 2026: Pre-resolve matching table_ids and program_ids to hit idx_schema_table_usages_table
        tids = [
            int(r[0])
            for r in conn.execute(
                "SELECT id FROM schema_tables WHERE scan_id = ? AND (name LIKE ? OR physical_name LIKE ?)",
                (scan_id, like, like),
            ).fetchall()
        ]
        if not tids:
            where.append(
                "(p.name LIKE ? OR p.filename LIKE ? OR p.folder_name LIKE ? OR p.public_name LIKE ? "
                "OR CAST(p.program_id AS TEXT) = ?)"
            )
            params.extend([like, like, like, like, id_term])
        elif len(tids) <= 300:
            tph = ",".join("?" for _ in tids)
            matched_pids = [
                int(r[0])
                for r in conn.execute(
                    f"SELECT DISTINCT program_id FROM schema_table_usages WHERE scan_id = ? AND table_id IN ({tph})",
                    [scan_id, *tids],
                ).fetchall()
            ]
            if 0 < len(matched_pids) <= 400:
                pph = ",".join("?" for _ in matched_pids)
                where.append(
                    "(p.name LIKE ? OR p.filename LIKE ? OR p.folder_name LIKE ? OR p.public_name LIKE ? "
                    f"OR CAST(p.program_id AS TEXT) = ? OR p.program_id IN ({pph}))"
                )
                params.extend([like, like, like, like, id_term, *matched_pids])
            elif len(matched_pids) > 400:
                where.append(
                    "(p.name LIKE ? OR p.filename LIKE ? OR p.folder_name LIKE ? OR p.public_name LIKE ? "
                    "OR CAST(p.program_id AS TEXT) = ? OR p.program_id IN ("
                    f"SELECT DISTINCT u.program_id FROM schema_table_usages u WHERE u.scan_id = ? AND u.table_id IN ({tph})"
                    "))"
                )
                params.extend([like, like, like, like, id_term, scan_id, *tids])
            else:
                where.append(
                    "(p.name LIKE ? OR p.filename LIKE ? OR p.folder_name LIKE ? OR p.public_name LIKE ? "
                    "OR CAST(p.program_id AS TEXT) = ?)"
                )
                params.extend([like, like, like, like, id_term])
        else:
            where.append(
                "(p.name LIKE ? OR p.filename LIKE ? OR p.folder_name LIKE ? OR p.public_name LIKE ? "
                "OR CAST(p.program_id AS TEXT) = ? OR EXISTS ("
                "SELECT 1 FROM schema_table_usages u JOIN schema_tables t ON t.id = u.table_id "
                "WHERE u.scan_id = p.scan_id AND u.program_id = p.program_id AND (t.name LIKE ? OR t.physical_name LIKE ?)"
                "))"
            )
            params.extend([like, like, like, like, id_term, like, like])

    if folder:
        if folder == "__root__":
            where.append("p.folder_name = ''")
        else:
            where.append("p.folder_name = ?")
            params.append(folder)

    if task_type and task_type != "all":
        where.append("p.task_type = ?")
        params.append(task_type)

    if has_tables == "yes":
        where.append("p.table_count > 0")
    elif has_tables == "no":
        where.append("p.table_count = 0")

    if has_calls == "yes":
        where.append("(p.outgoing_call_count + p.incoming_call_count) > 0")
    elif has_calls == "no":
        where.append("(p.outgoing_call_count + p.incoming_call_count) = 0")

    # Gene - Dec, 19, 2026: apply has_sql filter
    if has_sql == "yes":
        where.append("p.sql_task_count > 0")
    elif has_sql == "no":
        where.append("p.sql_task_count = 0")

    if write_only == "yes":
        where.append(
            "EXISTS (SELECT 1 FROM schema_table_usages u WHERE u.scan_id = p.scan_id AND u.program_id = p.program_id AND u.access_mode = 'W')"
        )

    # order_sql = {
    #     # Gene - Dec 21, 2026: allow sorting programs by SQL task count and default fallback to program ID
    #     "sql": "p.sql_task_count DESC, p.table_count DESC, p.name ASC",
    #     "tables": "p.table_count DESC, p.link_count DESC, p.name ASC",
    #     "calls": "(p.outgoing_call_count + p.incoming_call_count) DESC, p.table_count DESC, p.name ASC",
    #     "links": "p.link_count DESC, p.table_count DESC, p.name ASC",
    #     "name": "p.name ASC, p.program_id ASC",
    #     "id": "p.program_id ASC",
    # }.get(sort, "p.program_id ASC")
    # Gene - Dec, 22, 2026: add program_id tie-breaker so offset pages stay stable during scroll loads
    order_sql = {
        "sql": "p.sql_task_count DESC, p.table_count DESC, p.name ASC, p.program_id ASC",
        "tables": "p.table_count DESC, p.link_count DESC, p.name ASC, p.program_id ASC",
        "calls": "(p.outgoing_call_count + p.incoming_call_count) DESC, p.table_count DESC, p.name ASC, p.program_id ASC",
        "links": "p.link_count DESC, p.table_count DESC, p.name ASC, p.program_id ASC",
        "name": "p.name ASC, p.program_id ASC",
        "id": "p.program_id ASC",
    }.get(sort, "p.program_id ASC")

    where_clause = " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) FROM schema_programs p WHERE {where_clause}", params).fetchone()[0]
    offset = (page - 1) * page_size
    rows = conn.execute(
        f"""
        SELECT p.*
        FROM schema_programs p
        WHERE {where_clause}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        [*params, page_size, offset],
    ).fetchall()
    pids = [int(r["program_id"]) for r in rows]
    # Gene - Dec 22, 2026: Skip Card Grid preview queries when include_previews is false
    tables_map, calls_map = _fetch_program_previews(conn, scan_id, pids) if include_previews else ({}, {})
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
                "outgoing_call_count": r["outgoing_call_count"],
                "incoming_call_count": r["incoming_call_count"],
                # Gene - Dec, 19, 2026: expose SQL task count on program rows
                "sql_task_count": r["sql_task_count"],
                "connected_tables": tables_map.get(int(r["program_id"]), []),
                "connected_programs": calls_map.get(int(r["program_id"]), []),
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
    # Gene - Dec 19, 2026: Deduplicated summary of tables touched by this program
    ts_map: dict[int, dict[str, Any]] = {}
    for r in table_rows:
        tid = int(r["table_id"])
        entry = ts_map.get(tid)
        if entry is None:
            ts_map[tid] = {
                "table_id": tid,
                "table_name": r["table_name"],
                "data_source": r["data_source"],
                "usage_kinds": set(),
                "access_modes": set(),
                "has_write": False,
                "subtask_count": 0,
            }
            entry = ts_map[tid]
        if r["usage_kind"]:
            entry["usage_kinds"].add(r["usage_kind"])
        if r["access_mode"]:
            entry["access_modes"].add(r["access_mode"])
            if r["access_mode"] == "W":
                entry["has_write"] = True
        entry["subtask_count"] += 1
    table_summary = [
        {
            "table_id": v["table_id"],
            "table_name": v["table_name"],
            "data_source": v["data_source"],
            "usage_kinds": sorted(v["usage_kinds"]),
            "access_modes": sorted(v["access_modes"]),
            "has_write": v["has_write"],
            "subtask_count": v["subtask_count"],
        }
        for v in sorted(ts_map.values(), key=lambda x: (-int(x["has_write"]), x["table_name"].lower()))
    ]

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

    out_call_rows = conn.execute(
        """
        SELECT * FROM schema_program_calls
        WHERE scan_id = ? AND from_program_id = ?
        ORDER BY to_program_name ASC, task_path ASC, call_kind ASC
        """,
        (scan_id, program_id),
    ).fetchall()
    in_call_rows = conn.execute(
        """
        SELECT * FROM schema_program_calls
        WHERE scan_id = ? AND to_program_id = ?
        ORDER BY from_program_name ASC, task_path ASC, call_kind ASC
        """,
        (scan_id, program_id),
    ).fetchall()
    # Gene - Dec, 19, 2026: quick SQL counts for the detail tab badge
    sql_stats = conn.execute(
        """
        SELECT
            COUNT(*) AS total_tasks,
            SUM(CASE WHEN has_data_source = 1 THEN 1 ELSE 0 END) AS sql_tasks,
            SUM(CASE WHEN is_direct_sql = 1 THEN 1 ELSE 0 END) AS direct_sql_tasks
        FROM schema_program_tasks
        WHERE scan_id = ? AND program_id = ?
        """,
        (scan_id, program_id),
    ).fetchone()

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
            "table_count": prow["table_count"],
            "link_count": prow["link_count"],
            "outgoing_call_count": prow["outgoing_call_count"],
            "incoming_call_count": prow["incoming_call_count"],
            "sql_task_count": prow["sql_task_count"],
        },
        "sql_summary": {
            "total_tasks": int((sql_stats["total_tasks"] if sql_stats else 0) or 0),
            "sql_tasks": int((sql_stats["sql_tasks"] if sql_stats else 0) or 0),
            "direct_sql_tasks": int((sql_stats["direct_sql_tasks"] if sql_stats else 0) or 0),
        },
        "table_summary": table_summary,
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
        # "outgoing_calls": [
        #     {
        #         "program_id": r["to_program_id"],
        #         "program_name": r["to_program_name"],
        #         "program_file": r["to_program_file"],
        #         "program_folder": r["to_program_folder"],
        #         "task_path": r["task_path"],
        #         "call_kind": r["call_kind"],
        #         "arg_count": r["arg_count"],
        #     }
        #     for r in out_call_rows
        # ],
        # "incoming_calls": [
        #     {
        #         "program_id": r["from_program_id"],
        #         "program_name": r["from_program_name"],
        #         "program_file": r["from_program_file"],
        #         "program_folder": r["from_program_folder"],
        #         "task_path": r["task_path"],
        #         "call_kind": r["call_kind"],
        #         "arg_count": r["arg_count"],
        #     }
        #     for r in in_call_rows
        # ],
        # Gene - Dec, 19, 2026: attach arg_bindings to outgoing and incoming calls
        "outgoing_calls": [
            {
                "program_id": r["to_program_id"],
                "program_name": r["to_program_name"],
                "program_file": r["to_program_file"],
                "program_folder": r["to_program_folder"],
                "task_path": r["task_path"],
                "call_kind": r["call_kind"],
                "arg_count": r["arg_count"],
                "arg_bindings": _safe_json_list(r["arg_bindings_json"]),
            }
            for r in out_call_rows
        ],
        "incoming_calls": [
            {
                "program_id": r["from_program_id"],
                "program_name": r["from_program_name"],
                "program_file": r["from_program_file"],
                "program_folder": r["from_program_folder"],
                "task_path": r["task_path"],
                "call_kind": r["call_kind"],
                "arg_count": r["arg_count"],
                "arg_bindings": _safe_json_list(r["arg_bindings_json"]),
            }
            for r in in_call_rows
        ],
    }


# Gene - Dec, 19, 2026: task-tree SQL output plus caller and callee arg bindings
@router.get("/programs/{program_id}/sql")
def get_program_sql(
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

    task_rows = conn.execute(
        """
        SELECT * FROM schema_program_tasks
        WHERE scan_id = ? AND program_id = ?
        ORDER BY sort_order ASC, id ASC
        """,
        (scan_id, program_id),
    ).fetchall()

    caller_rows = conn.execute(
        """
        SELECT c.*, COALESCE(p.sql_task_count, 0) AS other_sql_task_count
        FROM schema_program_calls c
        LEFT JOIN schema_programs p
            ON p.scan_id = c.scan_id AND p.program_id = c.from_program_id
        WHERE c.scan_id = ? AND c.to_program_id = ?
        ORDER BY c.from_program_name ASC, c.task_path ASC, c.call_kind ASC
        """,
        (scan_id, program_id),
    ).fetchall()

    callee_rows = conn.execute(
        """
        SELECT c.*, COALESCE(p.sql_task_count, 0) AS other_sql_task_count
        FROM schema_program_calls c
        LEFT JOIN schema_programs p
            ON p.scan_id = c.scan_id AND p.program_id = c.to_program_id
        WHERE c.scan_id = ? AND c.from_program_id = ?
        ORDER BY c.to_program_name ASC, c.task_path ASC, c.call_kind ASC
        """,
        (scan_id, program_id),
    ).fetchall()

    # Gene - Dec 21, 2026: resolve table IDs for clickable table chips in the SQL Converter
    referenced_names: set[str] = set()
    for t in task_rows:
        if t["main_table"]:
            referenced_names.add(str(t["main_table"]).strip().lower())
    for r in (*caller_rows, *callee_rows):
        for b in _safe_json_list(r["arg_bindings_json"]):
            st = str((b or {}).get("source_table") or "").strip().lower()
            if st:
                referenced_names.add(st)
    table_ids: dict[str, int] = {}
    if referenced_names:
        # Gene - Dec 26, 2026: Prefer canonical MyFlo tables with highest usage over alias rows instead of last-row-wins
        trows = conn.execute(
            "SELECT id, name, physical_name, data_source, program_usage_count, column_count FROM schema_tables WHERE scan_id = ?",
            (scan_id,),
        ).fetchall()
        best_scores: dict[str, tuple[int, int, int, int, int]] = {}
        for tr in trows:
            tid = int(tr["id"])
            n_low = (tr["name"] or "").strip().lower()
            p_low = (tr["physical_name"] or "").strip().lower()
            is_myflo = 1 if (tr["data_source"] or "").strip().lower() == "myflo" else 0
            is_exact = 1 if (p_low and n_low == p_low) else 0
            score = (
                is_myflo,
                is_exact,
                int(tr["program_usage_count"] or 0),
                int(tr["column_count"] or 0),
                -tid,
            )
            if n_low in referenced_names and (n_low not in best_scores or score > best_scores[n_low]):
                best_scores[n_low] = score
                table_ids[n_low] = tid
            if p_low in referenced_names and (p_low not in best_scores or score > best_scores[p_low]):
                best_scores[p_low] = score
                table_ids[p_low] = tid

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
            "sql_task_count": prow["sql_task_count"],
        },
        "table_ids": table_ids,
        "tasks": [
            {
                "task_isn": t["task_isn"],
                "level": t["level"],
                "sort_order": t["sort_order"],
                "hierarchy_path": t["hierarchy_path"],
                "task_path": t["task_path"],
                "description": t["description"],
                "main_table": t["main_table"],
                "data_source": t["data_source"],
                "initial_mode": t["initial_mode"],
                "task_kind": t["task_kind"],
                "has_data_source": bool(t["has_data_source"]),
                "is_direct_sql": bool(t["is_direct_sql"]),
                "is_unused": bool(t["is_unused"]),
                "sql_text": t["sql_text"],
                "params": _safe_json_list(t["params_json"]),
                "direct_sql_args": _safe_json_list(t["direct_sql_args_json"]),
            }
            for t in task_rows
        ],
        "callers": [
            {
                "program_id": r["from_program_id"],
                "program_name": r["from_program_name"],
                "program_file": r["from_program_file"],
                "program_folder": r["from_program_folder"],
                "task_path": r["task_path"],
                "call_kind": r["call_kind"],
                "arg_count": r["arg_count"],
                "sql_task_count": r["other_sql_task_count"],
                "arg_bindings": _safe_json_list(r["arg_bindings_json"]),
            }
            for r in caller_rows
        ],
        "callees": [
            {
                "program_id": r["to_program_id"],
                "program_name": r["to_program_name"],
                "program_file": r["to_program_file"],
                "program_folder": r["to_program_folder"],
                "task_path": r["task_path"],
                "call_kind": r["call_kind"],
                "arg_count": r["arg_count"],
                "sql_task_count": r["other_sql_task_count"],
                "arg_bindings": _safe_json_list(r["arg_bindings_json"]),
            }
            for r in callee_rows
        ],
    }


# Gene - Dec 19, 2026: Interactive program ego-network showing callers, linked tables, and called programs
@router.get("/programs/{program_id}/graph")
def get_program_graph(
    program_id: int,
    scope: str = Query(default="all", pattern="^(all|tables|programs)$"),
    max_tables: int = Query(default=14, ge=4, le=30),
    max_programs: int = Query(default=14, ge=4, le=30),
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

    center_key = f"prog:{program_id}"
    nodes: list[dict[str, Any]] = [
        {
            "key": center_key,
            "kind": "program",
            "id": int(prow["program_id"]),
            "name": prow["name"],
            "meta": prow["filename"],
            "role": "center",
            "has_write": False,
        }
    ]
    edges: list[dict[str, Any]] = []

    # Group table usages for this program
    table_agg: dict[int, dict[str, Any]] = {}
    if scope in ("all", "tables"):
        trows = conn.execute(
            """
            SELECT u.table_id, t.name AS table_name, t.column_count, u.access_mode, u.usage_kind, u.task_path
            FROM schema_table_usages u
            JOIN schema_tables t ON t.id = u.table_id
            WHERE u.scan_id = ? AND u.program_id = ?
            """,
            (scan_id, program_id),
        ).fetchall()
        for r in trows:
            tid = int(r["table_id"])
            entry = table_agg.get(tid)
            if entry is None:
                table_agg[tid] = {
                    "table_id": tid,
                    "name": r["table_name"],
                    "column_count": int(r["column_count"] or 0),
                    "has_write": False,
                    "usage_kinds": set(),
                    "task_paths": set(),
                    "count": 0,
                }
                entry = table_agg[tid]
            if r["access_mode"] == "W":
                entry["has_write"] = True
            if r["usage_kind"]:
                entry["usage_kinds"].add(r["usage_kind"])
            if r["task_path"]:
                entry["task_paths"].add(r["task_path"])
            entry["count"] += 1

        top_tables = sorted(
            table_agg.values(),
            key=lambda x: (-int(x["has_write"]), -x["count"], x["name"].lower()),
        )[:max_tables]
        for t in top_tables:
            tkey = f"tbl:{t['table_id']}"
            ukinds = sorted(t["usage_kinds"])
            tpaths = sorted(t["task_paths"])[:8]
            nodes.append(
                {
                    "key": tkey,
                    "kind": "table",
                    "id": t["table_id"],
                    "name": t["name"],
                    "meta": f"{'WRITE' if t['has_write'] else 'READ'} · {t['column_count']} cols",
                    "role": "table",
                    "has_write": t["has_write"],
                }
            )
            edges.append(
                {
                    "id": f"tu-{t['table_id']}",
                    "kind": "table_usage",
                    "from_key": center_key,
                    "to_key": tkey,
                    "label": "WRITE" if t["has_write"] else "READ",
                    "detail": ", ".join(ukinds) or "table",
                    "has_write": t["has_write"],
                    "call_kinds": [],
                    "usage_kinds": ukinds,
                    "task_paths": tpaths,
                    "target_kind": "table",
                    "target_id": t["table_id"],
                    "target_name": t["name"],
                }
            )

    # Group callers and callees for this program
    callers_agg: dict[int, dict[str, Any]] = {}
    callees_agg: dict[int, dict[str, Any]] = {}
    if scope in ("all", "programs"):
        in_rows = conn.execute(
            """
            SELECT from_program_id, from_program_name, from_program_file, call_kind, task_path
            FROM schema_program_calls
            WHERE scan_id = ? AND to_program_id = ?
            """,
            (scan_id, program_id),
        ).fetchall()
        for r in in_rows:
            pid = int(r["from_program_id"])
            entry = callers_agg.get(pid)
            if entry is None:
                callers_agg[pid] = {
                    "program_id": pid,
                    "name": r["from_program_name"],
                    "filename": r["from_program_file"],
                    "call_kinds": set(),
                    "task_paths": set(),
                    "count": 0,
                }
                entry = callers_agg[pid]
            if r["call_kind"]:
                entry["call_kinds"].add(r["call_kind"])
            if r["task_path"]:
                entry["task_paths"].add(r["task_path"])
            entry["count"] += 1

        out_rows = conn.execute(
            """
            SELECT to_program_id, to_program_name, to_program_file, call_kind, task_path
            FROM schema_program_calls
            WHERE scan_id = ? AND from_program_id = ?
            """,
            (scan_id, program_id),
        ).fetchall()
        for r in out_rows:
            pid = int(r["to_program_id"])
            entry = callees_agg.get(pid)
            if entry is None:
                callees_agg[pid] = {
                    "program_id": pid,
                    "name": r["to_program_name"],
                    "filename": r["to_program_file"],
                    "call_kinds": set(),
                    "task_paths": set(),
                    "count": 0,
                }
                entry = callees_agg[pid]
            if r["call_kind"]:
                entry["call_kinds"].add(r["call_kind"])
            if r["task_path"]:
                entry["task_paths"].add(r["task_path"])
            entry["count"] += 1

        half_p = max(2, max_programs // 2)
        top_callers = sorted(callers_agg.values(), key=lambda x: (-x["count"], x["name"].lower()))[:half_p]
        top_callees = sorted(
            callees_agg.values(), key=lambda x: (-x["count"], x["name"].lower())
        )[: max(2, max_programs - len(top_callers))]

        node_by_key: dict[str, dict[str, Any]] = {center_key: nodes[0]}
        for c in top_callers:
            ckey = f"prog:{c['program_id']}"
            ckinds = sorted(c["call_kinds"])
            tpaths = sorted(c["task_paths"])[:8]
            if c["program_id"] != program_id and ckey not in node_by_key:
                n_obj = {
                    "key": ckey,
                    "kind": "program",
                    "id": c["program_id"],
                    "name": c["name"],
                    "meta": c["filename"],
                    "role": "caller",
                    "has_write": False,
                }
                node_by_key[ckey] = n_obj
                nodes.append(n_obj)
            edges.append(
                {
                    "id": f"in-{c['program_id']}",
                    "kind": "program_call",
                    "from_key": ckey,
                    "to_key": center_key,
                    "label": f"{c['count']}x call" if c["count"] > 1 else "calls",
                    "detail": ", ".join(ckinds) or "call_prog",
                    "has_write": False,
                    "call_kinds": ckinds,
                    "usage_kinds": [],
                    "task_paths": tpaths,
                    "target_kind": "program",
                    "target_id": c["program_id"],
                    "target_name": c["name"],
                }
            )

        for c in top_callees:
            if c["program_id"] == program_id:
                # Self-call already captured as caller/self loop edge if present above
                if any(e["from_key"] == center_key and e["to_key"] == center_key for e in edges):
                    continue
            ckey = f"prog:{c['program_id']}"
            ckinds = sorted(c["call_kinds"])
            tpaths = sorted(c["task_paths"])[:8]
            if c["program_id"] != program_id:
                if ckey in node_by_key:
                    node_by_key[ckey]["role"] = "both"
                else:
                    n_obj = {
                        "key": ckey,
                        "kind": "program",
                        "id": c["program_id"],
                        "name": c["name"],
                        "meta": c["filename"],
                        "role": "callee",
                        "has_write": False,
                    }
                    node_by_key[ckey] = n_obj
                    nodes.append(n_obj)
            edges.append(
                {
                    "id": f"out-{c['program_id']}",
                    "kind": "program_call",
                    "from_key": center_key,
                    "to_key": ckey,
                    "label": f"{c['count']}x call" if c["count"] > 1 else "calls",
                    "detail": ", ".join(ckinds) or "call_prog",
                    "has_write": False,
                    "call_kinds": ckinds,
                    "usage_kinds": [],
                    "task_paths": tpaths,
                    "target_kind": "program",
                    "target_id": c["program_id"],
                    "target_name": c["name"],
                }
            )

    # Build Mermaid flowchart LR snippet
    m_lines = ["flowchart LR"]
    center_mid = f"P_{program_id}"
    safe_center = _mermaid_label(prow["name"])
    m_lines.append(f'  {center_mid}["{safe_center}"]')
    for n in nodes:
        if n["role"] == "center":
            continue
        safe_n = _mermaid_label(n["name"])
        if n["kind"] == "table":
            m_lines.append(f'  T_{n["id"]}[("{safe_n}")]')
        else:
            m_lines.append(f'  P_{n["id"]}["{safe_n}"]')
    for e in edges[:30]:
        f_mid = f"P_{e['from_key'].split(':', 1)[1]}" if e["from_key"].startswith("prog:") else f"T_{e['from_key'].split(':', 1)[1]}"
        t_mid = f"P_{e['to_key'].split(':', 1)[1]}" if e["to_key"].startswith("prog:") else f"T_{e['to_key'].split(':', 1)[1]}"
        m_lines.append(f'  {f_mid} -->|"{_mermaid_label(e["label"])}"| {t_mid}')

    return {
        "center_program": {
            "program_id": int(prow["program_id"]),
            "name": prow["name"],
            "filename": prow["filename"],
        },
        "nodes": nodes,
        "edges": edges,
        "totals": {
            "tables": len(table_agg),
            "callers": len(callers_agg),
            "callees": len(callees_agg),
        },
        "mermaid": "\n".join(m_lines),
    }


# @router.post("/scan")
# def run_schema_scan(
#     body: SchemaScanRequest,
#     request: Request,
#     user=Depends(require_permission("schema_map.scan")),
#     conn=Depends(get_db),
# ):
# Gene - Dec, 25, 2026: allow async_mode=true on /schema-map/scan to avoid proxy timeouts
@router.post("/scan")
def run_schema_scan(
    body: SchemaScanRequest,
    request: Request,
    async_mode: bool = Query(default=False),
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    settings = get_settings()
    # Gene - Dec, 22, 2026: Vercel check removed
    # if settings.is_vercel:
    #     raise HTTPException(
    #         status_code=400,
    #         detail="Local Rust scanning is unavailable in serverless staging. Import a JSON snapshot instead.",
    #     )
    if not resolve_schema_scan_enabled(conn, settings):
        raise HTTPException(
            status_code=403,
            detail="Local server scanning is disabled in production. Import a JSON snapshot instead.",
        )

    validated_src = _validate_schema_source_path(body.source_dir, settings, conn)
    scanner_bin = resolve_schema_scanner_path(conn, settings)

    def _run_work(work_conn, report_fn, audit_request):
        if report_fn:
            report_fn(15, "scanning", f"Scanning uniPaaS XML in {validated_src.name}...")
        payload = run_rust_scanner(
            source_dir=str(validated_src),
            include_unused=body.include_unused,
            include_orphans=body.include_orphans,
            scanner_bin=scanner_bin,
        )
        sql_meta = None
        sql_warning = ""
        if body.sync_sql:
            if report_fn:
                report_fn(55, "syncing", f"Syncing SQL Server metadata from {body.sql_server}/{body.sql_database}...")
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

        if report_fn:
            report_fn(80, "saving", "Saving schema snapshot to SQLite...")
        # Gene - Dec 30, 2026: Forward progress_callback so cleanup and digest phases update job progress cleanly
        result = ingest_scanner_payload(
            work_conn,
            payload,
            user_id=user["id"],
            sql_meta=sql_meta,
            replace_previous=True,
            progress_callback=report_fn,
        )
        _save_setting(work_conn, "schema_source_dir", str(validated_src))
        _save_setting(work_conn, "schema_sql_server", body.sql_server)
        _save_setting(work_conn, "schema_sql_database", body.sql_database)

        if body.save_folder:
            now = utc_now_iso()
            fname = body.folder_name.strip() or validated_src.name or "Saved Folder"
            existing = work_conn.execute(
                "SELECT id FROM schema_scan_folders WHERE LOWER(source_dir) = LOWER(?)",
                (str(validated_src),),
            ).fetchone()
            if existing:
                work_conn.execute(
                    """
                    UPDATE schema_scan_folders
                    SET name = ?, include_unused = ?, include_orphans = ?, sync_sql = ?,
                        sql_server = ?, sql_database = ?, sql_auth_mode = ?, sql_user = ?,
                        last_scanned_at = ?, last_tables_count = ?, last_programs_count = ?,
                        last_links_count = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        fname,
                        1 if body.include_unused else 0,
                        1 if body.include_orphans else 0,
                        1 if body.sync_sql else 0,
                        body.sql_server.strip(),
                        body.sql_database.strip(),
                        body.sql_auth_mode,
                        body.sql_user.strip(),
                        now,
                        int(result["scan"].get("tables_count") or 0),
                        int(result["scan"].get("programs_scanned") or 0),
                        int(result["scan"].get("links_count") or 0),
                        now,
                        existing["id"],
                    ),
                )
            else:
                has_any = work_conn.execute("SELECT COUNT(*) FROM schema_scan_folders").fetchone()[0] > 0
                work_conn.execute(
                    """
                    INSERT INTO schema_scan_folders (
                        name, source_dir, include_unused, include_orphans, sync_sql,
                        sql_server, sql_database, sql_auth_mode, sql_user, is_default,
                        last_scanned_at, last_tables_count, last_programs_count, last_links_count,
                        created_by, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        fname,
                        str(validated_src),
                        1 if body.include_unused else 0,
                        1 if body.include_orphans else 0,
                        1 if body.sync_sql else 0,
                        body.sql_server.strip(),
                        body.sql_database.strip(),
                        body.sql_auth_mode,
                        body.sql_user.strip(),
                        0 if has_any else 1,
                        now,
                        int(result["scan"].get("tables_count") or 0),
                        int(result["scan"].get("programs_scanned") or 0),
                        int(result["scan"].get("links_count") or 0),
                        user["id"],
                        now,
                        now,
                    ),
                )

        log_audit(
            work_conn,
            action="schema_map.scan",
            entity_type="schema_scan",
            entity_id=str(result["scan"].get("id", "")),
            target_label=str(validated_src),
            summary=(
                f"Scanned uniPaaS XML ({result['scan'].get('tables_count', 0)} tables, "
                f"{result['scan'].get('links_count', 0)} links, "
                f"{result['scan'].get('programs_scanned', 0)} programs)"
                + (f" + SQL {body.sql_server}/{body.sql_database}" if sql_meta else "")
            ),
            user=user,
            request=audit_request,
            details={"include_unused": body.include_unused, "sync_sql": bool(sql_meta), "sql_warning": sql_warning},
        )
        return {**result, "sql_warning": sql_warning}

    if async_mode:
        # Gene - Dec 26, 2026: Serialize concurrent async schema scans via exclusive_key
        try:
            job = submit_background_job(
                "schema_scan",
                f"uniPaaS Scan: {validated_src.name}",
                user["id"],
                lambda job_conn, report: _run_work(job_conn, report, None),
                exclusive_key="schema_scan",
            )
        except JobConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        return JSONResponse({"job_id": job["id"], "status": job["status"], "job": job}, status_code=202)

    try:
        return _run_work(conn, None, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# Gene - Dec 19, 2026: Saved scan folder CRUD, safe folder browser, and 1-click folder rescan
@router.get("/folders")
def list_schema_scan_folders(
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    settings = get_settings()
    rows = conn.execute(
        "SELECT * FROM schema_scan_folders ORDER BY is_default DESC, name ASC, id ASC"
    ).fetchall()
    return {
        "items": [_serialize_folder_row(r, settings, conn) for r in rows],
        "local_scan_enabled": resolve_schema_scan_enabled(conn, settings),
        "scan_root_restricted": bool(settings.is_production and resolve_schema_scan_allowed_root(conn, settings)),
    }


@router.get("/folders/browse")
def browse_schema_scan_folders(
    path: str = Query(default="", max_length=500),
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    settings = get_settings()
    # Gene - Dec, 22, 2026: Vercel check removed
    # if settings.is_vercel:
    #     raise HTTPException(status_code=400, detail="Folder browsing is unavailable in serverless staging.")
    if not resolve_schema_scan_enabled(conn, settings):
        raise HTTPException(status_code=403, detail="Local server scanning is disabled in production.")

    raw = path.strip()
    allowed_root = resolve_schema_scan_allowed_root(conn, settings)
    if not raw:
        if allowed_root:
            current = Path(allowed_root).expanduser().resolve()
        else:
            saved_default = resolve_schema_source_dir(conn, settings)
            candidate = Path(saved_default).expanduser().resolve() if saved_default else None
            if candidate and candidate.is_dir():
                current = candidate
            else:
                current = Path.home().resolve()
    else:
        current = _validate_schema_source_path(raw, settings, conn)

    if not current.is_dir():
        raise HTTPException(status_code=400, detail=f"Folder does not exist: {current}")

    parent_path = ""
    if current.parent != current:
        if _is_path_allowed(current.parent, settings, conn):
            parent_path = str(current.parent)

    entries: list[dict[str, Any]] = []
    try:
        children = sorted(
            [p for p in current.iterdir() if p.is_dir() and not p.name.startswith(".")],
            key=lambda p: p.name.lower(),
        )
        for child in children[:200]:
            try:
                has_ds = (child / "DataSources.xml").is_file()
            except OSError:
                has_ds = False
            entries.append(
                {
                    "name": child.name,
                    "path": str(child),
                    "has_datasources_xml": has_ds,
                }
            )
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"Unable to read folder: {exc}")

    return {
        "current_path": str(current),
        "parent_path": parent_path,
        "has_datasources_xml": (current / "DataSources.xml").is_file(),
        "entries": entries,
    }


@router.post("/folders")
def create_schema_scan_folder(
    body: SchemaScanFolderPayload,
    request: Request,
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    settings = get_settings()
    # Gene - Dec, 22, 2026: Vercel check removed
    # if settings.is_vercel:
    #     raise HTTPException(status_code=400, detail="Saved local folders are unavailable in serverless staging.")
    if not resolve_schema_scan_enabled(conn, settings):
        raise HTTPException(status_code=403, detail="Local server scanning is disabled in production.")

    validated = _validate_schema_source_path(body.source_dir, settings, conn)
    now = utc_now_iso()
    existing_count = conn.execute("SELECT COUNT(*) FROM schema_scan_folders").fetchone()[0]
    make_default = 1 if (body.is_default or existing_count == 0) else 0
    if make_default:
        conn.execute("UPDATE schema_scan_folders SET is_default = 0")

    cur = conn.execute(
        """
        INSERT INTO schema_scan_folders (
            name, source_dir, include_unused, include_orphans, sync_sql,
            sql_server, sql_database, sql_auth_mode, sql_user, is_default,
            created_by, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            body.name.strip(),
            str(validated),
            1 if body.include_unused else 0,
            1 if body.include_orphans else 0,
            1 if body.sync_sql else 0,
            body.sql_server.strip(),
            body.sql_database.strip(),
            body.sql_auth_mode,
            body.sql_user.strip(),
            make_default,
            user["id"],
            now,
            now,
        ),
    )
    folder_id = int(cur.lastrowid)
    row = conn.execute("SELECT * FROM schema_scan_folders WHERE id = ?", (folder_id,)).fetchone()
    # Gene - Dec 22, 2026: Record initial saved scan folder snapshot (never SQL passwords)
    create_changes = compute_field_changes(
        None,
        {
            "name": body.name.strip(),
            "source_dir": str(validated),
            "include_unused": bool(body.include_unused),
            "include_orphans": bool(body.include_orphans),
            "sync_sql": bool(body.sync_sql),
            "sql_server": body.sql_server.strip(),
            "sql_database": body.sql_database.strip(),
            "sql_auth_mode": body.sql_auth_mode,
            "sql_user": body.sql_user.strip(),
            "is_default": bool(make_default),
        },
        fields=(
            "name",
            "source_dir",
            "include_unused",
            "include_orphans",
            "sync_sql",
            "sql_server",
            "sql_database",
            "sql_auth_mode",
            "sql_user",
            "is_default",
        ),
        labels={
            "source_dir": "Source Folder",
            "include_unused": "Include Unused",
            "include_orphans": "Include Orphans",
            "sync_sql": "Sync SQL",
            "sql_server": "SQL Server",
            "sql_database": "SQL Database",
            "sql_auth_mode": "SQL Auth Mode",
            "sql_user": "SQL User",
            "is_default": "Default",
        },
    )
    log_audit(
        conn,
        action="schema_map.folder_create",
        entity_type="schema_scan_folder",
        entity_id=str(folder_id),
        target_label=body.name.strip(),
        summary=f"Added saved scan folder '{body.name.strip()}' ({validated})",
        user=user,
        request=request,
        details={"changes": create_changes},
    )
    return {"folder": _serialize_folder_row(row, settings, conn)}


@router.put("/folders/{folder_id}")
def update_schema_scan_folder(
    folder_id: int,
    body: SchemaScanFolderPayload,
    request: Request,
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    settings = get_settings()
    # Gene - Dec, 22, 2026: Vercel check removed
    # if settings.is_vercel:
    #     raise HTTPException(status_code=400, detail="Saved local folders are unavailable in serverless staging.")
    if not resolve_schema_scan_enabled(conn, settings):
        raise HTTPException(status_code=403, detail="Local server scanning is disabled in production.")

    existing = conn.execute("SELECT * FROM schema_scan_folders WHERE id = ?", (folder_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Saved scan folder not found")

    validated = _validate_schema_source_path(body.source_dir, settings, conn)
    now = utc_now_iso()
    make_default = 1 if body.is_default else int(existing["is_default"])
    if body.is_default:
        conn.execute("UPDATE schema_scan_folders SET is_default = 0 WHERE id != ?", (folder_id,))

    conn.execute(
        """
        UPDATE schema_scan_folders
        SET name = ?, source_dir = ?, include_unused = ?, include_orphans = ?, sync_sql = ?,
            sql_server = ?, sql_database = ?, sql_auth_mode = ?, sql_user = ?,
            is_default = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            body.name.strip(),
            str(validated),
            1 if body.include_unused else 0,
            1 if body.include_orphans else 0,
            1 if body.sync_sql else 0,
            body.sql_server.strip(),
            body.sql_database.strip(),
            body.sql_auth_mode,
            body.sql_user.strip(),
            make_default,
            now,
            folder_id,
        ),
    )
    row = conn.execute("SELECT * FROM schema_scan_folders WHERE id = ?", (folder_id,)).fetchone()
    # Gene - Dec 22, 2026: Capture structured Before/After diffs for saved scan folder (never SQL passwords)
    field_changes = compute_field_changes(
        {
            "name": existing["name"],
            "source_dir": existing["source_dir"],
            "include_unused": bool(existing["include_unused"]),
            "include_orphans": bool(existing["include_orphans"]),
            "sync_sql": bool(existing["sync_sql"]),
            "sql_server": existing["sql_server"],
            "sql_database": existing["sql_database"],
            "sql_auth_mode": existing["sql_auth_mode"],
            "sql_user": existing["sql_user"],
            "is_default": bool(existing["is_default"]),
        },
        {
            "name": body.name.strip(),
            "source_dir": str(validated),
            "include_unused": bool(body.include_unused),
            "include_orphans": bool(body.include_orphans),
            "sync_sql": bool(body.sync_sql),
            "sql_server": body.sql_server.strip(),
            "sql_database": body.sql_database.strip(),
            "sql_auth_mode": body.sql_auth_mode,
            "sql_user": body.sql_user.strip(),
            "is_default": bool(make_default),
        },
        fields=(
            "name",
            "source_dir",
            "include_unused",
            "include_orphans",
            "sync_sql",
            "sql_server",
            "sql_database",
            "sql_auth_mode",
            "sql_user",
            "is_default",
        ),
        labels={
            "source_dir": "Source Folder",
            "include_unused": "Include Unused",
            "include_orphans": "Include Orphans",
            "sync_sql": "Sync SQL",
            "sql_server": "SQL Server",
            "sql_database": "SQL Database",
            "sql_auth_mode": "SQL Auth Mode",
            "sql_user": "SQL User",
            "is_default": "Default",
        },
    )
    log_audit(
        conn,
        action="schema_map.folder_update",
        entity_type="schema_scan_folder",
        entity_id=str(folder_id),
        target_label=body.name.strip(),
        summary=format_changes_summary(f"Updated saved scan folder '{body.name.strip()}'", field_changes),
        user=user,
        request=request,
        details={"changes": field_changes},
    )
    return {"folder": _serialize_folder_row(row, settings, conn)}


@router.delete("/folders/{folder_id}")
def delete_schema_scan_folder(
    folder_id: int,
    request: Request,
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM schema_scan_folders WHERE id = ?", (folder_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Saved scan folder not found")

    was_default = bool(existing["is_default"])
    conn.execute("DELETE FROM schema_scan_folders WHERE id = ?", (folder_id,))
    if was_default:
        nxt = conn.execute("SELECT id FROM schema_scan_folders ORDER BY name ASC, id ASC LIMIT 1").fetchone()
        if nxt:
            conn.execute("UPDATE schema_scan_folders SET is_default = 1 WHERE id = ?", (nxt["id"],))

    log_audit(
        conn,
        action="schema_map.folder_delete",
        entity_type="schema_scan_folder",
        entity_id=str(folder_id),
        target_label=existing["name"],
        summary=f"Removed saved scan folder '{existing['name']}'",
        user=user,
        request=request,
    )
    return {"deleted": True, "id": folder_id}


# @router.post("/folders/{folder_id}/scan")
# def scan_saved_folder(
#     folder_id: int,
#     request: Request,
#     body: FolderScanTriggerRequest | None = None,
#     user=Depends(require_permission("schema_map.scan")),
#     conn=Depends(get_db),
# ):
# Gene - Dec, 25, 2026: support async_mode=true for saved folder rescans
@router.post("/folders/{folder_id}/scan")
def scan_saved_folder(
    folder_id: int,
    request: Request,
    body: FolderScanTriggerRequest | None = None,
    async_mode: bool = Query(default=False),
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    settings = get_settings()
    # Gene - Dec, 22, 2026: Vercel check removed
    # if settings.is_vercel:
    #     raise HTTPException(
    #         status_code=400,
    #         detail="Local Rust scanning is unavailable in serverless staging. Import a JSON snapshot instead.",
    #     )
    if not resolve_schema_scan_enabled(conn, settings):
        raise HTTPException(
            status_code=403,
            detail="Local server scanning is disabled in production. Import a JSON snapshot instead.",
        )

    folder_row = conn.execute("SELECT * FROM schema_scan_folders WHERE id = ?", (folder_id,)).fetchone()
    if not folder_row:
        raise HTTPException(status_code=404, detail="Saved scan folder not found")

    folder = dict(folder_row)
    validated_src = _validate_schema_source_path(folder["source_dir"], settings, conn)
    sql_password = body.sql_password if body else ""
    scanner_bin = resolve_schema_scanner_path(conn, settings)

    def _run_folder_work(work_conn, report_fn, audit_request):
        if report_fn:
            report_fn(15, "scanning", f"Scanning folder '{folder['name']}'...")
        payload = run_rust_scanner(
            source_dir=str(validated_src),
            include_unused=bool(folder["include_unused"]),
            include_orphans=bool(folder["include_orphans"]),
            scanner_bin=scanner_bin,
        )
        sql_meta = None
        sql_warning = ""
        if folder["sync_sql"]:
            if report_fn:
                report_fn(55, "syncing", f"Syncing SQL Server metadata from {folder['sql_server']}/{folder['sql_database']}...")
            try:
                sql_meta = fetch_sql_server_metadata(
                    server=folder["sql_server"],
                    database=folder["sql_database"],
                    auth_mode=folder["sql_auth_mode"],
                    sql_user=folder["sql_user"],
                    sql_password=sql_password,
                )
            except (ValueError, RuntimeError) as exc:
                sql_warning = str(exc)

        if report_fn:
            report_fn(80, "saving", "Saving schema snapshot to SQLite...")
        # Gene - Dec 30, 2026: Forward progress_callback so cleanup and digest phases update job progress cleanly
        result = ingest_scanner_payload(
            work_conn,
            payload,
            user_id=user["id"],
            sql_meta=sql_meta,
            replace_previous=True,
            progress_callback=report_fn,
        )
        now = utc_now_iso()
        work_conn.execute(
            """
            UPDATE schema_scan_folders
            SET last_scanned_at = ?, last_tables_count = ?, last_programs_count = ?,
                last_links_count = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                now,
                int(result["scan"].get("tables_count") or 0),
                int(result["scan"].get("programs_scanned") or 0),
                int(result["scan"].get("links_count") or 0),
                now,
                folder_id,
            ),
        )
        _save_setting(work_conn, "schema_source_dir", str(validated_src))
        _save_setting(work_conn, "schema_sql_server", folder["sql_server"])
        _save_setting(work_conn, "schema_sql_database", folder["sql_database"])

        updated_row = work_conn.execute("SELECT * FROM schema_scan_folders WHERE id = ?", (folder_id,)).fetchone()
        log_audit(
            work_conn,
            action="schema_map.folder_scan",
            entity_type="schema_scan_folder",
            entity_id=str(folder_id),
            target_label=folder["name"],
            summary=(
                f"Scanned folder '{folder['name']}' ({result['scan'].get('tables_count', 0)} tables, "
                f"{result['scan'].get('links_count', 0)} links, "
                f"{result['scan'].get('programs_scanned', 0)} programs, "
                f"{result['scan'].get('program_calls_count', 0)} program calls)"
                + (f" + SQL {folder['sql_server']}/{folder['sql_database']}" if sql_meta else "")
            ),
            user=user,
            request=audit_request,
            details={"sync_sql": bool(sql_meta), "sql_warning": sql_warning},
        )
        return {
            **result,
            "sql_warning": sql_warning,
            "folder": _serialize_folder_row(updated_row, settings, work_conn),
        }

    if async_mode:
        # Gene - Dec 26, 2026: Serialize concurrent async folder scans via exclusive_key
        try:
            job = submit_background_job(
                "schema_scan",
                f"Folder Scan: {folder['name']}",
                user["id"],
                lambda job_conn, report: _run_folder_work(job_conn, report, None),
                exclusive_key="schema_scan",
            )
        except JobConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        return JSONResponse({"job_id": job["id"], "status": job["status"], "job": job}, status_code=202)

    try:
        return _run_folder_work(conn, None, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# @router.post("/sync-sql")
# def sync_sql_metadata(
#     body: SqlSyncRequest,
#     request: Request,
#     user=Depends(require_permission("schema_map.scan")),
#     conn=Depends(get_db),
# ):
# Gene - Dec, 25, 2026: support async_mode=true for SQL Server metadata syncs
@router.post("/sync-sql")
def sync_sql_metadata(
    body: SqlSyncRequest,
    request: Request,
    async_mode: bool = Query(default=False),
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    settings = get_settings()
    # Gene - Dec, 22, 2026: Vercel check removed
    # if settings.is_vercel:
    #     raise HTTPException(
    #         status_code=400,
    #         detail="Direct SQL Server sync is unavailable in serverless staging. Import a JSON snapshot instead.",
    #     )
    if not resolve_schema_scan_enabled(conn, settings):
        raise HTTPException(
            status_code=403,
            detail="Direct SQL Server sync is disabled in production. Import a JSON snapshot instead.",
        )

    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=400, detail="Run an XML scan or import a snapshot before syncing SQL Server.")

    def _run_sql_work(work_conn, report_fn, audit_request):
        # Gene - Dec 26, 2026: Resolve latest scan inside worker so queued async syncs never target a superseded scan_id
        active_scan = _get_latest_scan(work_conn)
        if not active_scan:
            raise ValueError("Run an XML scan or import a snapshot before syncing SQL Server.")
        active_scan_id = int(active_scan["id"])
        if report_fn:
            report_fn(20, "syncing", f"Querying SQL metadata from {body.sql_server}/{body.sql_database}...")
        sql_meta = fetch_sql_server_metadata(
            server=body.sql_server,
            database=body.sql_database,
            auth_mode=body.sql_auth_mode,
            sql_user=body.sql_user,
            sql_password=body.sql_password,
        )
        if report_fn:
            report_fn(75, "saving", "Merging SQL tables, indexes, and foreign keys...")
        sql_summary = merge_sql_metadata_into_scan(work_conn, active_scan_id, sql_meta)
        # Gene - Dec, 25, 2026: record updated scan digest after SQL metadata merge
        save_scan_digest(work_conn, active_scan_id, label=f"SQL Sync: {body.sql_database}")
        _save_setting(work_conn, "schema_sql_server", body.sql_server)
        _save_setting(work_conn, "schema_sql_database", body.sql_database)

        log_audit(
            work_conn,
            action="schema_map.sql_sync",
            entity_type="schema_scan",
            entity_id=str(active_scan_id),
            target_label=f"{body.sql_server}/{body.sql_database}",
            summary=(
                f"Synced SQL metadata ({sql_summary['sql_tables']} tables, "
                f"{sql_summary['sql_indexes']} indexes, {sql_summary['sql_foreign_keys']} FKs)"
            ),
            user=user,
            request=audit_request,
        )
        updated_scan = _get_latest_scan(work_conn)
        return {"scan": updated_scan, "sql_sync": sql_summary}

    if async_mode:
        # Gene - Dec 26, 2026: Serialize concurrent async SQL sync jobs via exclusive_key
        try:
            job = submit_background_job(
                "schema_sql_sync",
                f"SQL Sync: {body.sql_server}/{body.sql_database}",
                user["id"],
                lambda job_conn, report: _run_sql_work(job_conn, report, None),
                exclusive_key="schema_sql_sync",
            )
        except JobConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc))
        return JSONResponse({"job_id": job["id"], "status": job["status"], "job": job}, status_code=202)

    try:
        return _run_sql_work(conn, None, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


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
        raise HTTPException(status_code=413, detail="Snapshot exceeds the 250 MB limit")
    # try:
    #     payload = json.loads(raw.decode("utf-8"))
    # except (UnicodeDecodeError, json.JSONDecodeError):
    #     raise HTTPException(status_code=400, detail="Invalid JSON snapshot file")
    # if not isinstance(payload, dict) or not isinstance(payload.get("tables"), list):
    #     raise HTTPException(status_code=400, detail="JSON snapshot must contain a 'tables' array")
    #
    # result = ingest_scanner_payload(conn, payload, user_id=user["id"], sql_meta=None, replace_previous=True)
    # Gene - Dec, 25, 2026: offload JSON decoding and SQLite ingest so large snapshots do not freeze the event loop
    def _parse_and_ingest(raw_bytes: bytes):
        parsed = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(parsed, dict) or not isinstance(parsed.get("tables"), list):
            raise ValueError("JSON snapshot must contain a 'tables' array")
        return ingest_scanner_payload(conn, parsed, user_id=user["id"], sql_meta=None, replace_previous=True)

    try:
        result = await run_in_threadpool(_parse_and_ingest, raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON snapshot file")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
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


# Gene - Dec, 25, 2026: compact scan history, side-by-side snapshot diffing, and table/column blast-radius impact endpoints
@router.get("/history")
def list_schema_history(
    limit: int = Query(default=10, ge=1, le=25),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    return {"items": list_scan_digests(conn, limit=limit)}


@router.get("/diff")
def diff_schema_digests(
    from_id: int = Query(..., ge=1),
    to_id: int = Query(..., ge=1),
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    left = load_scan_digest(conn, from_id)
    right = load_scan_digest(conn, to_id)
    if not left or not right:
        raise HTTPException(status_code=404, detail="One or both scan digests were not found")
    diff = compute_schema_diff(left[1], right[1])
    return {"from": left[0], "to": right[0], **diff}


@router.post("/diff-upload")
async def diff_active_against_upload(
    file: UploadFile = File(...),
    # Gene - Dec 26, 2026: Require schema_map.scan permission for 250 MB snapshot upload parsing
    user=Depends(require_permission("schema_map.scan")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No active schema scan available to compare against")
    raw = await file.read(MAX_IMPORT_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_IMPORT_SNAPSHOT_BYTES:
        raise HTTPException(status_code=413, detail="Snapshot exceeds the 250 MB limit")

    def _compute(raw_bytes: bytes):
        parsed = json.loads(raw_bytes.decode("utf-8"))
        if not isinstance(parsed, dict) or not isinstance(parsed.get("tables"), list):
            raise ValueError("JSON snapshot must contain a 'tables' array")
        base_digest = build_digest_from_payload(parsed, label=file.filename or "Uploaded Baseline")
        active_digest = build_digest_from_scan(conn, int(scan["id"]))
        return base_digest, active_digest, compute_schema_diff(base_digest, active_digest)

    try:
        base_digest, active_digest, diff = await run_in_threadpool(_compute, raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON snapshot file")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "from": base_digest["meta"],
        "to": active_digest["meta"],
        **diff,
    }


@router.get("/tables/{table_id}/impact")
def get_table_impact(
    table_id: int,
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available")
    try:
        return compute_table_impact(conn, int(scan["id"]), table_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/tables/{table_id}/columns/{column_id}/impact")
def get_column_impact(
    table_id: int,
    column_id: int,
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available")
    try:
        return compute_column_impact(conn, int(scan["id"]), table_id, column_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# Gene - Dec 30, 2026: SQL Index & Schema Health Advisor plus Table/Program cross-stack links
@router.get("/advisor")
def get_schema_advisor(
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available")
    return compute_schema_advisor(conn, int(scan["id"]))


@router.get("/tables/{table_id}/cross-links")
def get_table_cross_links(
    table_id: int,
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available")
    try:
        return resolve_table_cross_links(
            conn,
            int(scan["id"]),
            table_id,
            can_apis=has_menu(user, "api_catalog"),
            can_playbook=has_menu(user, "dev_playbook"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/programs/{program_id}/cross-links")
def get_program_cross_links(
    program_id: int,
    user=Depends(require_menu("schema_map")),
    conn=Depends(get_db),
):
    scan = _get_latest_scan(conn)
    if not scan:
        raise HTTPException(status_code=404, detail="No schema scan available")
    try:
        return resolve_program_cross_links(
            conn,
            int(scan["id"]),
            program_id,
            allowed_audiences=allowed_audiences_for_user(user),
            can_apis=has_menu(user, "api_catalog"),
            can_broker=has_menu(user, "broker_monitor"),
            can_edit_articles=has_permission(user, "articles.create_edit"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
