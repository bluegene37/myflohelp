# Gene - Dec, 25, 2026: Table and column change blast-radius impact calculator with upstream caller chains
from __future__ import annotations

from collections import deque
import json
import re
import sqlite3
from typing import Any

# Gene - Dec 26, 2026: Match exact access-mode tokens instead of substring chars so "READ" is never classified as write ("D" in "READ")
_WRITE_ACCESS_MODES = frozenset({
    "W", "WRITE", "M", "MODIFY", "D", "DELETE", "C", "CREATE",
    "A", "APPEND", "I", "INSERT", "U", "UPDATE", "RW", "R/W", "WR", "W/R",
})
_ACCESS_TOKEN_SPLIT_RE = re.compile(r"[^A-Za-z0-9/]+")


def _is_write_access(access_mode: str) -> bool:
    mode = (access_mode or "").strip().upper()
    if not mode:
        return False
    if mode in _WRITE_ACCESS_MODES:
        return True
    tokens = [tok for tok in _ACCESS_TOKEN_SPLIT_RE.split(mode) if tok]
    return any(tok in _WRITE_ACCESS_MODES for tok in tokens)


def _build_ident_regex(names: list[str]) -> re.Pattern[str] | None:
    cleaned = sorted({n.strip() for n in names if n and n.strip()}, key=len, reverse=True)
    if not cleaned:
        return None
    escaped = "|".join(re.escape(n) for n in cleaned)
    return re.compile(rf"(?<![A-Za-z0-9_])(?:{escaped})(?![A-Za-z0-9_])", re.IGNORECASE)


def _compute_upstream_callers(
    conn: sqlite3.Connection,
    scan_id: int,
    direct_program_ids: set[int],
    max_depth: int = 3,
    limit: int = 120,
) -> tuple[list[dict[str, Any]], int, bool]:
    """Walk schema_program_calls backwards from direct_program_ids up to max_depth hops."""
    if not direct_program_ids:
        return [], 0, False
    call_rows = conn.execute(
        """
        SELECT from_program_id, to_program_id, call_kind
        FROM schema_program_calls
        WHERE scan_id = ?
        """,
        (scan_id,),
    ).fetchall()

    callers_by_callee: dict[int, list[tuple[int, str, int]]] = {}
    for r in call_rows:
        callers_by_callee.setdefault(int(r["to_program_id"]), []).append(
            (int(r["from_program_id"]), str(r["call_kind"] or ""), 1)
        )

    visited: set[int] = set(direct_program_ids)
    queue: deque[tuple[int, int, int, str]] = deque()
    for pid in sorted(direct_program_ids):
        for caller_id, call_kind, _ in callers_by_callee.get(pid, []):
            if caller_id not in visited:
                visited.add(caller_id)
                queue.append((caller_id, 1, pid, call_kind))

    # Gene - Dec 26, 2026: Count true upstream blast radius before capping returned rows
    all_found: list[tuple[int, int, int, str]] = []
    while queue:
        curr_id, depth, via_pid, call_kind = queue.popleft()
        all_found.append((curr_id, depth, via_pid, call_kind))
        if depth < max_depth:
            for parent_id, parent_kind, _ in callers_by_callee.get(curr_id, []):
                if parent_id not in visited:
                    visited.add(parent_id)
                    queue.append((parent_id, depth + 1, curr_id, parent_kind))

    total_upstream = len(all_found)
    truncated = total_upstream > limit
    found = all_found[:limit]

    if not found:
        return [], 0, False
    all_pids = sorted({pid for pid, _, via, _ in found for pid in (pid, via)})
    ph = ",".join("?" for _ in all_pids)
    prog_info = {
        int(r["program_id"]): dict(r)
        for r in conn.execute(
            f"SELECT program_id, name, public_name, folder_name, task_type FROM schema_programs WHERE scan_id = ? AND program_id IN ({ph})",
            (scan_id, *all_pids),
        ).fetchall()
    }

    out: list[dict[str, Any]] = []
    for caller_id, depth, via_pid, call_kind in found:
        info = prog_info.get(caller_id, {})
        via_info = prog_info.get(via_pid, {})
        out.append(
            {
                "program_id": caller_id,
                "name": info.get("name") or f"Program #{caller_id}",
                "public_name": info.get("public_name") or "",
                "folder_name": info.get("folder_name") or "",
                "depth": depth,
                "calls_program_id": via_pid,
                "calls_program_name": via_info.get("name") or f"Program #{via_pid}",
                "call_kind": call_kind,
            }
        )
    out.sort(key=lambda x: (x["depth"], x["program_id"]))
    return out, total_upstream, truncated


