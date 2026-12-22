# Gene - Dec 22, 2026: Developer and admin only Release Notes & Changelog API
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from ..auth import has_permission, require_menu, require_permission
from ..config import get_settings
from ..database import get_db, utc_now_iso
from ..models.schemas import ReleaseNoteCreateRequest, ReleaseNoteUpdateRequest
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit

router = APIRouter(prefix="/api/v1/release-notes", tags=["release-notes"])

CHANGELOG_FILE = Path(__file__).resolve().parents[2] / "assets" / "changelog.json"
ALLOWED_CHANGE_TAGS = ("feature", "performance", "ux", "fix", "security", "infra")
_changelog_cache: dict[str, Any] = {"mtime_ns": None, "items": []}


def _normalize_version_key(version: str | None) -> str:
    raw = str(version or "").strip()
    if raw.lower().startswith("v") and len(raw) > 1 and raw[1].isdigit():
        raw = raw[1:]
    return raw.lower()


def _parse_version_tuple(version_key: str) -> tuple[int, int, int, int]:
    if version_key == "unreleased":
        return (0, 0, 0, 0)
    match = re.match(r"^(\d+)(?:\.(\d+))?(?:\.(\d+))?", version_key)
    if match:
        major = int(match.group(1) or 0)
        minor = int(match.group(2) or 0)
        patch = int(match.group(3) or 0)
        return (1, -major, -minor, -patch)
    return (2, 0, 0, 0)


def _date_sort_int(release_date: str | None) -> int:
    digits = re.sub(r"\D+", "", str(release_date or "")[:10])
    if len(digits) == 8:
        return int(digits)
    return 0


def _sort_key(item: dict[str, Any]) -> tuple:
    ver_key = _normalize_version_key(item.get("version"))
    return (
        0 if item.get("is_pinned") else 1,
        *_parse_version_tuple(ver_key),
        -_date_sort_int(item.get("release_date")),
        -(int(item.get("id") or 0)),
        ver_key,
    )


def _safe_changes_list(raw: Any) -> list[dict[str, str]]:
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw or "[]")
        except (json.JSONDecodeError, TypeError):
            return []
    elif isinstance(raw, list):
        parsed = raw
    else:
        return []
    out: list[dict[str, str]] = []
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        text = str(entry.get("text") or "").strip()
        if not text:
            continue
        tag = str(entry.get("tag") or "feature").strip().lower()
        if tag not in ALLOWED_CHANGE_TAGS:
            tag = "feature"
        out.append({"tag": tag, "text": text})
    return out


def _load_shipped_changelog() -> list[dict[str, Any]]:
    if not CHANGELOG_FILE.is_file():
        return []
    try:
        stat = CHANGELOG_FILE.stat()
        mtime_ns = stat.st_mtime_ns
        if _changelog_cache["mtime_ns"] == mtime_ns:
            return list(_changelog_cache["items"])
        raw = json.loads(CHANGELOG_FILE.read_text(encoding="utf-8"))
        releases = raw.get("releases") if isinstance(raw, dict) else []
        if not isinstance(releases, list):
            releases = []
        parsed_items: list[dict[str, Any]] = []
        for idx, rel in enumerate(releases):
            if not isinstance(rel, dict):
                continue
            ver = str(rel.get("version") or "").strip()
            title = str(rel.get("title") or "").strip()
            if not ver or not title:
                continue
            parsed_items.append(
                {
                    "id": None,
                    "key": f"git:{_normalize_version_key(ver)}:{idx}",
                    "version": ver,
                    "title": title,
                    "release_date": str(rel.get("release_date") or "").strip(),
                    "commit_sha": str(rel.get("commit_sha") or "").strip(),
                    "entry_type": str(rel.get("entry_type") or "release").strip().lower(),
                    "summary": str(rel.get("summary") or "").strip(),
                    "changes": _safe_changes_list(rel.get("changes")),
                    "deploy_notes": str(rel.get("deploy_notes") or "").strip(),
                    "is_pinned": False,
                    "source": "git",
                    "editable": False,
                    "overrides_git": False,
                    "build_number": rel.get("build_number"),
                    "created_by_name": "",
                    "created_at": "",
                    "updated_at": "",
                }
            )
        _changelog_cache["mtime_ns"] = mtime_ns
        _changelog_cache["items"] = parsed_items
        return list(parsed_items)
    except Exception:
        return []


