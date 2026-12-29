# Gene - Dec 19, 2026: Read-only SQL Server 2014+ metadata sync via sqlcmd and merge into schema_* tables
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
from typing import Any

from ..config import get_settings
from ..database import utc_now_iso

_SAFE_SERVER_RE = re.compile(r"^[A-Za-z0-9_.\-\\,:=()]+$")
_SAFE_DB_RE = re.compile(r"^[A-Za-z0-9_ \-]+$")
_DELIM = "|"


def find_sqlcmd_executable() -> str | None:
    """Locate sqlcmd on PATH or in standard SQL Server Client SDK directories."""
    on_path = shutil.which("sqlcmd") or shutil.which("SQLCMD")
    if on_path:
        return on_path
    candidates = [
        # Gene - Dec 26, 2026: Include ODBC 180 and modern go-sqlcmd install locations alongside legacy SDK paths
        Path(r"C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\180\Tools\Binn\SQLCMD.EXE"),
        Path(r"C:\Program Files\SqlCmd\sqlcmd.exe"),
        Path(r"C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\170\Tools\Binn\SQLCMD.EXE"),
        Path(r"C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\130\Tools\Binn\SQLCMD.EXE"),
        Path(r"C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\110\Tools\Binn\SQLCMD.EXE"),
        Path(r"C:\Program Files\Microsoft SQL Server\110\Tools\Binn\SQLCMD.EXE"),
        Path(r"C:\Program Files\Microsoft SQL Server\120\Tools\Binn\SQLCMD.EXE"),
    ]
    for c in candidates:
        if c.is_file():
            return str(c)
    return None


def _validate_target(server: str, database: str) -> tuple[str, str]:
    srv = (server or "").strip()
    db = (database or "").strip()
    if not srv or not _SAFE_SERVER_RE.match(srv) or srv.startswith("-"):
        raise ValueError("Invalid SQL Server host/instance name.")
    if not db or not _SAFE_DB_RE.match(db) or db.startswith("-"):
        raise ValueError("Invalid SQL Server database name.")
    return srv, db


def _run_sqlcmd_query(
    sqlcmd_exe: str,
    server: str,
    database: str,
    sql: str,
    auth_mode: str = "windows",
    sql_user: str = "",
    sql_password: str = "",
    # timeout_sec: int = 45,
    # Gene - Dec, 25, 2026: default to configurable myflo_schema_sql_timeout_sec instead of hardcoded 45s
    timeout_sec: int | None = None,
) -> list[list[str]]:
    """Run a read-only SQL query using sqlcmd and parse pipe-delimited rows."""
    effective_timeout = max(10, int(timeout_sec or get_settings().myflo_schema_sql_timeout_sec or 90))
    cmd = [
        sqlcmd_exe,
        "-S",
        server,
        "-d",
        database,
        "-b",
        "-h",
        "-1",
        "-W",
        "-s",
        _DELIM,
        "-Q",
        sql,
    ]
    env = os.environ.copy()
    if auth_mode == "sql":
        user = (sql_user or "").strip()
        if not user:
            raise ValueError("SQL Server username is required when using SQL Server login.")
        # Gene - Dec 19, 2026: Pass SQL password via SQLCMDPASSWORD env var (never CLI -P and never persisted)
        cmd.extend(["-U", user])
        env["SQLCMDPASSWORD"] = sql_password or ""
    else:
        cmd.append("-E")

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        # timeout=timeout_sec,
        timeout=effective_timeout,
        env=env,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        if len(detail) > 400:
            detail = detail[:400] + "..."
        raise RuntimeError(f"sqlcmd failed ({server} / {database}): {detail}")

    rows: list[list[str]] = []
    for raw_line in (proc.stdout or "").splitlines():
        line = raw_line.rstrip("\r\n")
        if not line or line.startswith("(") and line.endswith("rows affected)"):
            continue
        rows.append([part.strip() for part in line.split(_DELIM)])
    return rows