def _risk_level(write_programs: int, total_programs: int, upstream_callers: int) -> str:
    blast = total_programs + upstream_callers
    if write_programs >= 5 or blast >= 15:
        return "high"
    if write_programs >= 1 or blast >= 4:
        return "medium"
    return "low"


def compute_table_impact(conn: sqlite3.Connection, scan_id: int, table_id: int) -> dict[str, Any]:
    """Compute full blast-radius impact report for a table."""
    table = conn.execute(
        "SELECT id, xml_id, name, physical_name, folder_name, sql_schema, sql_row_count FROM schema_tables WHERE scan_id = ? AND id = ?",
        (scan_id, table_id),
    ).fetchone()
    if not table:
        raise ValueError("Table not found")

    usage_rows = conn.execute(
        """
        SELECT u.program_id, u.program_name AS usage_program_name, u.program_folder AS usage_program_folder,
               u.task_path, u.usage_kind, u.access_mode, u.initial_mode,
               p.name AS program_name, p.public_name, p.folder_name, p.task_type
        FROM schema_table_usages u
        LEFT JOIN schema_programs p ON p.scan_id = u.scan_id AND p.program_id = u.program_id
        WHERE u.scan_id = ? AND u.table_id = ?
        ORDER BY u.program_id ASC
        """,
        (scan_id, table_id),
    ).fetchall()

    prog_map: dict[int, dict[str, Any]] = {}
    for r in usage_rows:
        pid = int(r["program_id"])
        entry = prog_map.setdefault(
            pid,
            {
                "program_id": pid,
                "name": str(r["program_name"] or r["usage_program_name"] or f"Program #{pid}"),
                "public_name": str(r["public_name"] or ""),
                "folder_name": str(r["folder_name"] or r["usage_program_folder"] or ""),
                "roles": set(),
                "access_modes": set(),
                "is_write": False,
                "tasks": set(),
            },
        )
        if r["usage_kind"]:
            entry["roles"].add(str(r["usage_kind"]))
        if r["access_mode"]:
            entry["access_modes"].add(str(r["access_mode"]))
            if _is_write_access(str(r["access_mode"])):
                entry["is_write"] = True
        if r["task_path"]:
            entry["tasks"].add(str(r["task_path"]))

    direct_programs = [
        {
            "program_id": e["program_id"],
            "name": e["name"],
            "public_name": e["public_name"],
            "folder_name": e["folder_name"],
            "roles": sorted(e["roles"]),
            "access_modes": sorted(e["access_modes"]),
            "is_write": e["is_write"],
            "task_count": len(e["tasks"]),
        }
        for e in sorted(prog_map.values(), key=lambda x: (not x["is_write"], x["program_id"]))
    ]
    direct_ids = {p["program_id"] for p in direct_programs}
    write_count = sum(1 for p in direct_programs if p["is_write"])

    total_links = int(
        conn.execute(
            "SELECT COUNT(*) FROM schema_links WHERE scan_id = ? AND (from_table_id = ? OR to_table_id = ?)",
            (scan_id, table_id, table_id),
        ).fetchone()[0]
    )
    link_rows = conn.execute(
        """
        SELECT l.id, l.from_table_id, l.from_col_name, l.to_table_id, l.to_col_name,
               l.link_origin, l.confidence, l.occurrence_count,
               ft.name AS from_table_name, tt.name AS to_table_name
        FROM schema_links l
        JOIN schema_tables ft ON ft.id = l.from_table_id
        JOIN schema_tables tt ON tt.id = l.to_table_id
        WHERE l.scan_id = ? AND (l.from_table_id = ? OR l.to_table_id = ?)
        ORDER BY l.occurrence_count DESC
        LIMIT 100
        """,
        (scan_id, table_id, table_id),
    ).fetchall()
    connected_links = [
        {
            "id": int(r["id"]),
            "direction": "outgoing" if int(r["from_table_id"]) == table_id else "incoming",
            "from_table": r["from_table_name"],
            "from_column": r["from_col_name"],
            "to_table": r["to_table_name"],
            "to_column": r["to_col_name"],
            "link_type": r["link_origin"],
            "confidence": r["confidence"],
            "evidence_count": int(r["occurrence_count"] or 0),
        }
        for r in link_rows
    ]

    # Gene - Dec 26, 2026: Filter table SQL tasks with whole-identifier boundaries and preserve true totals
    tname_lower = str(table["name"] or "").strip().lower()
    phys_lower = str(table["physical_name"] or "").strip().lower()
    table_ident_re = _build_ident_regex([tname_lower, phys_lower])
    task_candidates = conn.execute(
        """
        SELECT t.program_id, t.task_path, t.description, t.main_table, t.sql_text,
               p.name AS program_name
        FROM schema_program_tasks t
        LEFT JOIN schema_programs p ON p.scan_id = t.scan_id AND p.program_id = t.program_id
        WHERE t.scan_id = ? AND t.has_data_source = 1
          AND (
              LOWER(t.main_table) IN (?, ?)
              OR (LENGTH(?) > 0 AND LOWER(t.sql_text) LIKE ?)
              OR (LENGTH(?) > 0 AND LOWER(t.sql_text) LIKE ?)
          )
        ORDER BY t.program_id ASC, t.task_path ASC
        """,
        (scan_id, tname_lower, phys_lower, tname_lower, f"%{tname_lower}%", phys_lower, f"%{phys_lower}%"),
    ).fetchall()
    matched_sql_tasks: list[dict[str, Any]] = []
    for r in task_candidates:
        mt_low = str(r["main_table"] or "").strip().lower()
        is_exact_main = mt_low in (tname_lower, phys_lower) and bool(mt_low)
        if not is_exact_main and table_ident_re is not None:
            if not table_ident_re.search(str(r["sql_text"] or "")):
                continue
        matched_sql_tasks.append(
            {
                "program_id": int(r["program_id"]),
                "program_name": str(r["program_name"] or f"Program #{r['program_id']}"),
                "task_path": str(r["task_path"] or ""),
                "task_name": str(r["description"] or r["task_path"] or ""),
            }
        )
    total_sql_tasks = len(matched_sql_tasks)
    sql_tasks = matched_sql_tasks[:120]

    upstream_callers, total_upstream, upstream_truncated = _compute_upstream_callers(conn, scan_id, direct_ids)
    risk = _risk_level(write_count, len(direct_programs), total_upstream)

    return {
        "target_type": "table",
        "target": dict(table),
        "risk_level": risk,
        "summary": {
            "direct_programs": len(direct_programs),
            "write_programs": write_count,
            "read_programs": len(direct_programs) - write_count,
            "connected_links": total_links,
            "sql_tasks": total_sql_tasks,
            "upstream_callers": total_upstream,
        },
        "truncated": {
            "connected_links": total_links > len(connected_links),
            "sql_tasks": total_sql_tasks > len(sql_tasks),
            "upstream_callers": upstream_truncated,
        },
        "direct_programs": direct_programs,
        "upstream_callers": upstream_callers,
        "connected_links": connected_links,
        "sql_tasks": sql_tasks,
    }


