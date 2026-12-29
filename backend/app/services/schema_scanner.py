# Gene - Dec 19, 2026: Service wrapper for the native Rust uniPaaS XML scanner and SQLite snapshot ingest/export
from __future__ import annotations

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
from typing import Any, Callable

from ..config import get_settings
from ..database import utc_now_iso
# Gene - Dec, 25, 2026: persist compact structural digest after each scan ingest for side-by-side diffing
from .schema_diff import save_scan_digest
from .schema_sql_sync import merge_sql_metadata_into_scan, recompute_scan_counters


def run_rust_scanner(
    source_dir: str,
    include_unused: bool = False,
    include_orphans: bool = False,
    # Gene - Dec 21, 2026: raise default timeout to 300s for large repos with full SQL generation
    timeout_sec: int = 300,
    # Gene - Dec 21, 2026: allow DB-overridden scanner executable path for Super Admin config
    scanner_bin: Path | None = None,
) -> dict[str, Any]:
    """Execute the compiled Rust unipaas-scanner binary and return the parsed JSON payload."""
    settings = get_settings()
    scanner_bin = scanner_bin or settings.schema_scanner_path
    if not scanner_bin.is_file():
        raise RuntimeError(
            f"Rust scanner binary not found at {scanner_bin}. Build it with 'cargo build --release' in tools/unipaas-scanner."
        )
    src_path = Path(source_dir).expanduser().resolve()
    if not src_path.is_dir():
        raise ValueError(f"Source directory does not exist: {src_path}")
    if not (src_path / "DataSources.xml").is_file():
        raise ValueError(f"DataSources.xml was not found in: {src_path}")

    settings.ensure_directories()
    fd, tmp_name = tempfile.mkstemp(prefix="unipaas_scan_", suffix=".json", dir=str(settings.data_dir))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        cmd = [
            str(scanner_bin),
            "--source",
            str(src_path),
            "--output",
            str(tmp_path),
        ]
        if include_unused:
            cmd.append("--include-unused")
        if include_orphans:
            cmd.append("--include-orphans")
        # Gene - Dec, 25, 2026: forward optional --jobs worker cap when configured
        if int(settings.myflo_schema_scanner_jobs or 0) > 0:
            cmd.extend(["--jobs", str(int(settings.myflo_schema_scanner_jobs))])

        # Gene - Dec 30, 2026: Run native scanner at below-normal priority on Windows so Rayon threads never starve live web requests
        run_kwargs: dict[str, Any] = {}
        if os.name == "nt":
            below_normal = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
            if below_normal:
                run_kwargs["creationflags"] = below_normal

        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
            **run_kwargs,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()
            raise RuntimeError(f"unipaas-scanner failed (exit {proc.returncode}): {err}")

        return json.loads(tmp_path.read_text(encoding="utf-8"))
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass


# Gene - Dec 30, 2026: Delete superseded scans bottom-up per table with short commits so SQLite WAL locks stay sub-second
_SUPERSEDED_SCAN_DELETE_TABLES: tuple[str, ...] = (
    "schema_column_usages",
    "schema_link_usages",
    "schema_table_usages",
    "schema_program_tasks",
    "schema_program_calls",
    "schema_programs",
    "schema_links",
    "schema_indexes",
    "schema_columns",
    "schema_tables",
)


def _delete_superseded_scans(
    conn: sqlite3.Connection,
    keep_scan_id: int,
    *,
    commit_each: bool = True,
) -> None:
    """Remove all rows from older scans in leaf-to-parent order, committing between tables to keep write locks brief."""
    old_ids = [
        int(r["id"])
        for r in conn.execute("SELECT id FROM schema_scans WHERE id != ?", (keep_scan_id,)).fetchall()
    ]
    if not old_ids:
        return
    ph = ",".join("?" for _ in old_ids)
    for tbl in _SUPERSEDED_SCAN_DELETE_TABLES:
        conn.execute(f"DELETE FROM {tbl} WHERE scan_id IN ({ph})", old_ids)
        if commit_each and conn.in_transaction:
            conn.commit()
    conn.execute(f"DELETE FROM schema_scans WHERE id IN ({ph})", old_ids)
    if commit_each and conn.in_transaction:
        conn.commit()