def fetch_sql_server_metadata(
    server: str,
    database: str,
    auth_mode: str = "windows",
    sql_user: str = "",
    sql_password: str = "",
) -> dict[str, Any]:
    """Extract tables, columns, indexes, PKs, unique constraints, and FKs from SQL Server 2014+."""
    srv, db = _validate_target(server, database)
    sqlcmd_exe = find_sqlcmd_executable()
    if not sqlcmd_exe:
        raise RuntimeError("sqlcmd executable was not found on this server.")

    # SQL Server 2014-compatible catalog queries (no STRING_AGG or FOR JSON)
    tables_sql = (
        "SET NOCOUNT ON; "
        "SELECT s.name, t.name, "
        "ISNULL((SELECT SUM(p.row_count) FROM sys.dm_db_partition_stats p "
        "WHERE p.object_id = t.object_id AND p.index_id IN (0, 1)), 0) "
        "FROM sys.tables t "
        "JOIN sys.schemas s ON t.schema_id = s.schema_id "
        "WHERE t.is_ms_shipped = 0 "
        "ORDER BY s.name, t.name;"
    )
    cols_sql = (
        "SET NOCOUNT ON; "
        "SELECT s.name, t.name, c.column_id, c.name, ty.name, "
        "c.max_length, c.precision, c.scale, c.is_nullable "
        "FROM sys.tables t "
        "JOIN sys.schemas s ON t.schema_id = s.schema_id "
        "JOIN sys.columns c ON t.object_id = c.object_id "
        "JOIN sys.types ty ON c.user_type_id = ty.user_type_id "
        "WHERE t.is_ms_shipped = 0 "
        "ORDER BY s.name, t.name, c.column_id;"
    )
    indexes_sql = (
        "SET NOCOUNT ON; "
        "SELECT s.name, t.name, i.name, i.type_desc, i.is_primary_key, "
        "i.is_unique, i.is_unique_constraint, c.name, ic.key_ordinal, "
        "ic.is_descending_key, ic.is_included_column, "
        "REPLACE(REPLACE(REPLACE(ISNULL(i.filter_definition, ''), '|', ' '), CHAR(13), ' '), CHAR(10), ' ') "
        "FROM sys.tables t "
        "JOIN sys.schemas s ON t.schema_id = s.schema_id "
        "JOIN sys.indexes i ON t.object_id = i.object_id "
        "JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id "
        "JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id "
        "WHERE t.is_ms_shipped = 0 AND i.index_id > 0 AND i.name IS NOT NULL "
        "ORDER BY s.name, t.name, i.name, ic.is_included_column, ic.key_ordinal;"
    )
    fks_sql = (
        "SET NOCOUNT ON; "
        "SELECT fk.name, ps.name, pt.name, pc.name, rs.name, rt.name, rc.name "
        "FROM sys.foreign_keys fk "
        "JOIN sys.foreign_key_columns fkc ON fk.object_id = fkc.constraint_object_id "
        "JOIN sys.tables pt ON fkc.parent_object_id = pt.object_id "
        "JOIN sys.schemas ps ON pt.schema_id = ps.schema_id "
        "JOIN sys.columns pc ON fkc.parent_object_id = pc.object_id AND fkc.parent_column_id = pc.column_id "
        "JOIN sys.tables rt ON fkc.referenced_object_id = rt.object_id "
        "JOIN sys.schemas rs ON rt.schema_id = rs.schema_id "
        "JOIN sys.columns rc ON fkc.referenced_object_id = rc.object_id AND fkc.referenced_column_id = rc.column_id "
        "ORDER BY fk.name, fkc.constraint_column_id;"
    )

    t_rows = _run_sqlcmd_query(sqlcmd_exe, srv, db, tables_sql, auth_mode, sql_user, sql_password)
    c_rows = _run_sqlcmd_query(sqlcmd_exe, srv, db, cols_sql, auth_mode, sql_user, sql_password)
    i_rows = _run_sqlcmd_query(sqlcmd_exe, srv, db, indexes_sql, auth_mode, sql_user, sql_password)
    fk_rows = _run_sqlcmd_query(sqlcmd_exe, srv, db, fks_sql, auth_mode, sql_user, sql_password)

    tables: list[dict[str, Any]] = []
    for r in t_rows:
        if len(r) < 3:
            continue
        try:
            row_count = int(r[2])
        except ValueError:
            row_count = 0
        tables.append({"schema": r[0], "name": r[1], "row_count": row_count})

    columns: list[dict[str, Any]] = []
    for r in c_rows:
        if len(r) < 9:
            continue
        sql_type = _format_sql_type(r[4], r[5], r[6], r[7])
        try:
            col_ord = int(r[2])
        except ValueError:
            col_ord = 0
        columns.append(
            {
                "schema": r[0],
                "table": r[1],
                "ordinal": col_ord,
                "name": r[3],
                "sql_data_type": sql_type,
                "nullable": r[8] == "1",
            }
        )

    idx_map: dict[tuple[str, str, str], dict[str, Any]] = {}
    for r in i_rows:
        if len(r) < 11:
            continue
        schema_name, table_name, idx_name, type_desc = r[0], r[1], r[2], r[3]
        is_pk = r[4] == "1"
        is_unique = r[5] == "1"
        is_uq_constraint = r[6] == "1"
        col_name = r[7]
        try:
            key_ord = int(r[8])
        except ValueError:
            key_ord = 0
        is_desc = r[9] == "1"
        is_inc = r[10] == "1"
        filter_def = r[11] if len(r) >= 12 else ""

        key = (schema_name.lower(), table_name.lower(), idx_name.lower())
        entry = idx_map.get(key)
        if entry is None:
            entry = {
                "schema": schema_name,
                "table": table_name,
                "name": idx_name,
                "index_type": type_desc,
                "is_primary": is_pk,
                "is_unique": is_unique,
                "is_unique_constraint": is_uq_constraint,
                "is_clustered": "CLUSTERED" in type_desc.upper() and "NONCLUSTERED" not in type_desc.upper(),
                "columns": [],
                "included_columns": [],
                "filter_definition": filter_def,
            }
            idx_map[key] = entry
        if is_inc:
            entry["included_columns"].append(col_name)
        else:
            entry["columns"].append(
                {
                    "name": col_name,
                    "db_column_name": col_name,
                    "ordinal": key_ord,
                    "order": "DESC" if is_desc else "ASC",
                }
            )

    fks: list[dict[str, Any]] = []
    for r in fk_rows:
        if len(r) < 7:
            continue
        fks.append(
            {
                "name": r[0],
                "from_schema": r[1],
                "from_table": r[2],
                "from_column": r[3],
                "to_schema": r[4],
                "to_table": r[5],
                "to_column": r[6],
            }
        )

    return {
        "server": srv,
        "database": db,
        "synced_at": utc_now_iso(),
        "tables": tables,
        "columns": columns,
        "indexes": list(idx_map.values()),
        "foreign_keys": fks,
    }