def compute_column_impact(
    conn: sqlite3.Connection,
    scan_id: int,
    table_id: int,
    column_id: int,
) -> dict[str, Any]:
    """Compute full blast-radius impact report for a single column."""
    table = conn.execute(
        "SELECT id, xml_id, name, physical_name, folder_name FROM schema_tables WHERE scan_id = ? AND id = ?",
        (scan_id, table_id),
    ).fetchone()
    if not table:
        raise ValueError("Table not found")
    col = conn.execute(
        """
        SELECT id, xml_col_id, name, db_column_name, data_type, sql_data_type, is_pk_xml, is_pk_sql, is_fk_sql
        FROM schema_columns WHERE scan_id = ? AND table_id = ? AND id = ?
        """,
        (scan_id, table_id, column_id),
    ).fetchone()
    if not col:
        raise ValueError("Column not found")

    usage_rows = conn.execute(
        """
        SELECT cu.program_id, cu.usage_kinds, cu.access_mode, cu.task_count,
               p.name AS program_name, p.public_name, p.folder_name
        FROM schema_column_usages cu
        LEFT JOIN schema_programs p ON p.scan_id = cu.scan_id AND p.program_id = cu.program_id
        WHERE cu.scan_id = ? AND cu.table_id = ?
          AND (cu.column_id = ? OR LOWER(cu.col_name) = LOWER(?))
        ORDER BY cu.program_id ASC
        """,
        (scan_id, table_id, column_id, str(col["name"] or "")),
    ).fetchall()

    prog_map: dict[int, dict[str, Any]] = {}
    for r in usage_rows:
        pid = int(r["program_id"])
        entry = prog_map.setdefault(
            pid,
            {
                "program_id": pid,
                "name": str(r["program_name"] or f"Program #{pid}"),
                "public_name": str(r["public_name"] or ""),
                "folder_name": str(r["folder_name"] or ""),
                "roles": set(),
                "access_modes": set(),
                "is_write": False,
                "task_count": 0,
            },
        )
        if r["usage_kinds"]:
            for kind in str(r["usage_kinds"]).split(","):
                if kind.strip():
                    entry["roles"].add(kind.strip())
        if r["access_mode"]:
            entry["access_modes"].add(str(r["access_mode"]))
            if _is_write_access(str(r["access_mode"])):
                entry["is_write"] = True
        entry["task_count"] += int(r["task_count"] or 1)

    direct_programs = [
        {
            "program_id": e["program_id"],
            "name": e["name"],
            "public_name": e["public_name"],
            "folder_name": e["folder_name"],
            "roles": sorted(e["roles"]),
            "access_modes": sorted(e["access_modes"]),
            "is_write": e["is_write"],
            "task_count": e["task_count"],
        }
        for e in sorted(prog_map.values(), key=lambda x: (not x["is_write"], x["program_id"]))
    ]
    direct_ids = {p["program_id"] for p in direct_programs}
    write_count = sum(1 for p in direct_programs if p["is_write"])

    cname = str(col["name"] or "")
    db_cname = str(col["db_column_name"] or cname)
    total_links = int(
        conn.execute(
            """
            SELECT COUNT(*)
            FROM schema_links l
            WHERE l.scan_id = ?
              AND (
                  (l.from_table_id = ? AND LOWER(l.from_col_name) IN (LOWER(?), LOWER(?)))
                  OR (l.to_table_id = ? AND LOWER(l.to_col_name) IN (LOWER(?), LOWER(?)))
              )
            """,
            (scan_id, table_id, cname, db_cname, table_id, cname, db_cname),
        ).fetchone()[0]
    )
    link_rows = conn.execute(
        """
        SELECT l.id, l.from_table_id, l.from_col_name, l.to_table_id, l.to_col_name,
               l.link_origin, l.confidence, l.occurrence_count,
               ft.name AS from_table_name, tt.name AS to_table_name
        FROM schema_links l
        JOIN schema_tables ft ON ft.id = l.from_table_id
        JOIN schema_tables tt ON tt.id = l.to_table_id
        WHERE l.scan_id = ?
          AND (
              (l.from_table_id = ? AND LOWER(l.from_col_name) IN (LOWER(?), LOWER(?)))
              OR (l.to_table_id = ? AND LOWER(l.to_col_name) IN (LOWER(?), LOWER(?)))
          )
        ORDER BY l.occurrence_count DESC
        LIMIT 100
        """,
        (scan_id, table_id, cname, db_cname, table_id, cname, db_cname),
    ).fetchall()
    connected_links = [
        {
            "id": int(r["id"]),
            "direction": "outgoing" if int(r["from_table_id"]) == table_id else "incoming",
            "from_table": r["from_table_name"],
            "from_column": r["from_col_name"],
            "to_table": r["to_table_name"],
            "to_column": r["to_col_name"],
            "link_type": r["link_origin"],
            "confidence": r["confidence"],
            "evidence_count": int(r["occurrence_count"] or 0),
        }
        for r in link_rows
    ]

    # Gene - Dec 26, 2026: Scope column SQL task search to programs touching this table and require whole-identifier matches
    tname_lower = str(table["name"] or "").strip().lower()
    phys_lower = str(table["physical_name"] or "").strip().lower()
    table_prog_ids = {
        int(r["program_id"])
        for r in conn.execute(
            "SELECT DISTINCT program_id FROM schema_table_usages WHERE scan_id = ? AND table_id = ?",
            (scan_id, table_id),
        ).fetchall()
    }
    table_prog_ids.update(direct_ids)
    col_ident_re = _build_ident_regex([cname, db_cname])
    table_ident_re = _build_ident_regex([tname_lower, phys_lower])

    col_task_candidates: list[sqlite3.Row] = []
    if col_ident_re is not None:
        if table_prog_ids:
            pid_list = sorted(table_prog_ids)
            pid_ph = ",".join("?" for _ in pid_list)
            col_task_candidates = conn.execute(
                f"""
                SELECT t.program_id, t.task_path, t.description, t.main_table, t.sql_text,
                       p.name AS program_name
                FROM schema_program_tasks t
                LEFT JOIN schema_programs p ON p.scan_id = t.scan_id AND p.program_id = t.program_id
                WHERE t.scan_id = ? AND t.has_data_source = 1
                  AND (
                      t.program_id IN ({pid_ph})
                      OR LOWER(t.main_table) IN (?, ?)
                  )
                  AND (LOWER(t.sql_text) LIKE ? OR LOWER(t.sql_text) LIKE ?)
                ORDER BY t.program_id ASC, t.task_path ASC
                """,
                (scan_id, *pid_list, tname_lower, phys_lower, f"%{cname.lower()}%", f"%{db_cname.lower()}%"),
            ).fetchall()
        elif tname_lower or phys_lower:
            col_task_candidates = conn.execute(
                """
                SELECT t.program_id, t.task_path, t.description, t.main_table, t.sql_text,
                       p.name AS program_name
                FROM schema_program_tasks t
                LEFT JOIN schema_programs p ON p.scan_id = t.scan_id AND p.program_id = t.program_id
                WHERE t.scan_id = ? AND t.has_data_source = 1
                  AND (
                      LOWER(t.main_table) IN (?, ?)
                      OR (LENGTH(?) > 0 AND LOWER(t.sql_text) LIKE ?)
                      OR (LENGTH(?) > 0 AND LOWER(t.sql_text) LIKE ?)
                  )
                  AND (LOWER(t.sql_text) LIKE ? OR LOWER(t.sql_text) LIKE ?)
                ORDER BY t.program_id ASC, t.task_path ASC
                """,
                (
                    scan_id,
                    tname_lower,
                    phys_lower,
                    tname_lower,
                    f"%{tname_lower}%",
                    phys_lower,
                    f"%{phys_lower}%",
                    f"%{cname.lower()}%",
                    f"%{db_cname.lower()}%",
                ),
            ).fetchall()

    matched_col_tasks: list[dict[str, Any]] = []
    for r in col_task_candidates:
        sql_text = str(r["sql_text"] or "")
        if col_ident_re and not col_ident_re.search(sql_text):
            continue
        mt_low = str(r["main_table"] or "").strip().lower()
        touches_table = (
            (mt_low in (tname_lower, phys_lower) and bool(mt_low))
            or (table_ident_re is not None and bool(table_ident_re.search(sql_text)))
        )
        if not touches_table and int(r["program_id"]) not in direct_ids:
            continue
        matched_col_tasks.append(
            {
                "program_id": int(r["program_id"]),
                "program_name": str(r["program_name"] or f"Program #{r['program_id']}"),
                "task_path": str(r["task_path"] or ""),
                "task_name": str(r["description"] or r["task_path"] or ""),
            }
        )
    total_sql_tasks = len(matched_col_tasks)
    sql_tasks = matched_col_tasks[:120]

    upstream_callers, total_upstream, upstream_truncated = _compute_upstream_callers(conn, scan_id, direct_ids)
    risk = _risk_level(write_count, len(direct_programs), total_upstream)

    return {
        "target_type": "column",
        "target": {
            "table_id": int(table["id"]),
            "table_name": table["name"],
            "table_physical_name": table["physical_name"],
            **dict(col),
        },
        "risk_level": risk,
        "summary": {
            "direct_programs": len(direct_programs),
            "write_programs": write_count,
            "read_programs": len(direct_programs) - write_count,
            "connected_links": total_links,
            "sql_tasks": total_sql_tasks,
            "upstream_callers": total_upstream,
        },
        "truncated": {
            "connected_links": total_links > len(connected_links),
            "sql_tasks": total_sql_tasks > len(sql_tasks),
            "upstream_callers": upstream_truncated,
        },
        "direct_programs": direct_programs,
        "upstream_callers": upstream_callers,
        "connected_links": connected_links,
        "sql_tasks": sql_tasks,
    }
