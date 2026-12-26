# Gene - Dec, 23, 2026: Developer and admin only Dev Playbook API with sub-tasks and visual flows
import json
import re
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from ..auth import has_permission, require_menu, require_permission
# from ..database import get_db, utc_now_iso
# Gene - Dec, 25, 2026: sync dev_playbook_fts on every playbook write/subtask mutation
from ..database import get_db, rebuild_dev_playbook_fts, sync_dev_playbook_fts, utc_now_iso
from ..init_db import seed_default_dev_playbook
from ..markdown_utils import render_markdown_to_html_and_toc, slugify
from ..models.schemas import (
    DevPlaybookCreateRequest,
    DevPlaybookSubtaskCreateRequest,
    DevPlaybookSubtaskInput,
    DevPlaybookSubtaskUpdateRequest,
    DevPlaybookUpdateRequest,
)
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit

router = APIRouter(prefix="/api/v1/dev-playbook", tags=["dev-playbook"])

ALLOWED_SECTIONS = (
    "standards",
    "flows",
    "sql",
    "snippets",
    "reusable",
    "testing",
    "lessons",
    "tools",
)


def _safe_tags(raw: str | list[str] | None) -> list[str]:
    if isinstance(raw, list):
        items = raw
    else:
        try:
            parsed = json.loads(raw or "[]")
            items = parsed if isinstance(parsed, list) else []
        except (json.JSONDecodeError, TypeError):
            items = []
    out: list[str] = []
    seen: set[str] = set()
    for val in items:
        s = str(val or "").strip().lower()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _validate_diagram(diagram_kind: str, diagram_code: str) -> tuple[str, str]:
    kind = (diagram_kind or "").strip().lower()
    code = (diagram_code or "").strip()
    if not kind:
        return "", ""
    if kind not in ("workflow", "mermaid"):
        raise HTTPException(status_code=400, detail=f"Unsupported diagram kind: {kind}")
    if not code:
        return "", ""
    if kind == "workflow":
        try:
            parsed = json.loads(code)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid workflow JSON: {exc.msg}") from exc
        if not isinstance(parsed, dict) or not isinstance(parsed.get("nodes"), list):
            raise HTTPException(
                status_code=400,
                detail="Workflow diagram JSON must be an object containing a nodes list.",
            )
        # Gene - Dec, 25, 2026: reject workflow edges pointing to non-existent node IDs
        node_ids = {
            str(n.get("id") or "").strip()
            for n in parsed.get("nodes") or []
            if isinstance(n, dict) and str(n.get("id") or "").strip()
        }
        edges = parsed.get("edges") or []
        if not isinstance(edges, list):
            raise HTTPException(status_code=400, detail="Workflow diagram edges must be a list.")
        for edge in edges:
            if not isinstance(edge, dict):
                continue
            src = str(edge.get("from") or "").strip()
            dst = str(edge.get("to") or "").strip()
            if src not in node_ids or dst not in node_ids:
                raise HTTPException(
                    status_code=400,
                    detail=f"Workflow edge references missing node id (from='{src}', to='{dst}').",
                )
    return kind, code


def _render_diagram_html(diagram_kind: str, diagram_code: str) -> str:
    if not diagram_kind or not diagram_code:
        return ""
    fenced = f"```{diagram_kind}\n{diagram_code}\n```"
    html, _, _ = render_markdown_to_html_and_toc(fenced)
    return html


def _unique_slug(conn, requested: str, exclude_id: int | None = None) -> str:
    base = slugify(requested or "playbook-item")[:110]
    candidate = base
    suffix = 2
    while True:
        if exclude_id is None:
            row = conn.execute("SELECT id FROM dev_playbook_items WHERE slug = ?", (candidate,)).fetchone()
        else:
            row = conn.execute(
                "SELECT id FROM dev_playbook_items WHERE slug = ? AND id != ?",
                (candidate, exclude_id),
            ).fetchone()
        if not row:
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