def _format_sql_type(type_name: str, max_length: str, precision: str, scale: str) -> str:
    t = (type_name or "").lower()
    try:
        ml = int(max_length)
        prec = int(precision)
        sc = int(scale)
    except ValueError:
        return type_name
    if t in ("nvarchar", "nchar"):
        return f"{t}(max)" if ml == -1 else f"{t}({ml // 2})"
    if t in ("varchar", "char", "varbinary", "binary"):
        return f"{t}(max)" if ml == -1 else f"{t}({ml})"
    if t in ("decimal", "numeric"):
        return f"{t}({prec},{sc})"
    return t


def _col_signature(cols: list[dict[str, Any]]) -> tuple[str, ...]:
    return tuple((c.get("db_column_name") or c.get("name") or "").lower() for c in cols if c.get("name") or c.get("db_column_name"))


def merge_sql_metadata_into_scan(
    conn: sqlite3.Connection,
    scan_id: int,
    sql_meta: dict[str, Any],
) -> dict[str, Any]:
    """Reconcile SQL Server tables, columns, indexes, PKs, and FKs into an existing scan_id."""
    server = str(sql_meta.get("server") or "")
    database = str(sql_meta.get("database") or "")
    synced_at = str(sql_meta.get("synced_at") or utc_now_iso())

    # Reset previous SQL-only artifacts for idempotent re-syncs
    conn.execute("DELETE FROM schema_indexes WHERE scan_id = ? AND source = 'sql_only'", (scan_id,))
    conn.execute("DELETE FROM schema_links WHERE scan_id = ? AND link_origin = 'sql_fk'", (scan_id,))
    conn.execute(
        "UPDATE schema_links SET link_origin = 'unipaas', fk_name = '' WHERE scan_id = ? AND link_origin = 'both'",
        (scan_id,),
    )
    conn.execute(
        "UPDATE schema_indexes SET source = 'xml_only', index_type = '', is_unique_constraint = 0, included_columns_json = '[]', filter_definition = '' WHERE scan_id = ? AND source = 'both'",
        (scan_id,),
    )
    conn.execute("DELETE FROM schema_tables WHERE scan_id = ? AND in_xml = 0", (scan_id,))
    # Gene - Dec 26, 2026: Purge SQL-only columns from XML tables too so dropped SQL columns do not persist across re-syncs
    conn.execute(
        "DELETE FROM schema_columns WHERE scan_id = ? AND xml_col_id IS NULL AND COALESCE(data_type, '') = ''",
        (scan_id,),
    )
    conn.execute(
        "UPDATE schema_tables SET in_sql = 0, sql_schema = '', sql_row_count = NULL, sql_index_count = 0 WHERE scan_id = ?",
        (scan_id,),
    )
    conn.execute(
        "UPDATE schema_columns SET sql_data_type = '', is_pk_sql = 0, is_fk_sql = 0 WHERE scan_id = ?",
        (scan_id,),
    )

    # Gene - Dec 19, 2026: Index XML tables with deterministic scoring so canonical MyFlo tables beat ReadOnly/AsOf aliases
    table_rows = conn.execute(
        "SELECT id, name, physical_name, data_source, program_usage_count, column_count FROM schema_tables WHERE scan_id = ?",
        (scan_id,),
    ).fetchall()
    table_by_phys: dict[str, tuple[tuple[int, int, int, int, int], int]] = {}
    table_by_name: dict[str, tuple[tuple[int, int, int, int, int], int]] = {}
    for r in table_rows:
        p_low = (r["physical_name"] or "").lower()
        n_low = (r["name"] or "").lower()
        is_myflo = 1 if (r["data_source"] or "").lower() == "myflo" else 0
        is_exact_canonical = 1 if (p_low and n_low == p_low) else 0
        score = (
            is_myflo,
            is_exact_canonical,
            int(r["program_usage_count"] or 0),
            int(r["column_count"] or 0),
            -int(r["id"]),
        )
        if p_low and (p_low not in table_by_phys or score > table_by_phys[p_low][0]):
            table_by_phys[p_low] = (score, r["id"])
        if n_low and (n_low not in table_by_name or score > table_by_name[n_low][0]):
            table_by_name[n_low] = (score, r["id"])

    # Match or insert SQL tables
    sql_table_id_map: dict[tuple[str, str], int] = {}
    for st in sql_meta.get("tables", []):
        s_schema = st["schema"]
        s_name = st["name"]
        row_cnt = st.get("row_count")
        low = s_name.lower()
        match_phys = table_by_phys.get(low)
        match_name = table_by_name.get(low)
        tid = match_phys[1] if match_phys else (match_name[1] if match_name else None)
        if tid is None:
            cur = conn.execute(
                """
                INSERT INTO schema_tables (
                    scan_id, xml_id, name, physical_name, data_source, folder_name,
                    object_type, comment, sql_schema, in_xml, in_sql, sql_row_count
                ) VALUES (?, NULL, ?, ?, 'SQL Server', '(SQL Only)', 'T', '', ?, 0, 1, ?)
                """,
                (scan_id, s_name, s_name, s_schema, row_cnt),
            )
            tid = int(cur.lastrowid)
            new_score = (1, 1, 0, 0, -tid)
            table_by_phys[low] = (new_score, tid)
            table_by_name[low] = (new_score, tid)
        else:
            conn.execute(
                "UPDATE schema_tables SET in_sql = 1, sql_schema = ?, sql_row_count = ? WHERE id = ?",
                (s_schema, row_cnt, tid),
            )
        sql_table_id_map[(s_schema.lower(), low)] = tid

    # Load existing columns for matched tables
    col_rows = conn.execute(
        "SELECT id, table_id, name, db_column_name, ordinal FROM schema_columns WHERE scan_id = ?",
        (scan_id,),
    ).fetchall()
    col_map: dict[tuple[int, str], int] = {}
    max_ord: dict[int, int] = {}
    for cr in col_rows:
        tid = cr["table_id"]
        max_ord[tid] = max(max_ord.get(tid, 0), int(cr["ordinal"] or 0))
        if cr["db_column_name"]:
            col_map[(tid, cr["db_column_name"].lower())] = cr["id"]
        if cr["name"]:
            col_map.setdefault((tid, cr["name"].lower()), cr["id"])

    for sc in sql_meta.get("columns", []):
        tid = sql_table_id_map.get((sc["schema"].lower(), sc["table"].lower()))
        if tid is None:
            continue
        ckey = (tid, sc["name"].lower())
        cid = col_map.get(ckey)
        if cid is None:
            next_ord = max_ord.get(tid, 0) + 1
            max_ord[tid] = next_ord
            cur = conn.execute(
                """
                INSERT INTO schema_columns (
                    scan_id, table_id, xml_col_id, ordinal, name, db_column_name,
                    data_type, sql_data_type, nullable
                ) VALUES (?, ?, NULL, ?, ?, ?, '', ?, ?)
                """,
                (scan_id, tid, sc.get("ordinal") or next_ord, sc["name"], sc["name"], sc["sql_data_type"], 1 if sc["nullable"] else 0),
            )
            col_map[ckey] = int(cur.lastrowid)
        else:
            conn.execute(
                "UPDATE schema_columns SET sql_data_type = ? WHERE id = ?",
                (sc["sql_data_type"], cid),
            )

    # Reconcile indexes
    xml_idx_rows = conn.execute(
        "SELECT id, table_id, name, physical_name, is_primary, is_unique, is_clustered, columns_json FROM schema_indexes WHERE scan_id = ?",
        (scan_id,),
    ).fetchall()
    idx_by_name: dict[tuple[int, str], dict[str, Any]] = {}
    idx_by_sig: dict[tuple[int, tuple[str, ...]], dict[str, Any]] = {}
    for ir in xml_idx_rows:
        info = dict(ir)
        try:
            parsed_cols = json.loads(ir["columns_json"] or "[]")
        except json.JSONDecodeError:
            parsed_cols = []
        sig = _col_signature(parsed_cols)
        if ir["physical_name"]:
            idx_by_name[(ir["table_id"], ir["physical_name"].lower())] = info
        if ir["name"]:
            idx_by_name.setdefault((ir["table_id"], ir["name"].lower()), info)
        if sig:
            idx_by_sig.setdefault((ir["table_id"], sig), info)

    matched_xml_ids: set[int] = set()
    for si in sql_meta.get("indexes", []):
        tid = sql_table_id_map.get((si["schema"].lower(), si["table"].lower()))
        if tid is None:
            continue
        sig = _col_signature(si["columns"])
        match = idx_by_name.get((tid, si["name"].lower()))
        if match is None and sig:
            cand = idx_by_sig.get((tid, sig))
            if cand and cand["id"] not in matched_xml_ids:
                match = cand

        cols_json = json.dumps(si["columns"])
        inc_json = json.dumps(si["included_columns"])
        if match is not None and match["id"] not in matched_xml_ids:
            matched_xml_ids.add(match["id"])
            conn.execute(
                """
                UPDATE schema_indexes
                SET source = 'both',
                    index_type = ?,
                    is_primary = ?,
                    is_unique = ?,
                    is_unique_constraint = ?,
                    is_clustered = ?,
                    columns_json = ?,
                    included_columns_json = ?,
                    filter_definition = ?
                WHERE id = ?
                """,
                (
                    si["index_type"],
                    1 if (si["is_primary"] or match["is_primary"]) else 0,
                    1 if (si["is_unique"] or match["is_unique"]) else 0,
                    1 if si["is_unique_constraint"] else 0,
                    1 if si["is_clustered"] else 0,
                    cols_json,
                    inc_json,
                    si.get("filter_definition") or "",
                    match["id"],
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO schema_indexes (
                    scan_id, table_id, xml_index_id, name, physical_name, source,
                    index_type, is_primary, is_position_index, is_unique,
                    is_unique_constraint, is_clustered, columns_json,
                    included_columns_json, filter_definition
                ) VALUES (?, ?, NULL, ?, ?, 'sql_only', ?, ?, 0, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scan_id,
                    tid,
                    si["name"],
                    si["name"],
                    si["index_type"],
                    1 if si["is_primary"] else 0,
                    1 if si["is_unique"] else 0,
                    1 if si["is_unique_constraint"] else 0,
                    1 if si["is_clustered"] else 0,
                    cols_json,
                    inc_json,
                    si.get("filter_definition") or "",
                ),
            )

        if si["is_primary"]:
            for c in si["columns"]:
                cid = col_map.get((tid, c["name"].lower()))
                if cid is not None:
                    conn.execute("UPDATE schema_columns SET is_pk_sql = 1 WHERE id = ?", (cid,))

    # Merge SQL Foreign Keys into schema_links
    existing_links = conn.execute(
        "SELECT id, from_table_id, from_col_name, to_table_id, to_col_name FROM schema_links WHERE scan_id = ?",
        (scan_id,),
    ).fetchall()
    link_map = {
        (lr["from_table_id"], lr["from_col_name"].lower(), lr["to_table_id"], lr["to_col_name"].lower()): lr["id"]
        for lr in existing_links
    }
    for fk in sql_meta.get("foreign_keys", []):
        ftid = sql_table_id_map.get((fk["from_schema"].lower(), fk["from_table"].lower()))
        ttid = sql_table_id_map.get((fk["to_schema"].lower(), fk["to_table"].lower()))
        if ftid is None or ttid is None:
            continue
        fcid = col_map.get((ftid, fk["from_column"].lower()))
        if fcid is not None:
            conn.execute("UPDATE schema_columns SET is_fk_sql = 1 WHERE id = ?", (fcid,))
        lkey = (ftid, fk["from_column"].lower(), ttid, fk["to_column"].lower())
        existing_id = link_map.get(lkey)
        if existing_id is not None:
            conn.execute(
                "UPDATE schema_links SET link_origin = 'both', fk_name = ?, confidence = 'high', is_target_pk = 1 WHERE id = ?",
                (fk["name"], existing_id),
            )
        else:
            cur = conn.execute(
                """
                INSERT INTO schema_links (
                    scan_id, from_table_id, from_col_name, from_col_xml_id,
                    to_table_id, to_col_name, to_col_xml_id, link_origin, fk_name,
                    via_kinds_json, link_modes_json, exact_count, range_count,
                    program_count, occurrence_count, is_target_pk, confidence
                ) VALUES (?, ?, ?, NULL, ?, ?, NULL, 'sql_fk', ?, '["sql_fk"]', '[]', 0, 0, 0, 0, 1, 'high')
                """,
                (scan_id, ftid, fk["from_column"], ttid, fk["to_column"], fk["name"]),
            )
            link_map[lkey] = int(cur.lastrowid)

    recompute_scan_counters(conn, scan_id)
    conn.execute(
        "UPDATE schema_scans SET sql_server = ?, sql_database = ?, sql_synced_at = ? WHERE id = ?",
        (server, database, synced_at, scan_id),
    )
    return {
        "sql_tables": len(sql_meta.get("tables", [])),
        "sql_indexes": len(sql_meta.get("indexes", [])),
        "sql_foreign_keys": len(sql_meta.get("foreign_keys", [])),
        "server": server,
        "database": database,
        "synced_at": synced_at,
    }


def recompute_scan_counters(
    conn: sqlite3.Connection,
    scan_id: int,
    *,
    include_details: bool = True,
) -> None:
    """Recompute cached per-table and scan-level counts after XML ingest or SQL sync."""
    # Gene - Dec 30, 2026: Replace 6 unindexed correlated subqueries with scan-scoped GROUP BY maps (140x+ faster)
    table_ids = [
        int(r["id"])
        for r in conn.execute("SELECT id FROM schema_tables WHERE scan_id = ?", (scan_id,)).fetchall()
    ]
    if table_ids:
        col_counts = {
            int(r["table_id"]): int(r["cnt"])
            for r in conn.execute(
                "SELECT table_id, COUNT(*) AS cnt FROM schema_columns WHERE scan_id = ? GROUP BY table_id",
                (scan_id,),
            ).fetchall()
        }
        idx_counts = {
            int(r["table_id"]): int(r["cnt"])
            for r in conn.execute(
                "SELECT table_id, COUNT(*) AS cnt FROM schema_indexes WHERE scan_id = ? GROUP BY table_id",
                (scan_id,),
            ).fetchall()
        }
        sql_idx_counts = {
            int(r["table_id"]): int(r["cnt"])
            for r in conn.execute(
                "SELECT table_id, COUNT(*) AS cnt FROM schema_indexes WHERE scan_id = ? AND source IN ('sql_only','both') GROUP BY table_id",
                (scan_id,),
            ).fetchall()
        }
        out_link_counts = {
            int(r["from_table_id"]): int(r["cnt"])
            for r in conn.execute(
                "SELECT from_table_id, COUNT(*) AS cnt FROM schema_links WHERE scan_id = ? GROUP BY from_table_id",
                (scan_id,),
            ).fetchall()
        }
        in_link_counts = {
            int(r["to_table_id"]): int(r["cnt"])
            for r in conn.execute(
                "SELECT to_table_id, COUNT(*) AS cnt FROM schema_links WHERE scan_id = ? GROUP BY to_table_id",
                (scan_id,),
            ).fetchall()
        }
        prog_usage_counts = {
            int(r["table_id"]): int(r["cnt"])
            for r in conn.execute(
                "SELECT table_id, COUNT(DISTINCT program_id) AS cnt FROM schema_table_usages WHERE scan_id = ? GROUP BY table_id",
                (scan_id,),
            ).fetchall()
        }
        conn.executemany(
            """
            UPDATE schema_tables
            SET column_count = ?, index_count = ?, sql_index_count = ?,
                outgoing_link_count = ?, incoming_link_count = ?, program_usage_count = ?
            WHERE id = ?
            """,
            [
                (
                    col_counts.get(tid, 0),
                    idx_counts.get(tid, 0),
                    sql_idx_counts.get(tid, 0),
                    out_link_counts.get(tid, 0),
                    in_link_counts.get(tid, 0),
                    prog_usage_counts.get(tid, 0),
                    tid,
                )
                for tid in table_ids
            ],
        )
    if not include_details:
        return
    # Build pk_columns_json per table (prefer SQL PK if present, else XML PK)
    pk_rows = conn.execute(
        """
        SELECT table_id, source, columns_json
        FROM schema_indexes
        WHERE scan_id = ? AND is_primary = 1
        ORDER BY CASE WHEN source IN ('both','sql_only') THEN 0 ELSE 1 END, id ASC
        """,
        (scan_id,),
    ).fetchall()
    pk_by_table: dict[int, list[str]] = {}
    for pr in pk_rows:
        tid = pr["table_id"]
        if tid in pk_by_table:
            continue
        try:
            cols = json.loads(pr["columns_json"] or "[]")
        except json.JSONDecodeError:
            cols = []
        names = [c.get("name") or c.get("db_column_name") for c in cols if c.get("name") or c.get("db_column_name")]
        if names:
            pk_by_table[tid] = names

    conn.execute("UPDATE schema_tables SET pk_columns_json = '[]' WHERE scan_id = ?", (scan_id,))
    conn.executemany(
        "UPDATE schema_tables SET pk_columns_json = ? WHERE id = ?",
        [(json.dumps(names), tid) for tid, names in pk_by_table.items()],
    )

    # counts = conn.execute(
    #     """
    #     SELECT
    #         (SELECT COUNT(*) FROM schema_tables WHERE scan_id = ?) AS tables_count,
    #         (SELECT COUNT(*) FROM schema_columns WHERE scan_id = ?) AS columns_count,
    #         (SELECT COUNT(*) FROM schema_indexes WHERE scan_id = ?) AS indexes_count,
    #         (SELECT COUNT(*) FROM schema_indexes WHERE scan_id = ? AND source IN ('sql_only','both')) AS sql_indexes_count,
    #         (SELECT COUNT(*) FROM schema_tables WHERE scan_id = ? AND pk_columns_json != '[]') AS pk_tables_count,
    #         (SELECT COUNT(*) FROM schema_links WHERE scan_id = ? AND link_origin IN ('sql_fk','both')) AS sql_fk_count,
    #         (SELECT COUNT(*) FROM schema_links WHERE scan_id = ?) AS links_count,
    #         (SELECT COUNT(*) FROM schema_link_usages WHERE scan_id = ?) AS link_usages_count,
    #         (SELECT COUNT(*) FROM schema_table_usages WHERE scan_id = ?) AS table_usages_count,
    #         (SELECT COUNT(*) FROM schema_program_calls WHERE scan_id = ?) AS program_calls_count
    #     """,
    #     (scan_id,) * 10,
    # ).fetchone()
    # conn.execute(
    #     """
    #     UPDATE schema_scans
    #     SET tables_count = ?, columns_count = ?, indexes_count = ?, sql_indexes_count = ?,
    #         pk_tables_count = ?, sql_fk_count = ?, links_count = ?,
    #         link_usages_count = ?, table_usages_count = ?, program_calls_count = ?
    #     WHERE id = ?
    #     """,
    #     (
    #         counts["tables_count"],
    #         counts["columns_count"],
    #         counts["indexes_count"],
    #         counts["sql_indexes_count"],
    #         counts["pk_tables_count"],
    #         counts["sql_fk_count"],
    #         counts["links_count"],
    #         counts["link_usages_count"],
    #         counts["table_usages_count"],
    #         counts["program_calls_count"],
    #         scan_id,
    #     ),
    # )
    # Gene - Dec, 19, 2026: include sql_tasks_count in scan-level counters
    # Gene - Dec 22, 2026: include column_usages_count in scan-level counters
    counts = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM schema_tables WHERE scan_id = ?) AS tables_count,
            (SELECT COUNT(*) FROM schema_columns WHERE scan_id = ?) AS columns_count,
            (SELECT COUNT(*) FROM schema_indexes WHERE scan_id = ?) AS indexes_count,
            (SELECT COUNT(*) FROM schema_indexes WHERE scan_id = ? AND source IN ('sql_only','both')) AS sql_indexes_count,
            (SELECT COUNT(*) FROM schema_tables WHERE scan_id = ? AND pk_columns_json != '[]') AS pk_tables_count,
            (SELECT COUNT(*) FROM schema_links WHERE scan_id = ? AND link_origin IN ('sql_fk','both')) AS sql_fk_count,
            (SELECT COUNT(*) FROM schema_links WHERE scan_id = ?) AS links_count,
            (SELECT COUNT(*) FROM schema_link_usages WHERE scan_id = ?) AS link_usages_count,
            (SELECT COUNT(*) FROM schema_table_usages WHERE scan_id = ?) AS table_usages_count,
            (SELECT COUNT(*) FROM schema_program_calls WHERE scan_id = ?) AS program_calls_count,
            (SELECT COUNT(*) FROM schema_program_tasks WHERE scan_id = ? AND has_data_source = 1) AS sql_tasks_count,
            (SELECT COUNT(*) FROM schema_column_usages WHERE scan_id = ?) AS column_usages_count
        """,
        (scan_id,) * 12,
    ).fetchone()
    conn.execute(
        """
        UPDATE schema_scans
        SET tables_count = ?, columns_count = ?, indexes_count = ?, sql_indexes_count = ?,
            pk_tables_count = ?, sql_fk_count = ?, links_count = ?,
            link_usages_count = ?, table_usages_count = ?, program_calls_count = ?,
            sql_tasks_count = ?, column_usages_count = ?
        WHERE id = ?
        """,
        (
            counts["tables_count"],
            counts["columns_count"],
            counts["indexes_count"],
            counts["sql_indexes_count"],
            counts["pk_tables_count"],
            counts["sql_fk_count"],
            counts["links_count"],
            counts["link_usages_count"],
            counts["table_usages_count"],
            counts["program_calls_count"],
            counts["sql_tasks_count"],
            counts["column_usages_count"],
            scan_id,
        ),
    )

    recompute_column_counters(conn, scan_id, has_full_col_usages=counts["column_usages_count"] > 0)

    # Gene - Dec 19, 2026: Batch-recompute per-program table, link, and call counts via GROUP BY maps
    tbl_counts = {
        int(r["program_id"]): int(r["cnt"])
        for r in conn.execute(
            "SELECT program_id, COUNT(DISTINCT table_id) AS cnt FROM schema_table_usages WHERE scan_id = ? GROUP BY program_id",
            (scan_id,),
        ).fetchall()
    }
    lnk_counts = {
        int(r["program_id"]): int(r["cnt"])
        for r in conn.execute(
            "SELECT program_id, COUNT(DISTINCT link_id) AS cnt FROM schema_link_usages WHERE scan_id = ? GROUP BY program_id",
            (scan_id,),
        ).fetchall()
    }
    out_call_counts = {
        int(r["from_program_id"]): int(r["cnt"])
        for r in conn.execute(
            "SELECT from_program_id, COUNT(DISTINCT to_program_id) AS cnt FROM schema_program_calls WHERE scan_id = ? GROUP BY from_program_id",
            (scan_id,),
        ).fetchall()
    }
    in_call_counts = {
        int(r["to_program_id"]): int(r["cnt"])
        for r in conn.execute(
            "SELECT to_program_id, COUNT(DISTINCT from_program_id) AS cnt FROM schema_program_calls WHERE scan_id = ? GROUP BY to_program_id",
            (scan_id,),
        ).fetchall()
    }
    # Gene - Dec, 19, 2026: count SQL-backed tasks per program
    sql_task_counts = {
        int(r["program_id"]): int(r["cnt"])
        for r in conn.execute(
            "SELECT program_id, COUNT(*) AS cnt FROM schema_program_tasks WHERE scan_id = ? AND has_data_source = 1 GROUP BY program_id",
            (scan_id,),
        ).fetchall()
    }
    prog_ids = [
        int(r["program_id"])
        for r in conn.execute("SELECT program_id FROM schema_programs WHERE scan_id = ?", (scan_id,)).fetchall()
    ]
    if prog_ids:
        # conn.executemany(
        #     """
        #     UPDATE schema_programs
        #     SET table_count = ?, link_count = ?, outgoing_call_count = ?, incoming_call_count = ?
        #     WHERE scan_id = ? AND program_id = ?
        #     """,
        #     [
        #         (
        #             tbl_counts.get(pid, 0),
        #             lnk_counts.get(pid, 0),
        #             out_call_counts.get(pid, 0),
        #             in_call_counts.get(pid, 0),
        #             scan_id,
        #             pid,
        #         )
        #         for pid in prog_ids
        #     ],
        # )
        conn.executemany(
            """
            UPDATE schema_programs
            SET table_count = ?, link_count = ?, outgoing_call_count = ?, incoming_call_count = ?,
                sql_task_count = ?
            WHERE scan_id = ? AND program_id = ?
            """,
            [
                (
                    tbl_counts.get(pid, 0),
                    lnk_counts.get(pid, 0),
                    out_call_counts.get(pid, 0),
                    in_call_counts.get(pid, 0),
                    sql_task_counts.get(pid, 0),
                    scan_id,
                    pid,
                )
                for pid in prog_ids
            ],
        )