def _serialize_db_row(row: Any, git_version_keys: set[str], current_ver_key: str) -> dict[str, Any]:
    ver = str(row["version"] or "").strip()
    ver_key = _normalize_version_key(ver)
    return {
        "id": int(row["id"]),
        "key": f"studio:{row['id']}",
        "version": ver,
        "title": str(row["title"] or "").strip(),
        "release_date": str(row["release_date"] or "").strip(),
        "commit_sha": str(row["commit_sha"] or "").strip(),
        "entry_type": str(row["entry_type"] or "release").strip().lower(),
        "summary": str(row["summary"] or "").strip(),
        "changes": _safe_changes_list(row["changes_json"]),
        "deploy_notes": str(row["deploy_notes"] or "").strip(),
        "is_pinned": bool(row["is_pinned"]),
        "source": "studio",
        "editable": True,
        "overrides_git": ver_key in git_version_keys,
        "is_current": bool(current_ver_key and ver_key == current_ver_key),
        "created_by_name": str(row["created_by_name"] or ""),
        "created_at": str(row["created_at"] or ""),
        "updated_at": str(row["updated_at"] or ""),
    }


def _merge_release_notes(conn, current_version: str) -> list[dict[str, Any]]:
    current_ver_key = _normalize_version_key(current_version)
    shipped = _load_shipped_changelog()
    git_version_keys = {_normalize_version_key(item["version"]) for item in shipped}

    db_rows = conn.execute(
        "SELECT * FROM dev_release_notes ORDER BY is_pinned DESC, release_date DESC, id DESC"
    ).fetchall()
    merged: list[dict[str, Any]] = []
    db_version_keys: set[str] = set()
    for row in db_rows:
        item = _serialize_db_row(row, git_version_keys, current_ver_key)
        merged.append(item)
        db_version_keys.add(_normalize_version_key(item["version"]))

    for git_item in shipped:
        ver_key = _normalize_version_key(git_item["version"])
        if ver_key in db_version_keys:
            continue
        copy_item = dict(git_item)
        copy_item["is_current"] = bool(current_ver_key and ver_key == current_ver_key)
        merged.append(copy_item)

    merged.sort(key=_sort_key)
    return merged


def _render_markdown_export(items: list[dict[str, Any]]) -> str:
    lines = [
        "# Changelog",
        "",
        "Internal developer and admin release history for myFLO Help Center.",
        "",
    ]
    for rel in items:
        ver = str(rel.get("version") or "").strip()
        ver_label = ver if ver.lower() == "unreleased" else f"v{ver.lstrip('vV')}"
        date_str = str(rel.get("release_date") or "").strip()
        sha_str = str(rel.get("commit_sha") or "").strip()
        header = f"## {ver_label}"
        if date_str:
            header += f" ({date_str})"
        if sha_str:
            header += f" `{sha_str}`"
        lines.append(header)
        if rel.get("title"):
            lines.append(f"**{rel['title']}**")
        if rel.get("summary"):
            lines.append("")
            lines.append(str(rel["summary"]))
        if rel.get("deploy_notes"):
            lines.append("")
            lines.append(f"> Deploy note: {rel['deploy_notes']}")
        changes = rel.get("changes") or []
        if changes:
            lines.append("")
            for ch in changes:
                lines.append(f"- [{ch.get('tag', 'feature')}] {ch.get('text', '')}")
        lines.append("")
    return "\n".join(lines)


def _today_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


@router.get("")
def list_release_notes(
    q: str = Query(default="", max_length=150),
    tag: str = Query(default="all"),
    entry_type: str = Query(default="all"),
    source: str = Query(default="all"),
    user=Depends(require_menu("release_notes")),
    conn=Depends(get_db),
):
    current_release = get_settings().release_info
    all_items = _merge_release_notes(conn, str(current_release.get("version") or ""))

    tag_counts: dict[str, int] = {t: 0 for t in ALLOWED_CHANGE_TAGS}
    for item in all_items:
        seen_tags = {c["tag"] for c in (item.get("changes") or []) if c.get("tag") in tag_counts}
        for tk in seen_tags:
            tag_counts[tk] += 1

    term = q.strip().lower()
    tag_filter = tag.strip().lower()
    type_filter = entry_type.strip().lower()
    source_filter = source.strip().lower()

    filtered: list[dict[str, Any]] = []
    for item in all_items:
        if source_filter != "all" and item.get("source") != source_filter:
            continue
        if type_filter != "all" and item.get("entry_type") != type_filter:
            continue
        if tag_filter != "all":
            if not any(c.get("tag") == tag_filter for c in (item.get("changes") or [])):
                continue
        if term:
            hay_parts = [
                item.get("version", ""),
                item.get("title", ""),
                item.get("summary", ""),
                item.get("deploy_notes", ""),
                item.get("commit_sha", ""),
                item.get("created_by_name", ""),
                " ".join(c.get("text", "") for c in (item.get("changes") or [])),
            ]
            if term not in " ".join(hay_parts).lower():
                continue
        filtered.append(item)

    return {
        "current_release": current_release,
        "items": filtered,
        "total": len(filtered),
        "all_total": len(all_items),
        "tag_counts": tag_counts,
        "can_manage": has_permission(user, "release_notes.manage"),
    }


