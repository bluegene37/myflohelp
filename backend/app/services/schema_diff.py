# Gene - Dec, 25, 2026: Compact zlib-compressed scan digests and side-by-side schema diff engine
from __future__ import annotations

import json
import sqlite3
from typing import Any
import zlib
from ..database import utc_now_iso


def _unique_table_key(
    tables_map: dict[str, dict[str, Any]],
    table_name: str,
    xml_id: Any,
    fallback_id: Any,
) -> str:
    # Gene - Dec 26, 2026: Disambiguate duplicate table names deterministically instead of overwriting earlier entries
    base = table_name.lower()
    if base not in tables_map:
        return base
    suffix = f"#{xml_id}" if xml_id is not None else f"#{fallback_id}"
    candidate = f"{base}{suffix}"
    n = 2
    while candidate in tables_map:
        candidate = f"{base}{suffix}_{n}"
        n += 1
    return candidate


def build_digest_from_scan(conn: sqlite3.Connection, scan_id: int) -> dict[str, Any]:
    """Build a compact structural digest from a stored schema_scans record."""
    scan = conn.execute("SELECT * FROM schema_scans WHERE id = ?", (scan_id,)).fetchone()
    if not scan:
        raise ValueError("Scan not found")

    tables_rows = conn.execute(
        """
        SELECT id, xml_id, name, physical_name, folder_name, sql_schema, in_xml, in_sql
        FROM schema_tables
        WHERE scan_id = ?
        ORDER BY CASE WHEN xml_id IS NULL THEN 1 ELSE 0 END, xml_id ASC, id ASC
        """,
        (scan_id,),
    ).fetchall()
    table_name_by_id: dict[int, str] = {}
    table_key_by_id: dict[int, str] = {}
    tables_map: dict[str, dict[str, Any]] = {}
    for t in tables_rows:
        tname = str(t["name"] or "")
        tid = int(t["id"])
        key = _unique_table_key(tables_map, tname, t["xml_id"], tid)
        table_name_by_id[tid] = tname
        table_key_by_id[tid] = key
        tables_map[key] = {
            "name": tname,
            "physical_name": str(t["physical_name"] or ""),
            "folder_name": str(t["folder_name"] or ""),
            "sql_schema": str(t["sql_schema"] or ""),
            "in_xml": bool(t["in_xml"]),
            "in_sql": bool(t["in_sql"]),
            "columns": {},
            "indexes": {},
        }

    for c in conn.execute(
        """
        SELECT table_id, name, db_column_name, data_type, sql_data_type, nullable, is_pk_xml, is_pk_sql, is_fk_sql
        FROM schema_columns WHERE scan_id = ?
        """,
        (scan_id,),
    ).fetchall():
        tkey = table_key_by_id.get(int(c["table_id"]), "")
        if not tkey:
            continue
        tentry = tables_map.get(tkey)
        if not tentry:
            continue
        cname = str(c["name"] or "")
        tentry["columns"][cname.lower()] = {
            "name": cname,
            "db_column_name": str(c["db_column_name"] or ""),
            "data_type": str(c["data_type"] or ""),
            "sql_data_type": str(c["sql_data_type"] or ""),
            "nullable": bool(c["nullable"]),
            "is_pk": bool(c["is_pk_xml"] or c["is_pk_sql"]),
            "is_fk": bool(c["is_fk_sql"]),
        }

    for idx in conn.execute(
        """
        SELECT table_id, name, is_primary, is_unique, columns_json
        FROM schema_indexes WHERE scan_id = ?
        """,
        (scan_id,),
    ).fetchall():
        tkey = table_key_by_id.get(int(idx["table_id"]), "")
        tentry = tables_map.get(tkey) if tkey else None
        if not tentry:
            continue
        iname = str(idx["name"] or "")
        try:
            raw_cols = json.loads(idx["columns_json"] or "[]")
            col_names = [
                str(ic.get("name") if isinstance(ic, dict) else ic) for ic in raw_cols
            ]
        except (TypeError, json.JSONDecodeError):
            col_names = []
        tentry["indexes"][iname.lower()] = {
            "name": iname,
            "is_primary": bool(idx["is_primary"]),
            "is_unique": bool(idx["is_unique"]),
            "columns": col_names,
        }

    programs_map: dict[str, dict[str, Any]] = {}
    for p in conn.execute(
        """
        SELECT program_id, name, public_name, folder_name, task_type, table_count, link_count, sql_task_count
        FROM schema_programs WHERE scan_id = ?
        """,
        (scan_id,),
    ).fetchall():
        pid = int(p["program_id"])
        programs_map[str(pid)] = {
            "program_id": pid,
            "name": str(p["name"] or ""),
            "public_name": str(p["public_name"] or ""),
            "folder_name": str(p["folder_name"] or ""),
            "task_type": str(p["task_type"] or ""),
            "table_count": int(p["table_count"] or 0),
            "link_count": int(p["link_count"] or 0),
            "sql_task_count": int(p["sql_task_count"] or 0),
        }

    links_set: set[str] = set()
    # for l in conn.execute(
    #     """
    #     SELECT from_table_id, from_column_name, to_table_id, to_column_name, link_type
    #     FROM schema_links WHERE scan_id = ?
    #     """,
    #     (scan_id,),
    # ).fetchall():
    # Gene - Dec, 25, 2026: match actual schema_links columns (from_col_name, to_col_name, link_origin)
    for l in conn.execute(
        """
        SELECT from_table_id, from_col_name, to_table_id, to_col_name, link_origin
        FROM schema_links WHERE scan_id = ?
        """,
        (scan_id,),
    ).fetchall():
        ft = table_name_by_id.get(int(l["from_table_id"]), "")
        tt = table_name_by_id.get(int(l["to_table_id"]), "")
        if ft and tt:
            links_set.add(
                f"{ft}.{l['from_col_name']} -> {tt}.{l['to_col_name']} ({l['link_origin']})"
            )

    return {
        "meta": {
            "scan_id": scan_id,
            "source_dir": str(scan["source_dir"] or ""),
            "sql_server": str(scan["sql_server"] or ""),
            "sql_database": str(scan["sql_database"] or ""),
            "created_at": str(scan["created_at"] or ""),
        },
        "tables": tables_map,
        "programs": programs_map,
        "links": sorted(links_set),
    }