# Gene - Dec 22, 2026: Batch-recompute cached per-column link and program counts without correlated subqueries
def recompute_column_counters(
    conn: sqlite3.Connection,
    scan_id: int,
    has_full_col_usages: bool | None = None,
) -> None:
    cols = conn.execute(
        "SELECT id, table_id, name, db_column_name FROM schema_columns WHERE scan_id = ?",
        (scan_id,),
    ).fetchall()
    if not cols:
        return

    if has_full_col_usages is None:
        has_full_col_usages = (
            conn.execute(
                "SELECT 1 FROM schema_column_usages WHERE scan_id = ? LIMIT 1",
                (scan_id,),
            ).fetchone()
            is not None
        )

    out_links_by_key: dict[tuple[int, str], set[int]] = {}
    in_links_by_key: dict[tuple[int, str], set[int]] = {}
    for lr in conn.execute(
        "SELECT id, from_table_id, from_col_name, to_table_id, to_col_name FROM schema_links WHERE scan_id = ?",
        (scan_id,),
    ).fetchall():
        lid = int(lr["id"])
        fkey = (int(lr["from_table_id"]), str(lr["from_col_name"] or "").lower())
        tkey = (int(lr["to_table_id"]), str(lr["to_col_name"] or "").lower())
        out_links_by_key.setdefault(fkey, set()).add(lid)
        in_links_by_key.setdefault(tkey, set()).add(lid)

    progs_by_col_id: dict[int, set[int]] = {}
    write_progs_by_col_id: dict[int, set[int]] = {}
    progs_by_key: dict[tuple[int, str], set[int]] = {}
    write_progs_by_key: dict[tuple[int, str], set[int]] = {}

    if has_full_col_usages:
        for ur in conn.execute(
            "SELECT table_id, column_id, col_name, program_id, access_mode FROM schema_column_usages WHERE scan_id = ?",
            (scan_id,),
        ).fetchall():
            pid = int(ur["program_id"])
            is_write = ur["access_mode"] == "W"
            cid = ur["column_id"]
            if cid is not None:
                cid_int = int(cid)
                progs_by_col_id.setdefault(cid_int, set()).add(pid)
                if is_write:
                    write_progs_by_col_id.setdefault(cid_int, set()).add(pid)
            else:
                k = (int(ur["table_id"]), str(ur["col_name"] or "").lower())
                progs_by_key.setdefault(k, set()).add(pid)
                if is_write:
                    write_progs_by_key.setdefault(k, set()).add(pid)
    else:
        for lur in conn.execute(
            """
            SELECT l.from_table_id, l.from_col_name, l.to_table_id, l.to_col_name,
                   lu.program_id, lu.via
            FROM schema_link_usages lu
            JOIN schema_links l ON l.id = lu.link_id
            WHERE l.scan_id = ?
            """,
            (scan_id,),
        ).fetchall():
            pid = int(lur["program_id"])
            is_write = lur["via"] == "link_write_init"
            fkey = (int(lur["from_table_id"]), str(lur["from_col_name"] or "").lower())
            tkey = (int(lur["to_table_id"]), str(lur["to_col_name"] or "").lower())
            progs_by_key.setdefault(fkey, set()).add(pid)
            progs_by_key.setdefault(tkey, set()).add(pid)
            if is_write:
                write_progs_by_key.setdefault(fkey, set()).add(pid)
                write_progs_by_key.setdefault(tkey, set()).add(pid)

    updates = []
    for c in cols:
        cid = int(c["id"])
        tid = int(c["table_id"])
        match_names = {
            n for n in (str(c["name"] or "").lower(), str(c["db_column_name"] or "").lower()) if n
        }
        out_set: set[int] = set()
        in_set: set[int] = set()
        prog_set: set[int] = set(progs_by_col_id.get(cid, ()))
        write_set: set[int] = set(write_progs_by_col_id.get(cid, ()))
        for nm in match_names:
            k = (tid, nm)
            if k in out_links_by_key:
                out_set.update(out_links_by_key[k])
            if k in in_links_by_key:
                in_set.update(in_links_by_key[k])
            if k in progs_by_key:
                prog_set.update(progs_by_key[k])
            if k in write_progs_by_key:
                write_set.update(write_progs_by_key[k])
        updates.append((len(out_set), len(in_set), len(prog_set), len(write_set), cid))

    conn.executemany(
        """
        UPDATE schema_columns
        SET outgoing_link_count = ?, incoming_link_count = ?,
            program_usage_count = ?, write_program_count = ?
        WHERE id = ?
        """,
        updates,
    )