def ingest_scanner_payload(
    conn: sqlite3.Connection,
    payload: dict[str, Any],
    user_id: int | None = None,
    sql_meta: dict[str, Any] | None = None,
    replace_previous: bool = True,
    progress_callback: Callable[[int, str, str], None] | None = None,
) -> dict[str, Any]:
    """Persist a scanner JSON payload (or exported snapshot) into normalized schema_* SQLite tables."""
    now = utc_now_iso()
    stats = payload.get("stats") or {}
    warnings = payload.get("warnings") or []

    cur = conn.execute(
        """
        INSERT INTO schema_scans (
            source_dir, scanner_version, include_unused, include_orphans,
            programs_listed, programs_scanned, programs_skipped_unused,
            subtasks_skipped_unused, duration_ms, warnings_json, scanned_by, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(payload.get("source_dir") or ""),
            str(payload.get("scanner_version") or ""),
            1 if payload.get("include_unused") else 0,
            1 if payload.get("include_orphans") else 0,
            int(stats.get("programs_listed") or 0),
            int(stats.get("programs_scanned") or len(payload.get("programs") or [])),
            int(stats.get("programs_skipped_unused") or 0),
            int(stats.get("subtasks_skipped_unused") or 0),
            int(payload.get("duration_ms") or 0),
            json.dumps(warnings[:100]),
            user_id,
            now,
        ),
    )
    scan_id = int(cur.lastrowid)

    # Bulk insert tables
    tables_data = payload.get("tables") or []
    table_id_by_xml: dict[int, int] = {}
    table_id_by_name: dict[str, int] = {}
    for t in tables_data:
        xml_id = t.get("xml_id")
        in_xml = 0 if t.get("in_xml") is False else 1
        in_sql = 1 if t.get("in_sql") else 0
        t_cur = conn.execute(
            """
            INSERT INTO schema_tables (
                scan_id, xml_id, name, physical_name, data_source, folder_name,
                object_type, comment, position_index, sql_schema, in_xml, in_sql, sql_row_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scan_id,
                xml_id,
                str(t.get("name") or ""),
                str(t.get("physical_name") or t.get("name") or ""),
                str(t.get("data_source") or ""),
                str(t.get("folder_name") or ""),
                str(t.get("object_type") or "T"),
                str(t.get("comment") or ""),
                t.get("position_index"),
                str(t.get("sql_schema") or ""),
                in_xml,
                in_sql,
                t.get("sql_row_count"),
            ),
        )
        tid = int(t_cur.lastrowid)
        if xml_id is not None:
            table_id_by_xml[int(xml_id)] = tid
        table_id_by_name[str(t.get("name") or "").lower()] = tid

        # Identify XML PK columns so schema_columns.is_pk_xml is accurate
        pk_xml_col_ids: set[int] = set()
        for idx in t.get("indexes") or []:
            if idx.get("is_primary"):
                for ic in idx.get("columns") or []:
                    if ic.get("xml_col_id") is not None:
                        pk_xml_col_ids.add(int(ic["xml_col_id"]))

        col_rows = []
        for c in t.get("columns") or []:
            c_xml_id = c.get("xml_col_id")
            is_pk_xml = 1 if (c.get("is_pk_xml") or (c_xml_id is not None and int(c_xml_id) in pk_xml_col_ids)) else 0
            col_rows.append(
                (
                    scan_id,
                    tid,
                    c_xml_id,
                    int(c.get("ordinal") or 0),
                    str(c.get("name") or ""),
                    str(c.get("db_column_name") or c.get("name") or ""),
                    str(c.get("data_type") or ""),
                    str(c.get("sql_data_type") or ""),
                    str(c.get("picture") or ""),
                    c.get("size_len"),
                    c.get("decimals"),
                    1 if c.get("nullable") else 0,
                    str(c.get("default_value") or ""),
                    is_pk_xml,
                    1 if c.get("is_pk_sql") else 0,
                    1 if c.get("is_fk_sql") else 0,
                )
            )
        if col_rows:
            conn.executemany(
                """
                INSERT INTO schema_columns (
                    scan_id, table_id, xml_col_id, ordinal, name, db_column_name,
                    data_type, sql_data_type, picture, size_len, decimals, nullable,
                    default_value, is_pk_xml, is_pk_sql, is_fk_sql
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                col_rows,
            )

        idx_rows = []
        for idx in t.get("indexes") or []:
            source = str(idx.get("source") or "xml_only")
            if source not in ("xml_only", "sql_only", "both"):
                source = "xml_only"
            idx_rows.append(
                (
                    scan_id,
                    tid,
                    idx.get("xml_index_id"),
                    str(idx.get("name") or ""),
                    str(idx.get("physical_name") or idx.get("name") or ""),
                    source,
                    str(idx.get("index_type") or ""),
                    1 if idx.get("is_primary") else 0,
                    1 if idx.get("is_position_index") else 0,
                    1 if idx.get("is_unique") else 0,
                    1 if idx.get("is_unique_constraint") else 0,
                    1 if idx.get("is_clustered") else 0,
                    json.dumps(idx.get("columns") or []),
                    json.dumps(idx.get("included_columns") or []),
                    str(idx.get("filter_definition") or ""),
                )
            )
        if idx_rows:
            conn.executemany(
                """
                INSERT INTO schema_indexes (
                    scan_id, table_id, xml_index_id, name, physical_name, source,
                    index_type, is_primary, is_position_index, is_unique,
                    is_unique_constraint, is_clustered, columns_json,
                    included_columns_json, filter_definition
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                idx_rows,
            )

    # Bulk insert programs
    prog_rows = [
        (
            scan_id,
            int(p.get("program_id") or 0),
            str(p.get("name") or ""),
            str(p.get("public_name") or ""),
            str(p.get("folder_name") or ""),
            str(p.get("filename") or ""),
            str(p.get("task_type") or ""),
            str(p.get("last_modified") or ""),
            1 if p.get("is_unused") else 0,
            1 if p.get("is_orphan") else 0,
        )
        for p in (payload.get("programs") or [])
    ]
    if prog_rows:
        conn.executemany(
            """
            INSERT INTO schema_programs (
                scan_id, program_id, name, public_name, folder_name, filename,
                task_type, last_modified, is_unused, is_orphan
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            prog_rows,
        )

    # Insert links + link usages
    link_usage_batch = []
    for l in payload.get("links") or []:
        ft_xml = l.get("from_table_xml_id")
        tt_xml = l.get("to_table_xml_id")
        ftid = table_id_by_xml.get(int(ft_xml)) if ft_xml is not None else table_id_by_name.get(str(l.get("from_table") or "").lower())
        ttid = table_id_by_xml.get(int(tt_xml)) if tt_xml is not None else table_id_by_name.get(str(l.get("to_table") or "").lower())
        if ftid is None or ttid is None:
            continue
        origin = str(l.get("link_origin") or "unipaas")
        if origin not in ("unipaas", "sql_fk", "both"):
            origin = "unipaas"
        confidence = str(l.get("confidence") or "low")
        if confidence not in ("high", "medium", "low"):
            confidence = "low"
        l_cur = conn.execute(
            """
            INSERT INTO schema_links (
                scan_id, from_table_id, from_col_name, from_col_xml_id,
                to_table_id, to_col_name, to_col_xml_id, link_origin, fk_name,
                via_kinds_json, link_modes_json, exact_count, range_count,
                program_count, occurrence_count, is_target_pk, confidence
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scan_id,
                ftid,
                str(l.get("from_column") or ""),
                l.get("from_col_xml_id"),
                ttid,
                str(l.get("to_column") or ""),
                l.get("to_col_xml_id"),
                origin,
                str(l.get("fk_name") or ""),
                json.dumps(l.get("via_kinds") or []),
                json.dumps(l.get("link_modes") or []),
                int(l.get("exact_count") or 0),
                int(l.get("range_count") or 0),
                int(l.get("program_count") or 0),
                int(l.get("occurrence_count") or len(l.get("usages") or [])),
                1 if l.get("is_target_pk") else 0,
                confidence,
            ),
        )
        link_id = int(l_cur.lastrowid)
        for u in l.get("usages") or []:
            link_usage_batch.append(
                (
                    scan_id,
                    link_id,
                    int(u.get("program_id") or 0),
                    str(u.get("program_name") or ""),
                    str(u.get("program_file") or ""),
                    str(u.get("program_folder") or ""),
                    str(u.get("task_path") or ""),
                    str(u.get("via") or ""),
                    str(u.get("link_mode") or ""),
                    str(u.get("match_kind") or ""),
                    str(u.get("resolution") or "direct"),
                    str(u.get("expression_snippet") or ""),
                    1 if u.get("is_unused") else 0,
                )
            )
    if link_usage_batch:
        conn.executemany(
            """
            INSERT INTO schema_link_usages (
                scan_id, link_id, program_id, program_name, program_file,
                program_folder, task_path, via, link_mode, match_kind,
                resolution, expression_snippet, is_unused
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            link_usage_batch,
        )

    # Bulk insert table usages
    usage_rows = []
    for u in payload.get("table_usages") or []:
        txml = u.get("table_xml_id")
        tid = table_id_by_xml.get(int(txml)) if txml is not None else table_id_by_name.get(str(u.get("table_name") or "").lower())
        if tid is None:
            continue
        usage_rows.append(
            (
                scan_id,
                tid,
                int(u.get("program_id") or 0),
                str(u.get("program_name") or ""),
                str(u.get("program_file") or ""),
                str(u.get("program_folder") or ""),
                str(u.get("task_path") or ""),
                str(u.get("usage_kind") or ""),
                str(u.get("access_mode") or "R"),
                str(u.get("initial_mode") or ""),
                1 if u.get("is_unused") else 0,
            )
        )
    if usage_rows:
        conn.executemany(
            """
            INSERT INTO schema_table_usages (
                scan_id, table_id, program_id, program_name, program_file,
                program_folder, task_path, usage_kind, access_mode, initial_mode, is_unused
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            usage_rows,
        )

    # Gene - Dec 19, 2026: Bulk insert program-to-program call links
    # prog_call_rows = [
    #     (
    #         scan_id,
    #         int(pc.get("from_program_id") or 0),
    #         str(pc.get("from_program_name") or ""),
    #         str(pc.get("from_program_file") or ""),
    #         str(pc.get("from_program_folder") or ""),
    #         int(pc.get("to_program_id") or 0),
    #         str(pc.get("to_program_name") or ""),
    #         str(pc.get("to_program_file") or ""),
    #         str(pc.get("to_program_folder") or ""),
    #         str(pc.get("task_path") or ""),
    #         str(pc.get("call_kind") or "call_prog"),
    #         int(pc.get("arg_count") or 0),
    #         1 if pc.get("is_unused") else 0,
    #     )
    #     for pc in (payload.get("program_calls") or [])
    # ]
    # if prog_call_rows:
    #     conn.executemany(
    #         """
    #         INSERT INTO schema_program_calls (
    #             scan_id, from_program_id, from_program_name, from_program_file,
    #             from_program_folder, to_program_id, to_program_name, to_program_file,
    #             to_program_folder, task_path, call_kind, arg_count, is_unused
    #         ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    #         """,
    #         prog_call_rows,
    #     )
    # Gene - Dec, 19, 2026: include caller arg bindings with program calls
    prog_call_rows = [
        (
            scan_id,
            int(pc.get("from_program_id") or 0),
            str(pc.get("from_program_name") or ""),
            str(pc.get("from_program_file") or ""),
            str(pc.get("from_program_folder") or ""),
            int(pc.get("to_program_id") or 0),
            str(pc.get("to_program_name") or ""),
            str(pc.get("to_program_file") or ""),
            str(pc.get("to_program_folder") or ""),
            str(pc.get("task_path") or ""),
            str(pc.get("call_kind") or "call_prog"),
            int(pc.get("arg_count") or 0),
            json.dumps(pc.get("arg_bindings") or []),
            1 if pc.get("is_unused") else 0,
        )
        for pc in (payload.get("program_calls") or [])
    ]
    if prog_call_rows:
        conn.executemany(
            """
            INSERT INTO schema_program_calls (
                scan_id, from_program_id, from_program_name, from_program_file,
                from_program_folder, to_program_id, to_program_name, to_program_file,
                to_program_folder, task_path, call_kind, arg_count, arg_bindings_json, is_unused
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            prog_call_rows,
        )

    # Gene - Dec, 19, 2026: store per-program and subtask SQL rows from scanner output
    prog_task_rows = [
        (
            scan_id,
            int(pt.get("program_id") or 0),
            int(pt.get("task_isn") or 0),
            int(pt.get("level") or 0),
            int(pt.get("sort_order") or idx),
            str(pt.get("hierarchy_path") or ""),
            str(pt.get("task_path") or ""),
            str(pt.get("description") or ""),
            str(pt.get("main_table") or ""),
            str(pt.get("data_source") or ""),
            str(pt.get("initial_mode") or ""),
            str(pt.get("task_kind") or "logic_only"),
            1 if pt.get("has_data_source") else 0,
            1 if pt.get("is_direct_sql") else 0,
            1 if pt.get("is_unused") else 0,
            str(pt.get("sql_text") or ""),
            json.dumps(pt.get("params") or []),
            json.dumps(pt.get("direct_sql_args") or []),
        )
        for idx, pt in enumerate(payload.get("program_tasks") or [])
    ]
    if prog_task_rows:
        conn.executemany(
            """
            INSERT INTO schema_program_tasks (
                scan_id, program_id, task_isn, level, sort_order,
                hierarchy_path, task_path, description, main_table, data_source,
                initial_mode, task_kind, has_data_source, is_direct_sql, is_unused,
                sql_text, params_json, direct_sql_args_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            prog_task_rows,
        )

    # Gene - Dec 22, 2026: Bulk insert aggregated per-program column usages if present in payload
    col_usages_payload = payload.get("column_usages") or []
    if col_usages_payload:
        col_id_by_xml: dict[tuple[int, int], int] = {}
        col_id_by_name: dict[tuple[int, str], int] = {}
        for cr in conn.execute(
            "SELECT id, table_id, xml_col_id, name, db_column_name FROM schema_columns WHERE scan_id = ?",
            (scan_id,),
        ).fetchall():
            cid = int(cr["id"])
            tid = int(cr["table_id"])
            if cr["xml_col_id"] is not None:
                col_id_by_xml[(tid, int(cr["xml_col_id"]))] = cid
            if cr["name"]:
                col_id_by_name[(tid, str(cr["name"]).lower())] = cid
            if cr["db_column_name"]:
                col_id_by_name.setdefault((tid, str(cr["db_column_name"]).lower()), cid)

        col_usage_rows = []
        for cu in col_usages_payload:
            txml = cu.get("table_xml_id")
            tid = (
                table_id_by_xml.get(int(txml))
                if txml is not None
                else table_id_by_name.get(str(cu.get("table_name") or "").lower())
            )
            if tid is None:
                continue
            col_xml_id = cu.get("col_xml_id")
            col_name = str(cu.get("col_name") or "")
            cid = (
                col_id_by_xml.get((tid, int(col_xml_id)))
                if col_xml_id is not None
                else None
            )
            if cid is None and col_name:
                cid = col_id_by_name.get((tid, col_name.lower()))
            raw_kinds = cu.get("usage_kinds") or []
            if isinstance(raw_kinds, str):
                kinds_list = sorted({k.strip() for k in raw_kinds.split(",") if k.strip()})
            else:
                kinds_list = sorted({str(k).strip() for k in raw_kinds if str(k).strip()})
            access_mode = "W" if str(cu.get("access_mode") or "R").upper() == "W" else "R"
            sample_tasks = cu.get("sample_tasks") or []
            if not isinstance(sample_tasks, list):
                sample_tasks = []
            col_usage_rows.append(
                (
                    scan_id,
                    tid,
                    cid,
                    col_xml_id,
                    col_name,
                    int(cu.get("program_id") or 0),
                    ",".join(kinds_list),
                    access_mode,
                    max(1, int(cu.get("task_count") or 1)),
                    json.dumps(sample_tasks[:8]),
                    1 if cu.get("is_unused") else 0,
                )
            )
        if col_usage_rows:
            conn.executemany(
                """
                INSERT INTO schema_column_usages (
                    scan_id, table_id, column_id, col_xml_id, col_name,
                    program_id, usage_kinds, access_mode, task_count,
                    sample_tasks_json, is_unused
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                col_usage_rows,
            )

    sql_summary = None
    if sql_meta is not None:
        # Gene - Dec 26, 2026: Populate program_usage_count and column_count before SQL merge so canonical MyFlo table scoring is accurate
        # Gene - Dec 30, 2026: Compute table basics only before SQL merge since merge_sql_metadata_into_scan runs full recompute_scan_counters
        recompute_scan_counters(conn, scan_id, include_details=False)
        sql_summary = merge_sql_metadata_into_scan(conn, scan_id, sql_meta)
    else:
        if payload.get("sql_server") or payload.get("sql_database"):
            conn.execute(
                "UPDATE schema_scans SET sql_server = ?, sql_database = ?, sql_synced_at = ? WHERE id = ?",
                (
                    str(payload.get("sql_server") or ""),
                    str(payload.get("sql_database") or ""),
                    str(payload.get("sql_synced_at") or now),
                    scan_id,
                ),
            )
        recompute_scan_counters(conn, scan_id)

    # Gene - Dec 30, 2026: Commit completed new scan before cleanup and digest so SQLite WAL write locks stay short
    if conn.in_transaction:
        conn.commit()

    if replace_previous:
        if progress_callback:
            progress_callback(90, "cleanup", "Removing superseded schema scan data...")
        # Gene - Dec 30, 2026: Remove superseded scans bottom-up per table instead of one long cascade transaction
        _delete_superseded_scans(conn, scan_id, commit_each=True)
        # Gene - Dec 26, 2026: Reclaim freed SQLite pages incrementally and refresh planner statistics
        try:
            conn.execute("PRAGMA incremental_vacuum(2000)")
            conn.execute("PRAGMA optimize")
            if conn.in_transaction:
                conn.commit()
        except sqlite3.OperationalError:
            pass

    if progress_callback:
        progress_callback(96, "digest", "Saving schema history digest...")
    # Gene - Dec, 25, 2026: capture compact zlib digest (retains last 10 scans) before returning
    save_scan_digest(conn, scan_id)
    if conn.in_transaction:
        conn.commit()

    row = conn.execute("SELECT * FROM schema_scans WHERE id = ?", (scan_id,)).fetchone()
    return {
        "scan": dict(row) if row else {},
        "sql_sync": sql_summary,
    }


def export_scan_snapshot(conn: sqlite3.Connection, scan_id: int) -> dict[str, Any]:
    """Export a complete scan (including SQL sync metadata) as a portable JSON snapshot."""
    scan = conn.execute("SELECT * FROM schema_scans WHERE id = ?", (scan_id,)).fetchone()
    if not scan:
        raise ValueError("Scan not found")

    table_rows = conn.execute(
        "SELECT * FROM schema_tables WHERE scan_id = ? ORDER BY name ASC",
        (scan_id,),
    ).fetchall()
    t_id_to_info = {r["id"]: r for r in table_rows}

    cols_by_t: dict[int, list[dict[str, Any]]] = {}
    for c in conn.execute(
        "SELECT * FROM schema_columns WHERE scan_id = ? ORDER BY table_id, ordinal, id",
        (scan_id,),
    ).fetchall():
        cols_by_t.setdefault(c["table_id"], []).append(
            {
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
            }
        )

    idxs_by_t: dict[int, list[dict[str, Any]]] = {}
    for idx in conn.execute(
        "SELECT * FROM schema_indexes WHERE scan_id = ? ORDER BY table_id, is_primary DESC, name ASC",
        (scan_id,),
    ).fetchall():
        idxs_by_t.setdefault(idx["table_id"], []).append(
            {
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
                "columns": json.loads(idx["columns_json"] or "[]"),
                "included_columns": json.loads(idx["included_columns_json"] or "[]"),
                "filter_definition": idx["filter_definition"],
            }
        )

    tables_out = []
    for t in table_rows:
        tables_out.append(
            {
                "xml_id": t["xml_id"],
                "name": t["name"],
                "physical_name": t["physical_name"],
                "data_source": t["data_source"],
                "folder_name": t["folder_name"],
                "object_type": t["object_type"],
                "comment": t["comment"],
                "position_index": t["position_index"],
                "sql_schema": t["sql_schema"],
                "in_xml": bool(t["in_xml"]),
                "in_sql": bool(t["in_sql"]),
                "sql_row_count": t["sql_row_count"],
                "columns": cols_by_t.get(t["id"], []),
                "indexes": idxs_by_t.get(t["id"], []),
            }
        )

    programs_out = [
        {
            "program_id": p["program_id"],
            "name": p["name"],
            "public_name": p["public_name"],
            "folder_name": p["folder_name"],
            "filename": p["filename"],
            "task_type": p["task_type"],
            "last_modified": p["last_modified"],
            "is_unused": bool(p["is_unused"]),
            "is_orphan": bool(p["is_orphan"]),
        }
        for p in conn.execute(
            "SELECT * FROM schema_programs WHERE scan_id = ? ORDER BY name ASC, program_id ASC",
            (scan_id,),
        ).fetchall()
    ]

    link_usages_by_id: dict[int, list[dict[str, Any]]] = {}
    for lu in conn.execute(
        "SELECT * FROM schema_link_usages WHERE scan_id = ? ORDER BY link_id, program_name",
        (scan_id,),
    ).fetchall():
        link_usages_by_id.setdefault(lu["link_id"], []).append(
            {
                "program_id": lu["program_id"],
                "program_name": lu["program_name"],
                "program_file": lu["program_file"],
                "program_folder": lu["program_folder"],
                "task_path": lu["task_path"],
                "via": lu["via"],
                "link_mode": lu["link_mode"],
                "match_kind": lu["match_kind"],
                "resolution": lu["resolution"],
                "expression_snippet": lu["expression_snippet"],
                "is_unused": bool(lu["is_unused"]),
            }
        )

    links_out = []
    for l in conn.execute(
        "SELECT * FROM schema_links WHERE scan_id = ? ORDER BY id ASC",
        (scan_id,),
    ).fetchall():
        ft = t_id_to_info.get(l["from_table_id"])
        tt = t_id_to_info.get(l["to_table_id"])
        if not ft or not tt:
            continue
        links_out.append(
            {
                "from_table_xml_id": ft["xml_id"],
                "from_table": ft["name"],
                "from_col_xml_id": l["from_col_xml_id"],
                "from_column": l["from_col_name"],
                "to_table_xml_id": tt["xml_id"],
                "to_table": tt["name"],
                "to_col_xml_id": l["to_col_xml_id"],
                "to_column": l["to_col_name"],
                "link_origin": l["link_origin"],
                "fk_name": l["fk_name"],
                "via_kinds": json.loads(l["via_kinds_json"] or "[]"),
                "link_modes": json.loads(l["link_modes_json"] or "[]"),
                "exact_count": l["exact_count"],
                "range_count": l["range_count"],
                "program_count": l["program_count"],
                "occurrence_count": l["occurrence_count"],
                "is_target_pk": bool(l["is_target_pk"]),
                "confidence": l["confidence"],
                "usages": link_usages_by_id.get(l["id"], []),
            }
        )

    table_usages_out = []
    for u in conn.execute(
        "SELECT * FROM schema_table_usages WHERE scan_id = ? ORDER BY id ASC",
        (scan_id,),
    ).fetchall():
        ti = t_id_to_info.get(u["table_id"])
        if not ti:
            continue
        table_usages_out.append(
            {
                "table_xml_id": ti["xml_id"],
                "table_name": ti["name"],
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
        )

    # Gene - Dec 19, 2026: Include program_calls in portable JSON snapshot exports
    # program_calls_out = [
    #     {
    #         "from_program_id": pc["from_program_id"],
    #         "from_program_name": pc["from_program_name"],
    #         "from_program_file": pc["from_program_file"],
    #         "from_program_folder": pc["from_program_folder"],
    #         "to_program_id": pc["to_program_id"],
    #         "to_program_name": pc["to_program_name"],
    #         "to_program_file": pc["to_program_file"],
    #         "to_program_folder": pc["to_program_folder"],
    #         "task_path": pc["task_path"],
    #         "call_kind": pc["call_kind"],
    #         "arg_count": pc["arg_count"],
    #         "is_unused": bool(pc["is_unused"]),
    #     }
    #     for pc in conn.execute(
    #         "SELECT * FROM schema_program_calls WHERE scan_id = ? ORDER BY id ASC",
    #         (scan_id,),
    #     ).fetchall()
    # ]
    # Gene - Dec, 19, 2026: include arg_bindings and program_tasks in snapshot export
    program_calls_out = [
        {
            "from_program_id": pc["from_program_id"],
            "from_program_name": pc["from_program_name"],
            "from_program_file": pc["from_program_file"],
            "from_program_folder": pc["from_program_folder"],
            "to_program_id": pc["to_program_id"],
            "to_program_name": pc["to_program_name"],
            "to_program_file": pc["to_program_file"],
            "to_program_folder": pc["to_program_folder"],
            "task_path": pc["task_path"],
            "call_kind": pc["call_kind"],
            "arg_count": pc["arg_count"],
            "arg_bindings": json.loads(pc["arg_bindings_json"] or "[]"),
            "is_unused": bool(pc["is_unused"]),
        }
        for pc in conn.execute(
            "SELECT * FROM schema_program_calls WHERE scan_id = ? ORDER BY id ASC",
            (scan_id,),
        ).fetchall()
    ]

    program_tasks_out = [
        {
            "program_id": pt["program_id"],
            "task_isn": pt["task_isn"],
            "level": pt["level"],
            "sort_order": pt["sort_order"],
            "hierarchy_path": pt["hierarchy_path"],
            "task_path": pt["task_path"],
            "description": pt["description"],
            "main_table": pt["main_table"],
            "data_source": pt["data_source"],
            "initial_mode": pt["initial_mode"],
            "task_kind": pt["task_kind"],
            "has_data_source": bool(pt["has_data_source"]),
            "is_direct_sql": bool(pt["is_direct_sql"]),
            "is_unused": bool(pt["is_unused"]),
            "sql_text": pt["sql_text"],
            "params": json.loads(pt["params_json"] or "[]"),
            "direct_sql_args": json.loads(pt["direct_sql_args_json"] or "[]"),
        }
        for pt in conn.execute(
            "SELECT * FROM schema_program_tasks WHERE scan_id = ? ORDER BY program_id ASC, sort_order ASC",
            (scan_id,),
        ).fetchall()
    ]

    # Gene - Dec 22, 2026: Export per-program column usages in portable JSON snapshots
    column_usages_out = []
    for cu in conn.execute(
        "SELECT * FROM schema_column_usages WHERE scan_id = ? ORDER BY table_id ASC, col_xml_id ASC, program_id ASC",
        (scan_id,),
    ).fetchall():
        ti = t_id_to_info.get(cu["table_id"])
        if not ti:
            continue
        kinds_raw = str(cu["usage_kinds"] or "")
        column_usages_out.append(
            {
                "table_xml_id": ti["xml_id"],
                "table_name": ti["name"],
                "col_xml_id": cu["col_xml_id"],
                "col_name": cu["col_name"],
                "program_id": cu["program_id"],
                "usage_kinds": [k for k in kinds_raw.split(",") if k],
                "access_mode": cu["access_mode"],
                "task_count": cu["task_count"],
                "sample_tasks": json.loads(cu["sample_tasks_json"] or "[]"),
                "is_unused": bool(cu["is_unused"]),
            }
        )

    return {
        "scanner_version": scan["scanner_version"],
        "source_dir": scan["source_dir"],
        "include_unused": bool(scan["include_unused"]),
        "include_orphans": bool(scan["include_orphans"]),
        "sql_server": scan["sql_server"],
        "sql_database": scan["sql_database"],
        "sql_synced_at": scan["sql_synced_at"],
        "duration_ms": scan["duration_ms"],
        "stats": {
            "tables_total": scan["tables_count"],
            "columns_total": scan["columns_count"],
            "xml_indexes_total": scan["indexes_count"],
            "programs_listed": scan["programs_listed"],
            "programs_scanned": scan["programs_scanned"],
            "programs_skipped_unused": scan["programs_skipped_unused"],
            "subtasks_skipped_unused": scan["subtasks_skipped_unused"],
            "links_total": scan["links_count"],
            "link_usages_total": scan["link_usages_count"],
            "table_usages_total": scan["table_usages_count"],
            "program_calls_total": scan["program_calls_count"],
            "sql_tasks_total": scan["sql_tasks_count"],
            "column_usages_total": scan["column_usages_count"],
        },
        "warnings": json.loads(scan["warnings_json"] or "[]"),
        "tables": tables_out,
        "programs": programs_out,
        "links": links_out,
        "table_usages": table_usages_out,
        "program_calls": program_calls_out,
        "program_tasks": program_tasks_out,
        "column_usages": column_usages_out,
    }