def build_digest_from_payload(payload: dict[str, Any], label: str = "Uploaded Snapshot") -> dict[str, Any]:
    """Build a structural digest directly from a raw scanner or exported snapshot JSON payload."""
    tables_map: dict[str, dict[str, Any]] = {}
    name_by_xml: dict[int, str] = {}
    sorted_tables = sorted(
        enumerate(payload.get("tables") or []),
        key=lambda item: (1 if item[1].get("xml_id") is None else 0, int(item[1].get("xml_id") or 0), item[0]),
    )
    for pos_idx, t in sorted_tables:
        tname = str(t.get("name") or "")
        if not tname:
            continue
        if t.get("xml_id") is not None:
            name_by_xml[int(t["xml_id"])] = tname
        cols_map: dict[str, dict[str, Any]] = {}
        for c in t.get("columns") or []:
            cname = str(c.get("name") or "")
            if not cname:
                continue
            cols_map[cname.lower()] = {
                "name": cname,
                "db_column_name": str(c.get("db_column_name") or ""),
                "data_type": str(c.get("data_type") or ""),
                "sql_data_type": str(c.get("sql_data_type") or ""),
                # Gene - Dec 26, 2026: Align payload default nullable=False with DB schema_columns default 0
                "nullable": bool(c.get("nullable", False)),
                "is_pk": bool(c.get("is_pk_xml") or c.get("is_pk_sql")),
                "is_fk": bool(c.get("is_fk_sql")),
            }
        idxs_map: dict[str, dict[str, Any]] = {}
        for idx in t.get("indexes") or []:
            iname = str(idx.get("name") or "")
            if not iname:
                continue
            raw_cols = idx.get("columns") or []
            col_names = [
                str(ic.get("name") if isinstance(ic, dict) else ic) for ic in raw_cols
            ]
            idxs_map[iname.lower()] = {
                "name": iname,
                "is_primary": bool(idx.get("is_primary")),
                "is_unique": bool(idx.get("is_unique")),
                "columns": col_names,
            }
        tkey = _unique_table_key(tables_map, tname, t.get("xml_id"), pos_idx)
        tables_map[tkey] = {
            "name": tname,
            "physical_name": str(t.get("physical_name") or ""),
            "folder_name": str(t.get("folder_name") or ""),
            "sql_schema": str(t.get("sql_schema") or ""),
            "in_xml": bool(t.get("in_xml", True)),
            "in_sql": bool(t.get("in_sql", False)),
            "columns": cols_map,
            "indexes": idxs_map,
        }

    programs_map: dict[str, dict[str, Any]] = {}
    for p in payload.get("programs") or []:
        if p.get("program_id") is None:
            continue
        pid = int(p["program_id"])
        programs_map[str(pid)] = {
            "program_id": pid,
            "name": str(p.get("name") or ""),
            "public_name": str(p.get("public_name") or ""),
            "folder_name": str(p.get("folder_name") or ""),
            "task_type": str(p.get("task_type") or ""),
            "table_count": int(p.get("table_count") or 0),
            "link_count": int(p.get("link_count") or 0),
            "sql_task_count": int(p.get("sql_task_count") or 0),
        }

    links_set: set[str] = set()
    for l in payload.get("links") or []:
        ft = (
            str(l.get("from_table") or l.get("from_table_name") or "")
            or (name_by_xml.get(int(l["from_table_xml_id"]), "") if l.get("from_table_xml_id") is not None else "")
        )
        tt = (
            str(l.get("to_table") or l.get("to_table_name") or "")
            or (name_by_xml.get(int(l["to_table_xml_id"]), "") if l.get("to_table_xml_id") is not None else "")
        )
        fc = str(l.get("from_column") or l.get("from_col_name") or l.get("from_column_name") or "")
        tc = str(l.get("to_column") or l.get("to_col_name") or l.get("to_column_name") or "")
        origin = str(l.get("link_origin") or l.get("link_type") or "unipaas")
        if ft and tt:
            links_set.add(f"{ft}.{fc} -> {tt}.{tc} ({origin})")

    return {
        "meta": {
            "scan_id": None,
            "label": label,
            "source_dir": str(payload.get("source_dir") or ""),
            "sql_server": str(payload.get("sql_server") or ""),
            "sql_database": str(payload.get("sql_database") or ""),
            "created_at": str(payload.get("created_at") or ""),
        },
        "tables": tables_map,
        "programs": programs_map,
        "links": sorted(links_set),
    }