def _serialize_subtask(row: Any) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "item_id": int(row["item_id"]),
        "title": str(row["title"] or ""),
        "details": str(row["details"] or ""),
        "command_hint": str(row["command_hint"] or ""),
        "is_done": bool(row["is_done"]),
        "sort_order": int(row["sort_order"] or 0),
        "created_at": str(row["created_at"] or ""),
        "updated_at": str(row["updated_at"] or ""),
    }


def _fetch_subtasks_map(conn, item_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    if not item_ids:
        return {}
    placeholders = ", ".join("?" for _ in item_ids)
    rows = conn.execute(
        f"""
        SELECT * FROM dev_playbook_subtasks
        WHERE item_id IN ({placeholders})
        ORDER BY sort_order ASC, id ASC
        """,
        tuple(item_ids),
    ).fetchall()
    grouped: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        sub = _serialize_subtask(row)
        grouped.setdefault(sub["item_id"], []).append(sub)
    return grouped


def _serialize_item(row: Any, subtasks: list[dict[str, Any]]) -> dict[str, Any]:
    content_md = str(row["content_md"] or "")
    content_html = ""
    if content_md.strip():
        content_html, _, _ = render_markdown_to_html_and_toc(content_md)
    diagram_kind = str(row["diagram_kind"] or "")
    diagram_code = str(row["diagram_code"] or "")
    done_count = sum(1 for st in subtasks if st["is_done"])
    return {
        "id": int(row["id"]),
        "slug": str(row["slug"] or ""),
        "title": str(row["title"] or ""),
        "section": str(row["section"] or "snippets"),
        "subcategory": str(row["subcategory"] or ""),
        "summary": str(row["summary"] or ""),
        "content_md": content_md,
        "content_html": content_html,
        "code_snippet": str(row["code_snippet"] or ""),
        "code_language": str(row["code_language"] or ""),
        "diagram_kind": diagram_kind,
        "diagram_code": diagram_code,
        "diagram_html": _render_diagram_html(diagram_kind, diagram_code),
        "tags": _safe_tags(row["tags_json"]),
        "is_pinned": bool(row["is_pinned"]),
        "is_builtin": bool(row["is_builtin"]),
        "sort_order": int(row["sort_order"] or 100),
        "subtasks": subtasks,
        "subtask_total": len(subtasks),
        "subtask_done": done_count,
        "created_by_name": str(row["created_by_name"] or ""),
        "updated_by_name": str(row["updated_by_name"] or ""),
        "created_at": str(row["created_at"] or ""),
        "updated_at": str(row["updated_at"] or ""),
        # Gene - Dec, 25, 2026: expose optimistic lock version on Dev Playbook items
        "edit_version": int(row["edit_version"] if "edit_version" in row.keys() and row["edit_version"] else 1),
    }


def _sync_subtasks(conn, item_id: int, subtasks: list[DevPlaybookSubtaskInput], now: str) -> None:
    existing_rows = conn.execute(
        "SELECT id, is_done FROM dev_playbook_subtasks WHERE item_id = ?",
        (item_id,),
    ).fetchall()
    existing_ids = {int(r["id"]) for r in existing_rows}
    kept_ids: set[int] = set()

    for idx, st in enumerate(subtasks):
        title = st.title.strip()
        if not title:
            continue
        order_val = st.sort_order if st.sort_order is not None else (idx + 1) * 10
        if st.id is not None and st.id in existing_ids:
            conn.execute(
                """
                UPDATE dev_playbook_subtasks
                SET title = ?, details = ?, command_hint = ?, is_done = ?, sort_order = ?, updated_at = ?
                WHERE id = ? AND item_id = ?
                """,
                (
                    title,
                    st.details.strip(),
                    st.command_hint.strip(),
                    1 if st.is_done else 0,
                    order_val,
                    now,
                    st.id,
                    item_id,
                ),
            )
            kept_ids.add(st.id)
        else:
            cur = conn.execute(
                """
                INSERT INTO dev_playbook_subtasks (
                    item_id, title, details, command_hint, is_done, sort_order, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item_id,
                    title,
                    st.details.strip(),
                    st.command_hint.strip(),
                    1 if st.is_done else 0,
                    order_val,
                    now,
                    now,
                ),
            )
            kept_ids.add(int(cur.lastrowid))

    removed_ids = existing_ids - kept_ids
    if removed_ids:
        placeholders = ", ".join("?" for _ in removed_ids)
        conn.execute(
            f"DELETE FROM dev_playbook_subtasks WHERE item_id = ? AND id IN ({placeholders})",
            (item_id, *removed_ids),
        )


@router.get("")
def list_playbook_items(
    q: str = Query(default="", max_length=150),
    section: str = Query(default="all"),
    language: str = Query(default="all"),
    pinned_only: bool = Query(default=False),
    has_diagram: bool = Query(default=False),
    has_subtasks: bool = Query(default=False),
    user=Depends(require_menu("dev_playbook")),
    conn=Depends(get_db),
):
    rows = conn.execute(
        """
        SELECT * FROM dev_playbook_items
        ORDER BY is_pinned DESC, sort_order ASC, id ASC
        """
    ).fetchall()
    ids = [int(r["id"]) for r in rows]
    subtasks_map = _fetch_subtasks_map(conn, ids)

    # Gene - Dec 26, 2026: Compute facets and filter raw DB rows BEFORE running Markdown/Bleach/BS4 HTML serialization
    section_counts: dict[str, int] = {sec: 0 for sec in ALLOWED_SECTIONS}
    lang_set: set[str] = set()
    for r in rows:
        sec = str(r["section"] or "snippets")
        if sec in section_counts:
            section_counts[sec] += 1
        lang = str(r["code_language"] or "").strip().lower()
        if lang:
            lang_set.add(lang)

    term = q.strip().lower()
    sec_filter = section.strip().lower()
    lang_filter = language.strip().lower()

    # Gene - Dec, 25, 2026: rank Dev Playbook queries via SQLite FTS5 BM25 with OR + substring fallback
    fts_rank_map: dict[int, float] = {}
    if term:
        tokens = re.findall(r"[a-zA-Z0-9_]+", term)
        if tokens:
            fts_expr = " AND ".join(f'"{t}"*' for t in tokens[:8])
            try:
                fts_rows = conn.execute(
                    """
                    SELECT CAST(item_id AS INTEGER) AS iid,
                           bm25(dev_playbook_fts, 0.0, 8.0, 4.0, 5.0, 2.0, 3.0, 6.0, 3.0) AS score
                    FROM dev_playbook_fts
                    WHERE dev_playbook_fts MATCH ?
                    ORDER BY score ASC
                    """,
                    (fts_expr,),
                ).fetchall()
                # Gene - Dec 26, 2026: Fall back to OR FTS5 match when multi-word AND yields zero hits
                if not fts_rows and len(tokens) > 1:
                    or_expr = " OR ".join(f'"{t}"*' for t in tokens[:8])
                    fts_rows = conn.execute(
                        """
                        SELECT CAST(item_id AS INTEGER) AS iid,
                               bm25(dev_playbook_fts, 0.0, 8.0, 4.0, 5.0, 2.0, 3.0, 6.0, 3.0) AS score
                        FROM dev_playbook_fts
                        WHERE dev_playbook_fts MATCH ?
                        ORDER BY score ASC
                        """,
                        (or_expr,),
                    ).fetchall()
                for fr in fts_rows:
                    fts_rank_map[int(fr["iid"])] = float(fr["score"])
            except Exception:
                fts_rank_map = {}

    matched_rows: list[Any] = []
    for r in rows:
        rid = int(r["id"])
        r_subs = subtasks_map.get(rid, [])
        if sec_filter != "all" and str(r["section"] or "snippets") != sec_filter:
            continue
        if lang_filter != "all" and str(r["code_language"] or "").strip().lower() != lang_filter:
            continue
        if pinned_only and not bool(r["is_pinned"]):
            continue
        if has_diagram and not str(r["diagram_code"] or "").strip():
            continue
        if has_subtasks and len(r_subs) == 0:
            continue
        if term:
            in_fts = rid in fts_rank_map
            if not in_fts:
                hay = " ".join(
                    [
                        str(r["title"] or ""),
                        str(r["section"] or ""),
                        str(r["subcategory"] or ""),
                        str(r["summary"] or ""),
                        str(r["content_md"] or ""),
                        str(r["code_snippet"] or ""),
                        str(r["code_language"] or ""),
                        " ".join(_safe_tags(r["tags_json"])),
                        " ".join(st["title"] + " " + st["details"] + " " + st["command_hint"] for st in r_subs),
                    ]
                ).lower()
                if term not in hay:
                    continue
        matched_rows.append(r)

    if term and fts_rank_map:
        matched_rows.sort(
            key=lambda r: (0 if int(r["id"]) in fts_rank_map else 1, fts_rank_map.get(int(r["id"]), 9999.0))
        )

    filtered = [_serialize_item(r, subtasks_map.get(int(r["id"]), [])) for r in matched_rows]

    return {
        "items": filtered,
        "total": len(filtered),
        "all_total": len(rows),
        "section_counts": section_counts,
        "languages": sorted(lang_set),
        "can_manage": has_permission(user, "dev_playbook.manage"),
    }


@router.get("/{item_id}")
def get_playbook_item(
    item_id: int,
    user=Depends(require_menu("dev_playbook")),
    conn=Depends(get_db),
):
    row = conn.execute("SELECT * FROM dev_playbook_items WHERE id = ?", (item_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Playbook item not found")
    subtasks = _fetch_subtasks_map(conn, [item_id]).get(item_id, [])
    return _serialize_item(row, subtasks)


@router.post("", status_code=201)
def create_playbook_item(
    body: DevPlaybookCreateRequest,
    request: Request,
    user=Depends(require_menu("dev_playbook")),
    _perm=Depends(require_permission("dev_playbook.manage")),
    conn=Depends(get_db),
):
    diagram_kind, diagram_code = _validate_diagram(body.diagram_kind, body.diagram_code)
    title = body.title.strip()
    slug = _unique_slug(conn, body.slug.strip() if body.slug else title)
    tags = _safe_tags(body.tags)
    actor_name = str(user.get("full_name") or user.get("email") or "").strip()
    now = utc_now_iso()

    cur = conn.execute(
        """
        INSERT INTO dev_playbook_items (
            slug, title, section, subcategory, summary, content_md,
            code_snippet, code_language, diagram_kind, diagram_code,
            tags_json, is_pinned, is_builtin, sort_order,
            created_by, created_by_name, updated_by, updated_by_name,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            slug,
            title,
            body.section,
            body.subcategory.strip(),
            body.summary.strip(),
            body.content_md,
            body.code_snippet,
            body.code_language.strip().lower(),
            diagram_kind,
            diagram_code,
            json.dumps(tags),
            1 if body.is_pinned else 0,
            body.sort_order,
            user.get("id"),
            actor_name,
            user.get("id"),
            actor_name,
            now,
            now,
        ),
    )
    item_id = int(cur.lastrowid)
    if body.subtasks:
        _sync_subtasks(conn, item_id, body.subtasks, now)
    # Gene - Dec, 25, 2026: keep dev_playbook_fts synced on create
    sync_dev_playbook_fts(conn, item_id)

    changes = compute_field_changes(
        None,
        {
            "title": title,
            "section": body.section,
            "subcategory": body.subcategory.strip(),
            "summary": body.summary.strip(),
            "code_language": body.code_language.strip().lower(),
            "diagram_kind": diagram_kind,
            "is_pinned": bool(body.is_pinned),
        },
        fields=("title", "section", "subcategory", "summary", "code_language", "diagram_kind", "is_pinned"),
        labels={
            "code_language": "Language",
            "diagram_kind": "Diagram",
            "is_pinned": "Pinned",
        },
        long_text_fields={"summary"},
    )
    log_audit(
        conn,
        action="dev_playbook.create",
        entity_type="dev_playbook",
        entity_id=item_id,
        target_label=title,
        summary=f"Created Dev Playbook item '{title}' in {body.section}",
        user=user,
        request=request,
        details={"section": body.section, "subtasks": len(body.subtasks), "changes": changes},
    )
    row = conn.execute("SELECT * FROM dev_playbook_items WHERE id = ?", (item_id,)).fetchone()
    subtasks = _fetch_subtasks_map(conn, [item_id]).get(item_id, [])
    return _serialize_item(row, subtasks)


@router.patch("/{item_id}")
def update_playbook_item(
    item_id: int,
    body: DevPlaybookUpdateRequest,
    request: Request,
    user=Depends(require_menu("dev_playbook")),
    _perm=Depends(require_permission("dev_playbook.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM dev_playbook_items WHERE id = ?", (item_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Playbook item not found")

    # Gene - Dec, 25, 2026: enforce optimistic edit version lock on Dev Playbook edits
    current_version = int(existing["edit_version"] if "edit_version" in existing.keys() and existing["edit_version"] else 1)
    if body.expected_version is not None and int(body.expected_version) != current_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Edit conflict: this playbook item was updated by another session "
                f"(server version {current_version}, your copy is version {body.expected_version})."
            ),
        )

    next_diagram_kind = body.diagram_kind if body.diagram_kind is not None else str(existing["diagram_kind"] or "")
    next_diagram_code = body.diagram_code if body.diagram_code is not None else str(existing["diagram_code"] or "")
    diagram_kind, diagram_code = _validate_diagram(next_diagram_kind, next_diagram_code)

    title = body.title.strip() if body.title is not None else str(existing["title"])
    slug = (
        _unique_slug(conn, body.slug.strip(), exclude_id=item_id)
        if body.slug is not None and body.slug.strip()
        else str(existing["slug"])
    )
    section = body.section if body.section is not None else str(existing["section"])
    subcategory = body.subcategory.strip() if body.subcategory is not None else str(existing["subcategory"])
    summary = body.summary.strip() if body.summary is not None else str(existing["summary"])
    content_md = body.content_md if body.content_md is not None else str(existing["content_md"])
    code_snippet = body.code_snippet if body.code_snippet is not None else str(existing["code_snippet"])
    code_language = (
        body.code_language.strip().lower()
        if body.code_language is not None
        else str(existing["code_language"])
    )
    tags = _safe_tags(body.tags) if body.tags is not None else _safe_tags(existing["tags_json"])
    is_pinned = (1 if body.is_pinned else 0) if body.is_pinned is not None else int(existing["is_pinned"] or 0)
    sort_order = body.sort_order if body.sort_order is not None else int(existing["sort_order"] or 100)
    actor_name = str(user.get("full_name") or user.get("email") or "").strip()
    now = utc_now_iso()

    # conn.execute(
    #     """
    #     UPDATE dev_playbook_items
    #     SET slug = ?, title = ?, section = ?, subcategory = ?, summary = ?,
    #         content_md = ?, code_snippet = ?, code_language = ?,
    #         diagram_kind = ?, diagram_code = ?, tags_json = ?,
    #         is_pinned = ?, sort_order = ?, updated_by = ?, updated_by_name = ?, updated_at = ?
    #     WHERE id = ?
    #     """,
    #     (...)
    # )
    # Gene - Dec, 25, 2026: bump edit_version and refresh FTS5 index on playbook update
    conn.execute(
        """
        UPDATE dev_playbook_items
        SET slug = ?, title = ?, section = ?, subcategory = ?, summary = ?,
            content_md = ?, code_snippet = ?, code_language = ?,
            diagram_kind = ?, diagram_code = ?, tags_json = ?,
            is_pinned = ?, sort_order = ?, updated_by = ?, updated_by_name = ?, updated_at = ?,
            edit_version = ?
        WHERE id = ?
        """,
        (
            slug,
            title,
            section,
            subcategory,
            summary,
            content_md,
            code_snippet,
            code_language,
            diagram_kind,
            diagram_code,
            json.dumps(tags),
            is_pinned,
            sort_order,
            user.get("id"),
            actor_name,
            now,
            current_version + 1,
            item_id,
        ),
    )

    if body.subtasks is not None:
        _sync_subtasks(conn, item_id, body.subtasks, now)
    sync_dev_playbook_fts(conn, item_id)

    field_changes = compute_field_changes(
        {
            "title": existing["title"],
            "section": existing["section"],
            "subcategory": existing["subcategory"],
            "summary": existing["summary"],
            "code_language": existing["code_language"],
            "diagram_kind": existing["diagram_kind"],
            "is_pinned": bool(existing["is_pinned"]),
            "content_md": existing["content_md"],
            "code_snippet": existing["code_snippet"],
        },
        {
            "title": title,
            "section": section,
            "subcategory": subcategory,
            "summary": summary,
            "code_language": code_language,
            "diagram_kind": diagram_kind,
            "is_pinned": bool(is_pinned),
            "content_md": content_md,
            "code_snippet": code_snippet,
        },
        fields=("title", "section", "subcategory", "summary", "code_language", "diagram_kind", "is_pinned", "content_md", "code_snippet"),
        labels={
            "code_language": "Language",
            "diagram_kind": "Diagram",
            "is_pinned": "Pinned",
            "content_md": "Notes",
            "code_snippet": "Code Snippet",
        },
        long_text_fields={"summary", "content_md", "code_snippet"},
    )
    log_audit(
        conn,
        action="dev_playbook.update",
        entity_type="dev_playbook",
        entity_id=item_id,
        target_label=title,
        summary=format_changes_summary(f"Updated Dev Playbook item '{title}'", field_changes),
        user=user,
        request=request,
        details={"section": section, "changes": field_changes},
    )
    row = conn.execute("SELECT * FROM dev_playbook_items WHERE id = ?", (item_id,)).fetchone()
    subtasks = _fetch_subtasks_map(conn, [item_id]).get(item_id, [])
    return _serialize_item(row, subtasks)


@router.delete("/{item_id}")
def delete_playbook_item(
    item_id: int,
    request: Request,
    user=Depends(require_menu("dev_playbook")),
    _perm=Depends(require_permission("dev_playbook.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM dev_playbook_items WHERE id = ?", (item_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Playbook item not found")

    conn.execute("DELETE FROM dev_playbook_items WHERE id = ?", (item_id,))
    # Gene - Dec, 25, 2026: remove deleted playbook item from FTS5 index
    sync_dev_playbook_fts(conn, item_id)
    log_audit(
        conn,
        action="dev_playbook.delete",
        entity_type="dev_playbook",
        entity_id=item_id,
        target_label=str(existing["title"]),
        summary=f"Deleted Dev Playbook item '{existing['title']}'",
        user=user,
        request=request,
        details={"section": existing["section"], "slug": existing["slug"]},
    )
    return {"deleted": True, "id": item_id}


@router.post("/{item_id}/subtasks", status_code=201)
def create_subtask(
    item_id: int,
    body: DevPlaybookSubtaskCreateRequest,
    request: Request,
    user=Depends(require_menu("dev_playbook")),
    _perm=Depends(require_permission("dev_playbook.manage")),
    conn=Depends(get_db),
):
    item = conn.execute("SELECT id, title FROM dev_playbook_items WHERE id = ?", (item_id,)).fetchone()
    if not item:
        raise HTTPException(status_code=404, detail="Playbook item not found")

    if body.sort_order is not None:
        sort_order = body.sort_order
    else:
        max_row = conn.execute(
            "SELECT COALESCE(MAX(sort_order), 0) FROM dev_playbook_subtasks WHERE item_id = ?",
            (item_id,),
        ).fetchone()
        sort_order = int(max_row[0] or 0) + 10

    now = utc_now_iso()
    title = body.title.strip()
    cur = conn.execute(
        """
        INSERT INTO dev_playbook_subtasks (
            item_id, title, details, command_hint, is_done, sort_order, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (item_id, title, body.details.strip(), body.command_hint.strip(), 1 if body.is_done else 0, sort_order, now, now),
    )
    # Gene - Dec 26, 2026: Increment parent edit_version whenever subtasks mutate so concurrent modal saves cannot wipe new subtasks
    conn.execute(
        "UPDATE dev_playbook_items SET updated_at = ?, edit_version = COALESCE(edit_version, 1) + 1 WHERE id = ?",
        (now, item_id),
    )
    sync_dev_playbook_fts(conn, item_id)
    row = conn.execute("SELECT * FROM dev_playbook_subtasks WHERE id = ?", (cur.lastrowid,)).fetchone()
    log_audit(
        conn,
        action="dev_playbook.subtask_create",
        entity_type="dev_playbook",
        entity_id=item_id,
        target_label=str(item["title"]),
        summary=f"Added sub-task '{title}' to '{item['title']}'",
        user=user,
        request=request,
        details={"subtask_id": int(cur.lastrowid), "title": title},
    )
    return _serialize_subtask(row)


@router.patch("/{item_id}/subtasks/{subtask_id}")
def update_subtask(
    item_id: int,
    subtask_id: int,
    body: DevPlaybookSubtaskUpdateRequest,
    request: Request,
    user=Depends(require_menu("dev_playbook")),
    _perm=Depends(require_permission("dev_playbook.manage")),
    conn=Depends(get_db),
):
    item = conn.execute("SELECT id, title FROM dev_playbook_items WHERE id = ?", (item_id,)).fetchone()
    if not item:
        raise HTTPException(status_code=404, detail="Playbook item not found")
    existing = conn.execute(
        "SELECT * FROM dev_playbook_subtasks WHERE id = ? AND item_id = ?",
        (subtask_id, item_id),
    ).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Sub-task not found")

    title = body.title.strip() if body.title is not None else str(existing["title"])
    details = body.details.strip() if body.details is not None else str(existing["details"])
    command_hint = (
        body.command_hint.strip()
        if body.command_hint is not None
        else str(existing["command_hint"])
    )
    is_done = (1 if body.is_done else 0) if body.is_done is not None else int(existing["is_done"] or 0)
    sort_order = body.sort_order if body.sort_order is not None else int(existing["sort_order"] or 0)
    now = utc_now_iso()

    conn.execute(
        """
        UPDATE dev_playbook_subtasks
        SET title = ?, details = ?, command_hint = ?, is_done = ?, sort_order = ?, updated_at = ?
        WHERE id = ? AND item_id = ?
        """,
        (title, details, command_hint, is_done, sort_order, now, subtask_id, item_id),
    )
    # Gene - Dec 26, 2026: Increment parent edit_version on subtask updates
    conn.execute(
        "UPDATE dev_playbook_items SET updated_at = ?, edit_version = COALESCE(edit_version, 1) + 1 WHERE id = ?",
        (now, item_id),
    )
    sync_dev_playbook_fts(conn, item_id)
    row = conn.execute("SELECT * FROM dev_playbook_subtasks WHERE id = ?", (subtask_id,)).fetchone()
    log_audit(
        conn,
        action="dev_playbook.subtask_update",
        entity_type="dev_playbook",
        entity_id=item_id,
        target_label=str(item["title"]),
        summary=f"Updated sub-task '{title}' ({'done' if is_done else 'open'}) on '{item['title']}'",
        user=user,
        request=request,
        details={"subtask_id": subtask_id, "is_done": bool(is_done)},
    )
    return _serialize_subtask(row)


@router.delete("/{item_id}/subtasks/{subtask_id}")
def delete_subtask(
    item_id: int,
    subtask_id: int,
    request: Request,
    user=Depends(require_menu("dev_playbook")),
    _perm=Depends(require_permission("dev_playbook.manage")),
    conn=Depends(get_db),
):
    item = conn.execute("SELECT id, title FROM dev_playbook_items WHERE id = ?", (item_id,)).fetchone()
    if not item:
        raise HTTPException(status_code=404, detail="Playbook item not found")
    existing = conn.execute(
        "SELECT id, title FROM dev_playbook_subtasks WHERE id = ? AND item_id = ?",
        (subtask_id, item_id),
    ).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Sub-task not found")
    now = utc_now_iso()
    conn.execute("DELETE FROM dev_playbook_subtasks WHERE id = ? AND item_id = ?", (subtask_id, item_id))
    # Gene - Dec 26, 2026: Increment parent edit_version on subtask deletion
    conn.execute(
        "UPDATE dev_playbook_items SET updated_at = ?, edit_version = COALESCE(edit_version, 1) + 1 WHERE id = ?",
        (now, item_id),
    )
    sync_dev_playbook_fts(conn, item_id)
    log_audit(
        conn,
        action="dev_playbook.subtask_delete",
        entity_type="dev_playbook",
        entity_id=item_id,
        target_label=str(item["title"]),
        summary=f"Deleted sub-task '{existing['title']}' from '{item['title']}'",
        user=user,
        request=request,
        details={"subtask_id": subtask_id},
    )
    return {"deleted": True, "id": subtask_id}


@router.post("/{item_id}/subtasks/reset")
def reset_subtasks(
    item_id: int,
    request: Request,
    user=Depends(require_menu("dev_playbook")),
    _perm=Depends(require_permission("dev_playbook.manage")),
    conn=Depends(get_db),
):
    item = conn.execute("SELECT id, title FROM dev_playbook_items WHERE id = ?", (item_id,)).fetchone()
    if not item:
        raise HTTPException(status_code=404, detail="Playbook item not found")
    now = utc_now_iso()
    cur = conn.execute(
        "UPDATE dev_playbook_subtasks SET is_done = 0, updated_at = ? WHERE item_id = ?",
        (now, item_id),
    )
    # Gene - Dec 26, 2026: Increment parent edit_version on subtask checklist reset
    conn.execute(
        "UPDATE dev_playbook_items SET updated_at = ?, edit_version = COALESCE(edit_version, 1) + 1 WHERE id = ?",
        (now, item_id),
    )
    log_audit(
        conn,
        action="dev_playbook.subtasks_reset",
        entity_type="dev_playbook",
        entity_id=item_id,
        target_label=str(item["title"]),
        summary=f"Reset checklist progress on '{item['title']}'",
        user=user,
        request=request,
        details={"reset_count": cur.rowcount},
    )
    return {"reset": True, "item_id": item_id, "count": cur.rowcount}


@router.post("/reseed-missing")
def reseed_missing_defaults(
    request: Request,
    user=Depends(require_menu("dev_playbook")),
    _perm=Depends(require_permission("dev_playbook.manage")),
    conn=Depends(get_db),
):
    now = utc_now_iso()
    res = seed_default_dev_playbook(conn, now, admin_id=user.get("id"), only_missing=True)
    rebuild_dev_playbook_fts(conn)
    added = int(res.get("seeded") or 0)
    skipped = int(res.get("existing") or 0)
    log_audit(
        conn,
        action="dev_playbook.reseed",
        entity_type="dev_playbook",
        entity_id="defaults",
        target_label="Built-in Playbook Defaults",
        summary=f"Restored {added} missing built-in Dev Playbook item(s)",
        user=user,
        request=request,
        details={"added": added, "existing": skipped},
    )
    return {"added": added, "skipped": skipped}