@router.get("/export.md")
def export_release_notes_markdown(
    user=Depends(require_menu("release_notes")),
    conn=Depends(get_db),
):
    current_release = get_settings().release_info
    items = _merge_release_notes(conn, str(current_release.get("version") or ""))
    md = _render_markdown_export(items)
    return Response(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="myflo-help-changelog.md"'},
    )


@router.post("", status_code=201)
def create_release_note(
    body: ReleaseNoteCreateRequest,
    request: Request,
    user=Depends(require_menu("release_notes")),
    _perm=Depends(require_permission("release_notes.manage")),
    conn=Depends(get_db),
):
    now = utc_now_iso()
    version = body.version.strip()
    title = body.title.strip()
    release_date = body.release_date.strip() or _today_utc()
    changes_payload = [{"tag": c.tag, "text": c.text.strip()} for c in body.changes if c.text.strip()]
    author_name = str(user.get("full_name") or user.get("email") or "").strip()

    cur = conn.execute(
        """
        INSERT INTO dev_release_notes (
            version, title, release_date, commit_sha, entry_type, summary,
            changes_json, deploy_notes, is_pinned, created_by, created_by_name,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            version,
            title,
            release_date,
            body.commit_sha.strip(),
            body.entry_type,
            body.summary.strip(),
            json.dumps(changes_payload),
            body.deploy_notes.strip(),
            1 if body.is_pinned else 0,
            user.get("id"),
            author_name,
            now,
            now,
        ),
    )
    row = conn.execute("SELECT * FROM dev_release_notes WHERE id = ?", (cur.lastrowid,)).fetchone()
    # Gene - Dec 22, 2026: Record initial release note snapshot including change item summary
    change_items_preview = "; ".join(f"[{c['tag']}] {c['text']}" for c in changes_payload)
    create_changes = compute_field_changes(
        None,
        {
            "version": version,
            "title": title,
            "release_date": release_date,
            "commit_sha": body.commit_sha.strip(),
            "entry_type": body.entry_type,
            "summary": body.summary.strip(),
            "deploy_notes": body.deploy_notes.strip(),
            "is_pinned": bool(body.is_pinned),
            "change_items": f"{len(changes_payload)} item(s): {change_items_preview}" if changes_payload else "",
        },
        fields=("version", "title", "release_date", "commit_sha", "entry_type", "summary", "deploy_notes", "is_pinned", "change_items"),
        labels={
            "release_date": "Release Date",
            "commit_sha": "Commit SHA",
            "entry_type": "Entry Type",
            "deploy_notes": "Deploy Notes",
            "is_pinned": "Pinned",
            "change_items": "Change Items",
        },
        long_text_fields={"summary", "deploy_notes", "change_items"},
    )
    log_audit(
        conn,
        action="release_note.create",
        entity_type="release_note",
        entity_id=cur.lastrowid,
        target_label=f"{version}: {title}",
        summary=f"Created internal release note '{version}' ({title})",
        user=user,
        request=request,
        details={"version": version, "entry_type": body.entry_type, "is_pinned": body.is_pinned, "changes": create_changes},
    )
    git_keys = {_normalize_version_key(item["version"]) for item in _load_shipped_changelog()}
    current_ver_key = _normalize_version_key(str(get_settings().release_info.get("version") or ""))
    return _serialize_db_row(row, git_keys, current_ver_key)


@router.patch("/{note_id}")
def update_release_note(
    note_id: int,
    body: ReleaseNoteUpdateRequest,
    request: Request,
    user=Depends(require_menu("release_notes")),
    _perm=Depends(require_permission("release_notes.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM dev_release_notes WHERE id = ?", (note_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Release note not found")

    version = body.version.strip() if body.version is not None else existing["version"]
    title = body.title.strip() if body.title is not None else existing["title"]
    release_date = (
        body.release_date.strip() or _today_utc()
        if body.release_date is not None
        else existing["release_date"]
    )
    commit_sha = body.commit_sha.strip() if body.commit_sha is not None else existing["commit_sha"]
    entry_type = body.entry_type if body.entry_type is not None else existing["entry_type"]
    summary = body.summary.strip() if body.summary is not None else existing["summary"]
    deploy_notes = body.deploy_notes.strip() if body.deploy_notes is not None else existing["deploy_notes"]
    is_pinned = (1 if body.is_pinned else 0) if body.is_pinned is not None else int(existing["is_pinned"] or 0)
    changes_json = (
        json.dumps([{"tag": c.tag, "text": c.text.strip()} for c in body.changes if c.text.strip()])
        if body.changes is not None
        else existing["changes_json"]
    )
    now = utc_now_iso()

    conn.execute(
        """
        UPDATE dev_release_notes
        SET version = ?, title = ?, release_date = ?, commit_sha = ?, entry_type = ?,
            summary = ?, changes_json = ?, deploy_notes = ?, is_pinned = ?, updated_at = ?
        WHERE id = ?
        """,
        (version, title, release_date, commit_sha, entry_type, summary, changes_json, deploy_notes, is_pinned, now, note_id),
    )
    row = conn.execute("SELECT * FROM dev_release_notes WHERE id = ?", (note_id,)).fetchone()
    # Gene - Dec 22, 2026: Capture structured Before/After field diffs on release note update
    old_change_list = _safe_changes_list(existing["changes_json"])
    new_change_list = _safe_changes_list(changes_json)
    old_items_str = (
        f"{len(old_change_list)} item(s): " + "; ".join(f"[{c['tag']}] {c['text']}" for c in old_change_list)
        if old_change_list
        else ""
    )
    new_items_str = (
        f"{len(new_change_list)} item(s): " + "; ".join(f"[{c['tag']}] {c['text']}" for c in new_change_list)
        if new_change_list
        else ""
    )
    field_changes = compute_field_changes(
        {
            "version": existing["version"],
            "title": existing["title"],
            "release_date": existing["release_date"],
            "commit_sha": existing["commit_sha"],
            "entry_type": existing["entry_type"],
            "summary": existing["summary"],
            "deploy_notes": existing["deploy_notes"],
            "is_pinned": bool(existing["is_pinned"]),
            "change_items": old_items_str,
        },
        {
            "version": version,
            "title": title,
            "release_date": release_date,
            "commit_sha": commit_sha,
            "entry_type": entry_type,
            "summary": summary,
            "deploy_notes": deploy_notes,
            "is_pinned": bool(is_pinned),
            "change_items": new_items_str,
        },
        fields=("version", "title", "release_date", "commit_sha", "entry_type", "summary", "deploy_notes", "is_pinned", "change_items"),
        labels={
            "release_date": "Release Date",
            "commit_sha": "Commit SHA",
            "entry_type": "Entry Type",
            "deploy_notes": "Deploy Notes",
            "is_pinned": "Pinned",
            "change_items": "Change Items",
        },
        long_text_fields={"summary", "deploy_notes", "change_items"},
    )
    log_audit(
        conn,
        action="release_note.update",
        entity_type="release_note",
        entity_id=note_id,
        target_label=f"{version}: {title}",
        summary=format_changes_summary(f"Updated internal release note '{version}' ({title})", field_changes),
        user=user,
        request=request,
        details={"version": version, "entry_type": entry_type, "is_pinned": bool(is_pinned), "changes": field_changes},
    )
    git_keys = {_normalize_version_key(item["version"]) for item in _load_shipped_changelog()}
    current_ver_key = _normalize_version_key(str(get_settings().release_info.get("version") or ""))
    return _serialize_db_row(row, git_keys, current_ver_key)


@router.delete("/{note_id}")
def delete_release_note(
    note_id: int,
    request: Request,
    user=Depends(require_menu("release_notes")),
    _perm=Depends(require_permission("release_notes.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM dev_release_notes WHERE id = ?", (note_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Release note not found")
    conn.execute("DELETE FROM dev_release_notes WHERE id = ?", (note_id,))
    log_audit(
        conn,
        action="release_note.delete",
        entity_type="release_note",
        entity_id=note_id,
        target_label=f"{existing['version']}: {existing['title']}",
        summary=f"Deleted internal release note '{existing['version']}' ({existing['title']})",
        user=user,
        request=request,
        details={"version": existing["version"]},
    )
    return {"ok": True}