def save_scan_digest(
    conn: sqlite3.Connection,
    scan_id: int,
    *,
    label: str = "",
    keep_latest: int = 10,
) -> int:
    """Persist a zlib-compressed digest for scan_id and prune older digests beyond keep_latest."""
    digest = build_digest_from_scan(conn, scan_id)
    meta = digest["meta"]
    raw_bytes = json.dumps(digest, separators=(",", ":")).encode("utf-8")
    compressed = zlib.compress(raw_bytes, level=6)
    now = utc_now_iso()
    final_label = label.strip() or (meta["source_dir"].replace("\\", "/").rstrip("/").split("/")[-1] if meta["source_dir"] else f"Scan #{scan_id}")
    cur = conn.execute(
        """
        INSERT INTO schema_scan_digests (
            scan_id, label, source_dir, sql_server, sql_database,
            tables_count, programs_count, links_count, digest_zlib, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            scan_id,
            final_label[:160],
            meta["source_dir"],
            meta["sql_server"],
            meta["sql_database"],
            len(digest["tables"]),
            len(digest["programs"]),
            len(digest["links"]),
            compressed,
            now,
        ),
    )
    digest_id = int(cur.lastrowid)
    conn.execute(
        """
        DELETE FROM schema_scan_digests
        WHERE id NOT IN (SELECT id FROM schema_scan_digests ORDER BY id DESC LIMIT ?)
        """,
        (keep_latest,),
    )
    return digest_id


def list_scan_digests(conn: sqlite3.Connection, limit: int = 10) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT id, scan_id, label, source_dir, sql_server, sql_database,
               tables_count, programs_count, links_count, length(digest_zlib) AS digest_bytes, created_at
        FROM schema_scan_digests
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


def load_scan_digest(conn: sqlite3.Connection, digest_id: int) -> tuple[dict[str, Any], dict[str, Any]] | None:
    row = conn.execute("SELECT * FROM schema_scan_digests WHERE id = ?", (digest_id,)).fetchone()
    if not row:
        return None
    digest = json.loads(zlib.decompress(row["digest_zlib"]).decode("utf-8"))
    info = {
        "id": int(row["id"]),
        "scan_id": row["scan_id"],
        "label": row["label"],
        "source_dir": row["source_dir"],
        "sql_server": row["sql_server"],
        "sql_database": row["sql_database"],
        "tables_count": int(row["tables_count"]),
        "programs_count": int(row["programs_count"]),
        "links_count": int(row["links_count"]),
        "created_at": row["created_at"],
    }
    return info, digest


def compute_schema_diff(from_digest: dict[str, Any], to_digest: dict[str, Any]) -> dict[str, Any]:
    """Compare two structural schema digests and return added/removed/changed tables, columns, indexes, programs, and links."""
    from_tables = from_digest.get("tables") or {}
    to_tables = to_digest.get("tables") or {}

    tables_added = [
        {
            "name": t["name"],
            "physical_name": t["physical_name"],
            "folder_name": t["folder_name"],
            "column_count": len(t.get("columns") or {}),
        }
        for k, t in sorted(to_tables.items())
        if k not in from_tables
    ]
    tables_removed = [
        {
            "name": t["name"],
            "physical_name": t["physical_name"],
            "folder_name": t["folder_name"],
            "column_count": len(t.get("columns") or {}),
        }
        for k, t in sorted(from_tables.items())
        if k not in to_tables
    ]

    cols_added: list[dict[str, Any]] = []
    cols_removed: list[dict[str, Any]] = []
    cols_modified: list[dict[str, Any]] = []
    idxs_added: list[dict[str, Any]] = []
    idxs_removed: list[dict[str, Any]] = []
    idxs_modified: list[dict[str, Any]] = []

    for k in sorted(set(from_tables.keys()) & set(to_tables.keys())):
        ft = from_tables[k]
        tt = to_tables[k]
        tname = tt["name"]
        fcols = ft.get("columns") or {}
        tcols = tt.get("columns") or {}

        for ck, col in sorted(tcols.items()):
            if ck not in fcols:
                cols_added.append(
                    {
                        "table_name": tname,
                        "column_name": col["name"],
                        "data_type": col["sql_data_type"] or col["data_type"],
                    }
                )
            else:
                prev = fcols[ck]
                changes: list[str] = []
                if (prev.get("sql_data_type") or prev.get("data_type")) != (col.get("sql_data_type") or col.get("data_type")):
                    changes.append(
                        f"type {prev.get('sql_data_type') or prev.get('data_type')} -> {col.get('sql_data_type') or col.get('data_type')}"
                    )
                if bool(prev.get("nullable")) != bool(col.get("nullable")):
                    changes.append(f"nullable {prev.get('nullable')} -> {col.get('nullable')}")
                if bool(prev.get("is_pk")) != bool(col.get("is_pk")):
                    changes.append(f"PK {prev.get('is_pk')} -> {col.get('is_pk')}")
                if bool(prev.get("is_fk")) != bool(col.get("is_fk")):
                    changes.append(f"FK {prev.get('is_fk')} -> {col.get('is_fk')}")
                if changes:
                    cols_modified.append(
                        {
                            "table_name": tname,
                            "column_name": col["name"],
                            "changes": changes,
                        }
                    )

        for ck, col in sorted(fcols.items()):
            if ck not in tcols:
                cols_removed.append(
                    {
                        "table_name": tname,
                        "column_name": col["name"],
                        "data_type": col["sql_data_type"] or col["data_type"],
                    }
                )

        fidxs = ft.get("indexes") or {}
        tidxs = tt.get("indexes") or {}
        for ik, idx in sorted(tidxs.items()):
            if ik not in fidxs:
                idxs_added.append({"table_name": tname, "index_name": idx["name"], "columns": idx.get("columns") or []})
            else:
                # Gene - Dec 26, 2026: Detect modified index definitions (columns, PK, uniqueness)
                prev_idx = fidxs[ik]
                idx_changes: list[str] = []
                prev_cols = [str(c) for c in (prev_idx.get("columns") or [])]
                curr_cols = [str(c) for c in (idx.get("columns") or [])]
                if [c.lower() for c in prev_cols] != [c.lower() for c in curr_cols]:
                    idx_changes.append(f"columns ({', '.join(prev_cols)}) -> ({', '.join(curr_cols)})")
                if bool(prev_idx.get("is_primary")) != bool(idx.get("is_primary")):
                    idx_changes.append(f"PK {bool(prev_idx.get('is_primary'))} -> {bool(idx.get('is_primary'))}")
                if bool(prev_idx.get("is_unique")) != bool(idx.get("is_unique")):
                    idx_changes.append(f"unique {bool(prev_idx.get('is_unique'))} -> {bool(idx.get('is_unique'))}")
                if idx_changes:
                    idxs_modified.append(
                        {
                            "table_name": tname,
                            "index_name": idx["name"],
                            "columns": curr_cols,
                            "changes": idx_changes,
                        }
                    )
        for ik, idx in sorted(fidxs.items()):
            if ik not in tidxs:
                idxs_removed.append({"table_name": tname, "index_name": idx["name"], "columns": idx.get("columns") or []})

    from_progs = from_digest.get("programs") or {}
    to_progs = to_digest.get("programs") or {}
    progs_added = [
        {"program_id": p["program_id"], "name": p["name"], "folder_name": p["folder_name"]}
        for k, p in sorted(to_progs.items(), key=lambda kv: int(kv[1]["program_id"]))
        if k not in from_progs
    ]
    progs_removed = [
        {"program_id": p["program_id"], "name": p["name"], "folder_name": p["folder_name"]}
        for k, p in sorted(from_progs.items(), key=lambda kv: int(kv[1]["program_id"]))
        if k not in to_progs
    ]
    # Gene - Dec 26, 2026: Detect modified programs (renames, folder moves, table/link/SQL task count drift)
    progs_modified: list[dict[str, Any]] = []
    for k in sorted(set(from_progs.keys()) & set(to_progs.keys()), key=lambda pk: int(to_progs[pk]["program_id"])):
        fp = from_progs[k]
        tp = to_progs[k]
        p_changes: list[str] = []
        if str(fp.get("name") or "") != str(tp.get("name") or ""):
            p_changes.append(f"name '{fp.get('name')}' -> '{tp.get('name')}'")
        if str(fp.get("public_name") or "") != str(tp.get("public_name") or ""):
            p_changes.append(f"public_name '{fp.get('public_name')}' -> '{tp.get('public_name')}'")
        if str(fp.get("folder_name") or "") != str(tp.get("folder_name") or ""):
            p_changes.append(f"folder '{fp.get('folder_name')}' -> '{tp.get('folder_name')}'")
        if int(fp.get("table_count") or 0) != int(tp.get("table_count") or 0):
            p_changes.append(f"tables {int(fp.get('table_count') or 0)} -> {int(tp.get('table_count') or 0)}")
        if int(fp.get("link_count") or 0) != int(tp.get("link_count") or 0):
            p_changes.append(f"links {int(fp.get('link_count') or 0)} -> {int(tp.get('link_count') or 0)}")
        if int(fp.get("sql_task_count") or 0) != int(tp.get("sql_task_count") or 0):
            p_changes.append(f"SQL tasks {int(fp.get('sql_task_count') or 0)} -> {int(tp.get('sql_task_count') or 0)}")
        if p_changes:
            progs_modified.append(
                {
                    "program_id": tp["program_id"],
                    "name": tp["name"],
                    "folder_name": tp["folder_name"],
                    "changes": p_changes,
                }
            )

    from_links = set(from_digest.get("links") or [])
    to_links = set(to_digest.get("links") or [])
    links_added = sorted(to_links - from_links)
    links_removed = sorted(from_links - to_links)

    return {
        "summary": {
            "tables_added": len(tables_added),
            "tables_removed": len(tables_removed),
            "columns_added": len(cols_added),
            "columns_removed": len(cols_removed),
            "columns_modified": len(cols_modified),
            "indexes_added": len(idxs_added),
            "indexes_removed": len(idxs_removed),
            "indexes_modified": len(idxs_modified),
            "programs_added": len(progs_added),
            "programs_removed": len(progs_removed),
            "programs_modified": len(progs_modified),
            "links_added": len(links_added),
            "links_removed": len(links_removed),
        },
        "truncated": {
            "tables_added": len(tables_added) > 200,
            "tables_removed": len(tables_removed) > 200,
            "columns_added": len(cols_added) > 300,
            "columns_removed": len(cols_removed) > 300,
            "columns_modified": len(cols_modified) > 300,
            "indexes_added": len(idxs_added) > 200,
            "indexes_removed": len(idxs_removed) > 200,
            "indexes_modified": len(idxs_modified) > 200,
            "programs_added": len(progs_added) > 300,
            "programs_removed": len(progs_removed) > 300,
            "programs_modified": len(progs_modified) > 300,
            "links_added": len(links_added) > 300,
            "links_removed": len(links_removed) > 300,
        },
        "tables": {"added": tables_added[:200], "removed": tables_removed[:200]},
        "columns": {"added": cols_added[:300], "removed": cols_removed[:300], "modified": cols_modified[:300]},
        "indexes": {"added": idxs_added[:200], "removed": idxs_removed[:200], "modified": idxs_modified[:200]},
        "programs": {"added": progs_added[:300], "removed": progs_removed[:300], "modified": progs_modified[:300]},
        "links": {"added": links_added[:300], "removed": links_removed[:300]},
    }
