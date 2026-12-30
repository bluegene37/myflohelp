# Gene - Dec 12, 2026: Article CRUD, workflow status transitions, revisions, diff, and media uploads
import io
import json
import re
import sqlite3
from typing import Any
# from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
# Gene - Dec, 19, 2026: accept optional category_id form field on media upload
# from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
# Gene - Dec, 25, 2026: import Response and weak ETag helper for article read caching
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from PIL import Image
from ..http_cache import build_weak_etag, check_not_modified
from ..auth import (
    allowed_audiences_for_user,
    can_view_article,
    ensure_can_access_audience,
    get_current_user_optional,
    has_permission,
    require_permission,
    require_roles,
    require_staff,
)
# from ..database import get_db, save_article_content_and_sync, sync_article_fts, utc_now_iso
# Gene - Dec, 25, 2026: import config, scheduled-publish promoter, and health check schema
from ..config import get_settings
# Gene - Dec 30, 2026: Use try_best_effort_write so article view_count analytics never stall GET /articles during scans
from ..database import get_db, promote_due_scheduled_articles, save_article_content_and_sync, sync_article_fts, try_best_effort_write, utc_now_iso
from ..markdown_utils import slugify
from ..models.schemas import (
    ArticleBulkActionRequest,
    ArticleCreateRequest,
    ArticleHealthCheckRequest,
    ArticleStatusRequest,
    ArticleUpdateRequest,
    MarkArticleReviewedRequest,
    ScreenKeyItem,
)
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit
from ..services.media_store import save_image_bytes
# Gene - Dec, 19, 2026: share media category lookup and audience checks
from .media import resolve_media_category

router = APIRouter(prefix="/api/v1", tags=["articles"])


def _unique_slug(conn: sqlite3.Connection, desired: str, exclude_id: int | None = None) -> str:
    base = slugify(desired)[:85]
    candidate = base
    idx = 2
    while True:
        row = conn.execute("SELECT id FROM articles WHERE slug = ?", (candidate,)).fetchone()
        if not row or (exclude_id is not None and row["id"] == exclude_id):
            return candidate
        candidate = f"{base}-{idx}"
        idx += 1


def _replace_screen_keys(conn: sqlite3.Connection, article_id: int, items: list[ScreenKeyItem]) -> None:
    conn.execute("DELETE FROM article_screen_keys WHERE article_id = ?", (article_id,))
    for item in items:
        sk = item.screen_key.strip().upper()
        if not sk and not item.legacy_doc_id.strip():
            continue
        conn.execute(
            """
            INSERT INTO article_screen_keys (article_id, screen_key, legacy_doc_id, is_primary)
            VALUES (?, ?, ?, ?)
            """,
            (article_id, sk, item.legacy_doc_id.strip(), 1 if item.is_primary else 0),
        )


def serialize_article(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    user: dict[str, Any] | None,
    include_content: bool = True,
    preloaded_screen_keys: list[dict[str, Any]] | None = None,
    preloaded_refs: dict[int, sqlite3.Row] | None = None,
    preloaded_feedback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Serialize an article row along with category info, screen keys, and safe companion/superseded links."""
    if preloaded_screen_keys is not None:
        sk_rows = preloaded_screen_keys
    else:
        sk_rows = conn.execute(
            "SELECT screen_key, legacy_doc_id, is_primary FROM article_screen_keys WHERE article_id = ? ORDER BY is_primary DESC, id ASC",
            (row["id"],),
        ).fetchall()

    try:
        tags = json.loads(row["tags_json"] or "[]")
    except json.JSONDecodeError:
        tags = []
    try:
        toc = json.loads(row["toc_json"] or "[]")
    except json.JSONDecodeError:
        toc = []

    superseded_by = None
    if row["superseded_by_id"]:
        if preloaded_refs is not None:
            sup_row = preloaded_refs.get(int(row["superseded_by_id"]))
        else:
            sup_row = conn.execute(
                "SELECT * FROM articles WHERE id = ?", (row["superseded_by_id"],)
            ).fetchone()
        if sup_row and can_view_article(user, sup_row):
            superseded_by = {"id": sup_row["id"], "slug": sup_row["slug"], "title": sup_row["title"]}

    companion = None
    if row["companion_article_id"]:
        if preloaded_refs is not None:
            comp_row = preloaded_refs.get(int(row["companion_article_id"]))
        else:
            comp_row = conn.execute(
                "SELECT * FROM articles WHERE id = ?", (row["companion_article_id"],)
            ).fetchone()
        if comp_row and can_view_article(user, comp_row):
            companion = {
                "id": comp_row["id"],
                "slug": comp_row["slug"],
                "title": comp_row["title"],
                "audience": comp_row["audience"],
                "doc_type": comp_row["doc_type"],
            }

    if preloaded_feedback is not None:
        fb_row = preloaded_feedback
    else:
        fb_row = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(AVG(rating), 0) AS avg_rating FROM article_feedback WHERE article_id = ?",
            (row["id"],),
        ).fetchone()

    data: dict[str, Any] = {
        "id": row["id"],
        "slug": row["slug"],
        "title": row["title"],
        "summary": row["summary"],
        "category_id": row["category_id"],
        "category_name": row["category_name"] if "category_name" in row.keys() else None,
        "category_slug": row["category_slug"] if "category_slug" in row.keys() else None,
        "audience": row["audience"],
        "doc_type": row["doc_type"],
        "status": row["status"],
        # Gene - Dec, 17, 2026: Expose workflow flag so lists and editors filter dedicated workflows
        "is_workflow": bool(row["is_workflow"]) if "is_workflow" in row.keys() else False,
        "tags": tags,
        "toc": toc,
        "version_label": row["version_label"],
        "source_year": row["source_year"],
        "source_path": row["source_path"] if user else "",
        "published_at": row["published_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "view_count": row["view_count"],
        # Gene - Dec, 25, 2026: expose optimistic lock version, review date, overdue flag, and schedule
        "edit_version": int(row["edit_version"] if "edit_version" in row.keys() and row["edit_version"] else 1),
        "review_due_at": row["review_due_at"] if "review_due_at" in row.keys() else None,
        "review_overdue": _is_review_overdue(row["review_due_at"] if "review_due_at" in row.keys() else None),
        "scheduled_publish_at": row["scheduled_publish_at"] if "scheduled_publish_at" in row.keys() else None,
        "screen_keys": [dict(s) for s in sk_rows],
        "superseded_by_id": row["superseded_by_id"],
        "superseded_by": superseded_by,
        "companion_article_id": companion["id"] if companion else None,
        "companion_article": companion,
        "feedback_count": fb_row["cnt"] if fb_row else 0,
        "avg_rating": round(float(fb_row["avg_rating"]), 2) if fb_row and fb_row["cnt"] else 0.0,
    }
    if include_content:
        data["content_md"] = row["content_md"]
        data["content_html"] = row["content_html"]
    return data


def _serialize_articles_batch(
    conn: sqlite3.Connection,
    rows: list[sqlite3.Row],
    user: dict[str, Any] | None,
    include_content: bool = False,
) -> list[dict[str, Any]]:
    # Gene - Dec 22, 2026: Batch-load screen keys, feedback aggregates, and related articles to eliminate N+1 queries
    if not rows:
        return []
    article_ids = [int(r["id"]) for r in rows]
    ph = ",".join("?" for _ in article_ids)

    sk_map: dict[int, list[dict[str, Any]]] = {aid: [] for aid in article_ids}
    sk_rows = conn.execute(
        f"SELECT article_id, screen_key, legacy_doc_id, is_primary FROM article_screen_keys WHERE article_id IN ({ph}) ORDER BY is_primary DESC, id ASC",
        article_ids,
    ).fetchall()
    for sr in sk_rows:
        sk_map.setdefault(int(sr["article_id"]), []).append(
            {
                "screen_key": sr["screen_key"],
                "legacy_doc_id": sr["legacy_doc_id"],
                "is_primary": sr["is_primary"],
            }
        )

    fb_map: dict[int, dict[str, Any]] = {}
    fb_rows = conn.execute(
        f"SELECT article_id, COUNT(*) AS cnt, COALESCE(AVG(rating), 0) AS avg_rating FROM article_feedback WHERE article_id IN ({ph}) GROUP BY article_id",
        article_ids,
    ).fetchall()
    for fr in fb_rows:
        fb_map[int(fr["article_id"])] = {"cnt": fr["cnt"], "avg_rating": fr["avg_rating"]}

    ref_ids = sorted(
        {
            int(ref_id)
            for r in rows
            for ref_id in (r["superseded_by_id"], r["companion_article_id"])
            if ref_id
        }
    )
    ref_map: dict[int, sqlite3.Row] = {}
    for start in range(0, len(ref_ids), 400):
        chunk = ref_ids[start : start + 400]
        rph = ",".join("?" for _ in chunk)
        ref_rows = conn.execute(f"SELECT * FROM articles WHERE id IN ({rph})", chunk).fetchall()
        for rr in ref_rows:
            ref_map[int(rr["id"])] = rr

    zero_fb = {"cnt": 0, "avg_rating": 0}
    return [
        serialize_article(
            conn,
            r,
            user,
            include_content=include_content,
            preloaded_screen_keys=sk_map.get(int(r["id"]), []),
            preloaded_refs=ref_map,
            preloaded_feedback=fb_map.get(int(r["id"]), zero_fb),
        )
        for r in rows
    ]


def get_article_row(conn: sqlite3.Connection, slug_or_id: str) -> sqlite3.Row | None:
    # Gene - Dec 26, 2026: Support numeric slugs cleanly (try id match first, then fallback to exact slug)
    if slug_or_id.isdigit():
        row = conn.execute(
            """
            SELECT a.*, c.name AS category_name, c.slug AS category_slug
            FROM articles a
            LEFT JOIN categories c ON c.id = a.category_id
            WHERE a.id = ?
            """,
            (int(slug_or_id),),
        ).fetchone()
        if row:
            return row
    return conn.execute(
        """
        SELECT a.*, c.name AS category_name, c.slug AS category_slug
        FROM articles a
        LEFT JOIN categories c ON c.id = a.category_id
        WHERE a.slug = ?
        """,
        (slug_or_id,),
    ).fetchone()


# Gene - Dec 26, 2026: Resolve an article by ID, current slug, or historical renamed slug redirect
def resolve_article_with_redirect(
    conn: sqlite3.Connection, slug_or_id: str
) -> tuple[sqlite3.Row | None, str | None]:
    row = get_article_row(conn, slug_or_id)
    if row is not None:
        return row, None
    redir = conn.execute(
        "SELECT article_id FROM article_slug_redirects WHERE old_slug = ?",
        (slug_or_id,),
    ).fetchone()
    if not redir:
        return None, None
    target = get_article_row(conn, str(redir["article_id"]))
    if not target:
        return None, None
    return target, slug_or_id


def _record_slug_redirect(conn: sqlite3.Connection, article_id: int, old_slug: str, new_slug: str, now: str) -> None:
    """Persist old_slug -> article_id redirect on rename and clear any stale redirect matching new_slug."""
    old_clean = (old_slug or "").strip()
    new_clean = (new_slug or "").strip()
    if new_clean:
        conn.execute("DELETE FROM article_slug_redirects WHERE old_slug = ?", (new_clean,))
    if old_clean and new_clean and old_clean != new_clean:
        conn.execute(
            """
            INSERT INTO article_slug_redirects (old_slug, article_id, created_at)
            VALUES (?, ?, ?)
            ON CONFLICT(old_slug) DO UPDATE SET article_id = excluded.article_id, created_at = excluded.created_at
            """,
            (old_clean, article_id, now),
        )


def _validate_article_fk_refs(
    conn: sqlite3.Connection,
    *,
    article_id: int | None,
    category_id: int | None,
    superseded_by_id: int | None,
    companion_article_id: int | None,
) -> None:
    """Validate optional foreign-key references upfront so bad IDs return 400 instead of 500."""
    if category_id is not None:
        if not conn.execute("SELECT 1 FROM categories WHERE id = ?", (category_id,)).fetchone():
            raise HTTPException(status_code=400, detail="Category not found")
    if superseded_by_id is not None:
        if article_id is not None and superseded_by_id == article_id:
            raise HTTPException(status_code=400, detail="An article cannot supersede itself")
        if not conn.execute("SELECT 1 FROM articles WHERE id = ?", (superseded_by_id,)).fetchone():
            raise HTTPException(status_code=400, detail="Superseded-by article not found")
    if companion_article_id is not None:
        if article_id is not None and companion_article_id == article_id:
            raise HTTPException(status_code=400, detail="An article cannot be its own companion guide")
        if not conn.execute("SELECT 1 FROM articles WHERE id = ?", (companion_article_id,)).fetchone():
            raise HTTPException(status_code=400, detail="Companion article not found")


# Gene - Dec, 25, 2026: normalize review/schedule dates and evaluate broken doc/media links
# Gene - Dec 26, 2026: Capture optional #anchor fragments and strip fenced/inline code before scanning /docs/ links
_DOC_LINK_RE = re.compile(r"/docs/([A-Za-z0-9][A-Za-z0-9\-_]*)(?:#([A-Za-z0-9\-_]+))?")
_MEDIA_LINK_RE = re.compile(r"/media/([A-Za-z0-9._-]+)")
_FENCED_CODE_RE = re.compile(r"```[\s\S]*?```")
_INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?)?$")


def _clean_optional_date(val: str | None) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    if not _ISO_DATE_RE.match(s):
        raise HTTPException(status_code=400, detail=f"Invalid ISO date/time format: '{s}'")
    return s


def _is_review_overdue(review_due_at: str | None) -> bool:
    if not review_due_at:
        return False
    today = utc_now_iso()[:10]
    return str(review_due_at)[:10] <= today


def _strip_code_from_md(content_md: str) -> str:
    stripped = _FENCED_CODE_RE.sub(" ", content_md or "")
    return _INLINE_CODE_RE.sub(" ", stripped)


def _evaluate_article_health(
    conn: sqlite3.Connection,
    *,
    title: str,
    summary: str,
    content_md: str,
    review_due_at: str | None,
    allowed_audiences: list[str] | None = None,
    article_meta_by_slug: dict[str, dict[str, Any]] | None = None,
    redirect_slugs: set[str] | None = None,
    existing_media: set[str] | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    # Gene - Dec 26, 2026: Scope slug lookup to caller's allowed audiences so check-health cannot act as a restricted-slug oracle
    if article_meta_by_slug is None:
        if allowed_audiences:
            ph = ",".join("?" for _ in allowed_audiences)
            art_rows = conn.execute(
                f"SELECT slug, status, audience, toc_json FROM articles WHERE audience IN ({ph})",
                allowed_audiences,
            ).fetchall()
        else:
            art_rows = conn.execute("SELECT slug, status, audience, toc_json FROM articles").fetchall()
        article_meta_by_slug = {}
        for ar in art_rows:
            try:
                toc_ids = {str(h.get("id") or "") for h in json.loads(ar["toc_json"] or "[]") if isinstance(h, dict)}
            except json.JSONDecodeError:
                toc_ids = set()
            article_meta_by_slug[str(ar["slug"])] = {
                "status": ar["status"],
                "audience": ar["audience"],
                "toc_ids": toc_ids,
            }
    if redirect_slugs is None:
        if allowed_audiences:
            ph = ",".join("?" for _ in allowed_audiences)
            redirect_slugs = {
                str(r["old_slug"])
                for r in conn.execute(
                    f"""
                    SELECT r.old_slug FROM article_slug_redirects r
                    JOIN articles a ON a.id = r.article_id
                    WHERE a.audience IN ({ph})
                    """,
                    allowed_audiences,
                ).fetchall()
            }
        else:
            redirect_slugs = {
                str(r["old_slug"]) for r in conn.execute("SELECT old_slug FROM article_slug_redirects").fetchall()
            }
    if existing_media is None:
        existing_media = {str(r["storage_path"]) for r in conn.execute("SELECT storage_path FROM media_assets").fetchall()}

    scannable_md = _strip_code_from_md(content_md or "")
    doc_matches = sorted(set(_DOC_LINK_RE.findall(scannable_md)))
    broken_doc_links: list[str] = []
    broken_anchors: list[str] = []
    unpublished_doc_links: list[str] = []
    for slug, anchor in doc_matches:
        meta = article_meta_by_slug.get(slug)
        if meta is None:
            if slug in redirect_slugs:
                continue
            broken_doc_links.append(slug)
        else:
            if meta["status"] != "published":
                unpublished_doc_links.append(f"{slug} ({meta['status']})")
            if anchor and meta["toc_ids"] and anchor not in meta["toc_ids"]:
                broken_anchors.append(f"{slug}#{anchor}")

    referenced_media = sorted(set(_MEDIA_LINK_RE.findall(scannable_md)))
    missing_media: list[str] = []
    for rel in referenced_media:
        on_disk = (settings.media_dir / rel).is_file()
        if rel not in existing_media and not on_disk:
            missing_media.append(rel)

    missing_summary = not bool((summary or "").strip())
    review_overdue = _is_review_overdue(review_due_at)
    issues: list[dict[str, str]] = []
    for slug in sorted(set(broken_doc_links)):
        issues.append({"kind": "broken_link", "severity": "error", "message": f"Broken internal link: /docs/{slug}"})
    for rel in missing_media:
        issues.append({"kind": "missing_media", "severity": "error", "message": f"Missing media file: /media/{rel}"})
    for ref in sorted(set(broken_anchors)):
        issues.append({"kind": "broken_anchor", "severity": "warning", "message": f"Missing section anchor: /docs/{ref}"})
    for ref in sorted(set(unpublished_doc_links)):
        issues.append({"kind": "unpublished_link", "severity": "warning", "message": f"Links to non-published guide: /docs/{ref}"})
    if missing_summary:
        issues.append({"kind": "missing_summary", "severity": "warning", "message": "Summary is empty (shown on search cards)."})
    if review_overdue:
        issues.append({"kind": "review_overdue", "severity": "warning", "message": f"Guide review was due on {str(review_due_at)[:10]}."})
    if not (content_md or "").strip():
        issues.append({"kind": "empty_body", "severity": "warning", "message": "Guide body is empty."})

    return {
        "ok": len(broken_doc_links) == 0 and len(missing_media) == 0,
        "broken_doc_links": sorted(set(broken_doc_links)),
        "broken_anchors": sorted(set(broken_anchors)),
        "unpublished_doc_links": sorted(set(unpublished_doc_links)),
        "missing_media": missing_media,
        "missing_summary": missing_summary,
        "review_overdue": review_overdue,
        "issue_count": len(issues),
        "issues": issues,
    }


@router.get("/articles")
def list_articles(
    category: str | None = None,
    # Gene - Dec, 17, 2026: Allow filtering workflows and optionally returning content_md for gallery cards
    # doc_type: str | None = None,
    # audience: str | None = None,
    # status_filter: str | None = Query(default=None, alias="status"),
    doc_type: str | None = None,
    audience: str | None = None,
    is_workflow: bool | None = None,
    include_content: bool = False,
    status_filter: str | None = Query(default=None, alias="status"),
    year: int | None = None,
    # Gene - Dec, 25, 2026: allow filtering guides with overdue review_due_at dates
    needs_review: bool | None = None,
    # Gene - Dec, 16, 2026: Add optional keyword filter for Studio All Articles search
    q: str | None = None,
    sort: str = "updated",
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=24, ge=1, le=200),
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    promote_due_scheduled_articles(conn)
    allowed = allowed_audiences_for_user(user)
    where_clauses = [f"a.audience IN ({','.join('?' for _ in allowed)})"]
    params: list[Any] = [*allowed]

    if user and status_filter:
        if status_filter != "all":
            where_clauses.append("a.status = ?")
            params.append(status_filter)
    else:
        where_clauses.append("a.status = 'published'")

    if audience:
        if audience not in allowed:
            return {"items": [], "total": 0, "page": page, "limit": limit}
        where_clauses.append("a.audience = ?")
        params.append(audience)

    if category:
        where_clauses.append("(c.slug = ? OR CAST(a.category_id AS TEXT) = ?)")
        params.extend([category, category])

    if doc_type:
        where_clauses.append("a.doc_type = ?")
        params.append(doc_type)

    # Gene - Dec, 17, 2026: Filter dedicated Workflows menu items when is_workflow is specified
    if is_workflow is not None:
        where_clauses.append("a.is_workflow = ?")
        params.append(1 if is_workflow else 0)

    if year:
        where_clauses.append("a.source_year = ?")
        params.append(year)

    # Gene - Dec, 25, 2026: filter overdue review articles when needs_review=true
    if needs_review is True:
        today = utc_now_iso()[:10]
        where_clauses.append("a.review_due_at IS NOT NULL AND a.review_due_at != '' AND substr(a.review_due_at, 1, 10) <= ? AND a.status != 'archived'")
        params.append(today)

    # Gene - Dec, 16, 2026: Filter article list by title, slug, summary, or tags
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        where_clauses.append(
            "(LOWER(a.title) LIKE ? OR LOWER(a.slug) LIKE ? OR LOWER(a.summary) LIKE ? OR LOWER(a.tags_json) LIKE ?)"
        )
        params.extend([like, like, like, like])

    where_sql = " AND ".join(where_clauses)
    # order_sql = "a.view_count DESC, a.updated_at DESC" if sort == "popular" else "a.updated_at DESC, a.id DESC"
    # Gene - Dec, 25, 2026: support ascending/descending sorting for Studio inventory table headers
    order_map = {
        "popular": "a.view_count DESC, a.updated_at DESC",
        "views": "a.view_count DESC, a.updated_at DESC",
        "views_asc": "a.view_count ASC, a.updated_at DESC",
        "title": "LOWER(a.title) ASC, a.id ASC",
        "title_desc": "LOWER(a.title) DESC, a.id DESC",
        "updated_asc": "a.updated_at ASC, a.id ASC",
    }
    order_sql = order_map.get(sort, "a.updated_at DESC, a.id DESC")

    total = conn.execute(
        f"SELECT COUNT(*) FROM articles a LEFT JOIN categories c ON c.id = a.category_id WHERE {where_sql}",
        params,
    ).fetchone()[0]

    # offset = (page - 1) * limit
    # rows = conn.execute(
    #     f"""
    #     SELECT a.*, c.name AS category_name, c.slug AS category_slug
    #     FROM articles a
    #     LEFT JOIN categories c ON c.id = a.category_id
    #     WHERE {where_sql}
    #     ORDER BY {order_sql}
    #     LIMIT ? OFFSET ?
    #     """,
    #     (*params, limit, offset),
    # ).fetchall()
    #
    # return {
    #     "items": [serialize_article(conn, r, user, include_content=False) for r in rows],
    #     "total": total,
    #     "page": page,
    #     "limit": limit,
    # }
    # Gene - Dec, 17, 2026: Cap inline-content list queries at 50 rows and serialize content when requested
    effective_limit = min(limit, 50) if include_content else limit
    offset = (page - 1) * effective_limit
    rows = conn.execute(
        f"""
        SELECT a.*, c.name AS category_name, c.slug AS category_slug
        FROM articles a
        LEFT JOIN categories c ON c.id = a.category_id
        WHERE {where_sql}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        (*params, effective_limit, offset),
    ).fetchall()

    return {
        "items": _serialize_articles_batch(conn, rows, user, include_content=include_content),
        "total": total,
        "page": page,
        "limit": effective_limit,
    }


# @router.get("/articles/{slug_or_id}")
# def get_article(
#     slug_or_id: str,
#     track_view: bool = True,
#     user=Depends(get_current_user_optional),
#     conn=Depends(get_db),
# ):
#     row = get_article_row(conn, slug_or_id)
#     if not row:
#         raise HTTPException(status_code=404, detail="Article not found")
#     if not can_view_article(user, row):
#         raise HTTPException(
#             status_code=status.HTTP_403_FORBIDDEN if user else status.HTTP_401_UNAUTHORIZED,
#             detail="Authentication required to view this document",
#         )
#     if track_view and row["status"] == "published":
#         conn.execute("UPDATE articles SET view_count = view_count + 1 WHERE id = ?", (row["id"],))
#         row = get_article_row(conn, str(row["id"]))
#     return serialize_article(conn, row, user, include_content=True)
# Gene - Dec, 25, 2026: compute reading time, category prev/next siblings, and audience-scoped related guides
def _estimate_reading_time_minutes(content_md: str) -> int:
    cleaned = re.sub(r"```[\s\S]*?```", " ", content_md or "")
    words = re.findall(r"[A-Za-z0-9']+", cleaned)
    return max(1, int(round(len(words) / 200.0)))


def _fetch_prev_next_articles(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    allowed_audiences: list[str],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if not row["category_id"] or not allowed_audiences:
        return None, None
    ph = ",".join("?" for _ in allowed_audiences)
    siblings = conn.execute(
        f"""
        SELECT a.id, a.slug, a.title, c.name AS category_name
        FROM articles a
        LEFT JOIN categories c ON c.id = a.category_id
        WHERE a.category_id = ?
          AND a.status = 'published'
          AND a.audience IN ({ph})
        ORDER BY a.updated_at DESC, a.id DESC
        """,
        (row["category_id"], *allowed_audiences),
    ).fetchall()
    idx = next((i for i, s in enumerate(siblings) if int(s["id"]) == int(row["id"])), -1)
    if idx < 0:
        return None, None
    prev_art = dict(siblings[idx - 1]) if idx > 0 else None
    next_art = dict(siblings[idx + 1]) if idx + 1 < len(siblings) else None
    return prev_art, next_art


def _fetch_related_articles(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    allowed_audiences: list[str],
    current_tags: list[str],
    current_screen_keys: list[str],
    limit: int = 4,
) -> list[dict[str, Any]]:
    if not allowed_audiences:
        return []
    ph = ",".join("?" for _ in allowed_audiences)
    exclude_ids = {int(row["id"])}
    if row["companion_article_id"]:
        exclude_ids.add(int(row["companion_article_id"]))

    candidates = conn.execute(
        f"""
        SELECT a.id, a.slug, a.title, a.summary, a.category_id, a.audience, a.doc_type,
               a.tags_json, a.updated_at, a.view_count,
               COALESCE(c.name, 'General') AS category_name,
               COALESCE(c.slug, 'general') AS category_slug
        FROM articles a
        LEFT JOIN categories c ON c.id = a.category_id
        WHERE a.status = 'published'
          AND a.audience IN ({ph})
          AND a.id != ?
        ORDER BY a.updated_at DESC
        LIMIT 200
        """,
        (*allowed_audiences, int(row["id"])),
    ).fetchall()
    if not candidates:
        return []

    cand_ids = [int(c["id"]) for c in candidates]
    cph = ",".join("?" for _ in cand_ids)
    sk_map: dict[int, set[str]] = {}
    for sr in conn.execute(
        f"SELECT article_id, screen_key FROM article_screen_keys WHERE article_id IN ({cph})",
        cand_ids,
    ).fetchall():
        sk_map.setdefault(int(sr["article_id"]), set()).add((sr["screen_key"] or "").upper())

    tag_set = {str(t).strip().lower() for t in current_tags if str(t).strip()}
    sk_set = {str(sk).strip().upper() for sk in current_screen_keys if str(sk).strip()}

    scored: list[tuple[int, int, str, dict[str, Any]]] = []
    for c in candidates:
        cid = int(c["id"])
        if cid in exclude_ids:
            continue
        try:
            ctags = {str(t).strip().lower() for t in json.loads(c["tags_json"] or "[]") if str(t).strip()}
        except json.JSONDecodeError:
            ctags = set()
        score = 0
        if sk_set:
            score += 4 * len(sk_set & sk_map.get(cid, set()))
        if tag_set:
            score += 3 * len(tag_set & ctags)
        if row["category_id"] and c["category_id"] == row["category_id"]:
            score += 2
        if c["doc_type"] == row["doc_type"]:
            score += 1
        if score <= 0:
            continue
        scored.append(
            (
                score,
                int(c["view_count"] or 0),
                c["updated_at"] or "",
                {
                    "id": cid,
                    "slug": c["slug"],
                    "title": c["title"],
                    "summary": c["summary"],
                    "category_name": c["category_name"],
                    "category_slug": c["category_slug"],
                    "audience": c["audience"],
                    "doc_type": c["doc_type"],
                },
            )
        )

    scored.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    return [item[3] for item in scored[:limit]]


# Gene - Dec, 25, 2026: live editor pre-publish health check and studio-wide content health report
@router.post("/articles/check-health")
def check_article_health(
    body: ArticleHealthCheckRequest,
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    return _evaluate_article_health(
        conn,
        title=body.title,
        summary=body.summary,
        content_md=body.content_md,
        review_due_at=_clean_optional_date(body.review_due_at),
        allowed_audiences=allowed_audiences_for_user(user),
    )


@router.get("/studio/content-health")
def studio_content_health(
    limit: int = Query(default=100, ge=1, le=250),
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    promote_due_scheduled_articles(conn)
    allowed = allowed_audiences_for_user(user)
    ph = ",".join("?" for _ in allowed)
    rows = conn.execute(
        f"""
        SELECT a.id, a.slug, a.title, a.summary, a.status, a.audience, a.content_md,
               a.review_due_at, a.scheduled_publish_at, a.updated_at, a.toc_json,
               COALESCE(c.name, 'General') AS category_name
        FROM articles a
        LEFT JOIN categories c ON c.id = a.category_id
        WHERE a.audience IN ({ph}) AND a.status != 'archived'
        ORDER BY a.updated_at DESC
        """,
        (*allowed,),
    ).fetchall()
    all_allowed_slugs = conn.execute(
        f"SELECT slug, status, audience, toc_json FROM articles WHERE audience IN ({ph})",
        (*allowed,),
    ).fetchall()
    article_meta_by_slug: dict[str, dict[str, Any]] = {}
    for ar in all_allowed_slugs:
        try:
            toc_ids = {str(h.get("id") or "") for h in json.loads(ar["toc_json"] or "[]") if isinstance(h, dict)}
        except json.JSONDecodeError:
            toc_ids = set()
        article_meta_by_slug[str(ar["slug"])] = {
            "status": ar["status"],
            "audience": ar["audience"],
            "toc_ids": toc_ids,
        }
    redirect_slugs = {
        str(r["old_slug"])
        for r in conn.execute(
            f"""
            SELECT r.old_slug FROM article_slug_redirects r
            JOIN articles a ON a.id = r.article_id
            WHERE a.audience IN ({ph})
            """,
            (*allowed,),
        ).fetchall()
    }
    media_rows = conn.execute(
        f"""
        SELECT m.storage_path, m.size_bytes
        FROM media_assets m
        LEFT JOIN categories c ON c.id = m.category_id
        WHERE c.default_audience IS NULL OR c.default_audience IN ({ph})
        """,
        (*allowed,),
    ).fetchall()
    existing_media = {str(r["storage_path"]) for r in media_rows}

    referenced_media_all: set[str] = set()
    for mr in conn.execute("SELECT content_md FROM articles").fetchall():
        referenced_media_all.update(_MEDIA_LINK_RE.findall(mr["content_md"] or ""))
    orphan_media_count = sum(1 for r in media_rows if str(r["storage_path"]) not in referenced_media_all)
    orphan_media_bytes = sum(int(r["size_bytes"] or 0) for r in media_rows if str(r["storage_path"]) not in referenced_media_all)

    broken_links_articles = 0
    missing_media_articles = 0
    overdue_review_articles = 0
    missing_summary_articles = 0
    flagged: list[dict[str, Any]] = []

    for r in rows:
        res = _evaluate_article_health(
            conn,
            title=r["title"],
            summary=r["summary"],
            content_md=r["content_md"],
            review_due_at=r["review_due_at"],
            allowed_audiences=allowed,
            article_meta_by_slug=article_meta_by_slug,
            redirect_slugs=redirect_slugs,
            existing_media=existing_media,
        )
        if res["broken_doc_links"]:
            broken_links_articles += 1
        if res["missing_media"]:
            missing_media_articles += 1
        if res["review_overdue"]:
            overdue_review_articles += 1
        if res["missing_summary"]:
            missing_summary_articles += 1
        if res["issue_count"] > 0:
            flagged.append(
                {
                    "id": r["id"],
                    # Gene - Dec 30, 2026: Include article_id alias so StudioDashboardView links and actions resolve cleanly
                    "article_id": r["id"],
                    "slug": r["slug"],
                    "title": r["title"],
                    "status": r["status"],
                    "audience": r["audience"],
                    "category_name": r["category_name"],
                    "review_due_at": r["review_due_at"],
                    "updated_at": r["updated_at"],
                    **res,
                }
            )

    link_or_media_issues = sum(
        1 for item in flagged if item["broken_doc_links"] or item["missing_media"] or item["broken_anchors"]
    )
    return {
        "summary": {
            "total_scanned": len(rows),
            "flagged_articles": len(flagged),
            "broken_links_articles": broken_links_articles,
            "missing_media_articles": missing_media_articles,
            "overdue_review_articles": overdue_review_articles,
            "missing_summary_articles": missing_summary_articles,
            "orphan_media_count": orphan_media_count,
            "orphan_media_bytes": orphan_media_bytes,
        },
        # Gene - Dec 30, 2026: Top-level dashboard convenience counters matching StudioDashboardView bindings
        "overdue_review_count": overdue_review_articles,
        "articles_with_issues": link_or_media_issues,
        "orphan_media_count": orphan_media_count,
        "orphan_media_bytes": orphan_media_bytes,
        "items": flagged[:limit],
    }


# Gene - Dec, 25, 2026: emit weak ETag (excluding view_count) and return 304 when unchanged
@router.get("/articles/{slug_or_id}")
def get_article(
    slug_or_id: str,
    request: Request,
    response: Response,
    track_view: bool = True,
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    promote_due_scheduled_articles(conn)
    # Gene - Dec 26, 2026: Resolve renamed slugs seamlessly via article_slug_redirects
    row, redirected_from = resolve_article_with_redirect(conn, slug_or_id)
    if not row:
        raise HTTPException(status_code=404, detail="Article not found")
    if not can_view_article(user, row):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN if user else status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to view this document",
        )
    if track_view and row["status"] == "published":
        # Gene - Dec 30, 2026: Never block article reads on view_count when another SQLite writer is active
        article_id = row["id"]
        if try_best_effort_write(
            conn,
            lambda c: c.execute("UPDATE articles SET view_count = view_count + 1 WHERE id = ?", (article_id,)),
        ):
            row = get_article_row(conn, str(article_id))
    payload = serialize_article(conn, row, user, include_content=True)
    if redirected_from:
        payload["redirected_from"] = redirected_from
        payload["canonical_slug"] = row["slug"]
    # Gene - Dec, 25, 2026: attach reading time, prev/next sibling links, and related guides
    allowed = allowed_audiences_for_user(user)
    prev_art, next_art = _fetch_prev_next_articles(conn, row, allowed)
    payload["reading_time_minutes"] = _estimate_reading_time_minutes(payload.get("content_md") or "")
    payload["prev_article"] = prev_art
    payload["next_article"] = next_art
    payload["related_articles"] = _fetch_related_articles(
        conn,
        row,
        allowed,
        payload.get("tags") or [],
        [sk.get("screen_key", "") for sk in (payload.get("screen_keys") or [])],
    )
    etag_fields = {k: v for k, v in payload.items() if k != "view_count"}
    etag = build_weak_etag("article", sorted(allowed), bool(user), etag_fields)
    not_modified = check_not_modified(request, response, etag)
    if not_modified is not None:
        return not_modified
    return payload


@router.post("/articles", status_code=201)
# def create_article(body: ArticleCreateRequest, user=Depends(require_staff), conn=Depends(get_db)):
def create_article(body: ArticleCreateRequest, request: Request, user=Depends(require_permission("articles.create_edit")), conn=Depends(get_db)):
    # Gene - Dec 15, 2026: Enforce audience permissions on article creation
    ensure_can_access_audience(user, body.audience)
    if body.status in ("published", "archived") and not has_permission(user, "articles.publish"):
        raise HTTPException(status_code=403, detail="Missing required permission: articles.publish")
    # Gene - Dec 26, 2026: Validate FK references upfront before INSERT
    _validate_article_fk_refs(
        conn,
        article_id=None,
        category_id=body.category_id,
        superseded_by_id=body.superseded_by_id,
        companion_article_id=body.companion_article_id,
    )
    now = utc_now_iso()
    slug = _unique_slug(conn, body.slug or body.title)
    conn.execute("DELETE FROM article_slug_redirects WHERE old_slug = ?", (slug,))
    pub_at = now if body.status == "published" else None
    review_due = _clean_optional_date(body.review_due_at)
    sched_pub = None if body.status in ("published", "archived") else _clean_optional_date(body.scheduled_publish_at)
    if sched_pub and not has_permission(user, "articles.publish"):
        raise HTTPException(status_code=403, detail="Missing required permission: articles.publish")

    # Gene - Dec, 17, 2026: Persist is_workflow when creating an article or workflow
    # Gene - Dec, 25, 2026: persist review_due_at and scheduled_publish_at on create
    # cur = conn.execute(
    #     """
    #     INSERT INTO articles (
    #         slug, title, summary, category_id, audience, doc_type, status, is_workflow,
    #         superseded_by_id, companion_article_id, content_md, tags_json,
    #         version_label, source_year, author_id, updated_by_id,
    #         published_at, created_at, updated_at
    #     ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    #     """,
    #     (...)
    # )
    cur = conn.execute(
        """
        INSERT INTO articles (
            slug, title, summary, category_id, audience, doc_type, status, is_workflow,
            superseded_by_id, companion_article_id, content_md, tags_json,
            version_label, source_year, author_id, updated_by_id,
            published_at, created_at, updated_at, edit_version, review_due_at, scheduled_publish_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
        """,
        (
            slug,
            body.title.strip(),
            body.summary.strip(),
            body.category_id,
            body.audience,
            body.doc_type,
            body.status,
            1 if body.is_workflow else 0,
            body.superseded_by_id,
            body.companion_article_id,
            body.content_md,
            json.dumps(body.tags),
            body.version_label,
            body.source_year,
            user["id"],
            user["id"],
            pub_at,
            now,
            now,
            review_due,
            sched_pub,
        ),
    )
    art_id = cur.lastrowid
    _replace_screen_keys(conn, art_id, body.screen_keys)
    save_article_content_and_sync(conn, art_id, body.content_md)

    conn.execute(
        """
        INSERT INTO article_revisions (
            article_id, revision_number, title, content_md,
            change_note, change_source, created_by, created_at
        ) VALUES (?, 1, ?, ?, ?, 'manual', ?, ?)
        """,
        (art_id, body.title.strip(), body.content_md, body.change_note or "Created article", user["id"], now),
    )
    row = get_article_row(conn, str(art_id))
    # Gene - Dec 22, 2026: Record structured initial field snapshot on article creation
    create_changes = compute_field_changes(
        None,
        {
            "title": body.title.strip(),
            "slug": slug,
            "summary": body.summary.strip(),
            "category_id": body.category_id,
            "audience": body.audience,
            "doc_type": body.doc_type,
            "status": body.status,
            "is_workflow": bool(body.is_workflow),
            "version_label": body.version_label,
            "source_year": body.source_year,
            "tags": body.tags,
            "screen_keys": [sk.screen_key.strip().upper() for sk in body.screen_keys if sk.screen_key.strip()],
            "content_md": body.content_md,
        },
        fields=(
            "title",
            "slug",
            "summary",
            "category_id",
            "audience",
            "doc_type",
            "status",
            "is_workflow",
            "version_label",
            "source_year",
            "tags",
            "screen_keys",
            "content_md",
        ),
        labels={
            "category_id": "Category ID",
            "doc_type": "Doc Type",
            "is_workflow": "Workflow",
            "version_label": "Version",
            "source_year": "Source Year",
            "screen_keys": "Screen Keys",
            "content_md": "Content",
        },
        long_text_fields={"content_md"},
    )
    # Gene - Dec 17, 2026: Record article lifecycle and media actions in audit trail
    log_audit(
        conn,
        action="article.create",
        entity_type="article",
        entity_id=art_id,
        target_label=body.title.strip(),
        summary=f"Created {body.status} article '{body.title.strip()}'",
        user=user,
        request=request,
        details={"slug": slug, "audience": body.audience, "status": body.status, "changes": create_changes},
    )
    return serialize_article(conn, row, user, include_content=True)


@router.patch("/articles/{article_id}")
# def update_article(article_id: int, body: ArticleUpdateRequest, user=Depends(require_staff), conn=Depends(get_db)):
def update_article(article_id: int, body: ArticleUpdateRequest, request: Request, user=Depends(require_permission("articles.create_edit")), conn=Depends(get_db)):
    existing = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found")
    # Gene - Dec 15, 2026: Enforce audience permissions on existing and target article audience
    ensure_can_access_audience(user, existing["audience"])
    if body.audience is not None:
        ensure_can_access_audience(user, body.audience)
    if body.status is not None and body.status != existing["status"] and body.status in ("published", "archived"):
        if not has_permission(user, "articles.publish"):
            raise HTTPException(status_code=403, detail="Missing required permission: articles.publish")

    # Gene - Dec, 25, 2026: enforce optimistic edit version check to prevent silent overwrites
    current_edit_version = int(existing["edit_version"] if "edit_version" in existing.keys() and existing["edit_version"] else 1)
    if body.expected_version is not None and int(body.expected_version) != current_edit_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Edit conflict: this guide was updated by another session (server version {current_edit_version}, "
                f"your draft is based on version {body.expected_version}). Reload or overwrite to continue."
            ),
        )

    now = utc_now_iso()
    title = body.title.strip() if body.title is not None else existing["title"]
    slug = _unique_slug(conn, body.slug, exclude_id=article_id) if body.slug else existing["slug"]
    summary = body.summary.strip() if body.summary is not None else existing["summary"]
    # Gene - Dec 26, 2026: Support explicitly clearing nullable fields to null via model_fields_set and validate FK refs
    category_id = body.category_id if "category_id" in body.model_fields_set else existing["category_id"]
    audience = body.audience if body.audience is not None else existing["audience"]
    doc_type = body.doc_type if body.doc_type is not None else existing["doc_type"]
    new_status = body.status if body.status is not None else existing["status"]
    content_md = body.content_md if body.content_md is not None else existing["content_md"]
    tags_json = json.dumps(body.tags) if body.tags is not None else existing["tags_json"]
    version_label = body.version_label if body.version_label is not None else existing["version_label"]
    source_year = body.source_year if "source_year" in body.model_fields_set else existing["source_year"]
    companion_id = body.companion_article_id if "companion_article_id" in body.model_fields_set else existing["companion_article_id"]
    superseded_id = body.superseded_by_id if "superseded_by_id" in body.model_fields_set else existing["superseded_by_id"]
    _validate_article_fk_refs(
        conn,
        article_id=article_id,
        category_id=category_id,
        superseded_by_id=superseded_id,
        companion_article_id=companion_id,
    )

    if "review_due_at" in body.model_fields_set:
        review_due = _clean_optional_date(body.review_due_at)
    else:
        review_due = existing["review_due_at"] if "review_due_at" in existing.keys() else None

    if new_status in ("published", "archived"):
        sched_pub = None
    elif "scheduled_publish_at" in body.model_fields_set:
        sched_pub = _clean_optional_date(body.scheduled_publish_at)
        if sched_pub and not has_permission(user, "articles.publish"):
            raise HTTPException(status_code=403, detail="Missing required permission: articles.publish")
    else:
        sched_pub = existing["scheduled_publish_at"] if "scheduled_publish_at" in existing.keys() else None

    pub_at = existing["published_at"]
    if new_status == "published" and not pub_at:
        pub_at = now

    # Gene - Dec, 17, 2026: Preserve or update is_workflow on article edit
    # Gene - Dec, 25, 2026: increment edit_version and persist review_due_at and scheduled_publish_at
    # conn.execute(
    #     """
    #     UPDATE articles
    #     SET slug = ?, title = ?, summary = ?, category_id = ?, audience = ?, doc_type = ?,
    #         status = ?, is_workflow = ?, superseded_by_id = ?, companion_article_id = ?, tags_json = ?,
    #         version_label = ?, source_year = ?, updated_by_id = ?, published_at = ?, updated_at = ?
    #     WHERE id = ?
    #     """,
    #     (...)
    # )
    is_workflow_val = int(body.is_workflow) if body.is_workflow is not None else int(existing["is_workflow"] or 0)
    next_edit_version = current_edit_version + 1
    conn.execute(
        """
        UPDATE articles
        SET slug = ?, title = ?, summary = ?, category_id = ?, audience = ?, doc_type = ?,
            status = ?, is_workflow = ?, superseded_by_id = ?, companion_article_id = ?, tags_json = ?,
            version_label = ?, source_year = ?, updated_by_id = ?, published_at = ?, updated_at = ?,
            edit_version = ?, review_due_at = ?, scheduled_publish_at = ?
        WHERE id = ?
        """,
        (
            slug, title, summary, category_id, audience, doc_type,
            new_status, is_workflow_val, superseded_id, companion_id, tags_json,
            version_label, source_year, user["id"], pub_at, now,
            next_edit_version, review_due, sched_pub, article_id,
        ),
    )
    # Gene - Dec 26, 2026: Preserve old slug as automatic redirect when an article slug is renamed
    _record_slug_redirect(conn, article_id, existing["slug"], slug, now)

    # Gene - Dec 22, 2026: Snapshot existing screen keys before replacement for field-level audit diff
    before_screen_keys: list[str] = []
    if body.screen_keys is not None:
        sk_before_rows = conn.execute(
            "SELECT screen_key FROM article_screen_keys WHERE article_id = ? ORDER BY is_primary DESC, id ASC",
            (article_id,),
        ).fetchall()
        before_screen_keys = [r["screen_key"] for r in sk_before_rows if r["screen_key"]]
        _replace_screen_keys(conn, article_id, body.screen_keys)

    save_article_content_and_sync(conn, article_id, content_md)

    # Gene - Dec 12, 2026: Record new revision whenever title or content changes
    if title != existing["title"] or content_md != existing["content_md"] or body.change_source != "manual":
        max_rev = conn.execute(
            "SELECT COALESCE(MAX(revision_number), 0) FROM article_revisions WHERE article_id = ?",
            (article_id,),
        ).fetchone()[0]
        conn.execute(
            """
            INSERT INTO article_revisions (
                article_id, revision_number, title, content_md,
                change_note, change_source, created_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (article_id, max_rev + 1, title, content_md, body.change_note or "Updated", body.change_source, user["id"], now),
        )

    row = get_article_row(conn, str(article_id))
    # changed = [
    #     k
    #     for k in ("title", "slug", "summary", "category_id", "audience", "doc_type", "status", "content_md", "tags", "screen_keys")
    #     if getattr(body, k) is not None
    # ]
    changed = [
        k
        for k in ("title", "slug", "summary", "category_id", "audience", "doc_type", "status", "is_workflow", "content_md", "tags", "screen_keys")
        if getattr(body, k) is not None
    ]
    # Gene - Dec 22, 2026: Capture structured Before/After field diffs on article update
    try:
        old_tags = json.loads(existing["tags_json"] or "[]")
    except json.JSONDecodeError:
        old_tags = []
    try:
        new_tags = json.loads(tags_json or "[]")
    except json.JSONDecodeError:
        new_tags = []
    before_snapshot = {
        "title": existing["title"],
        "slug": existing["slug"],
        "summary": existing["summary"],
        "category_id": existing["category_id"],
        "audience": existing["audience"],
        "doc_type": existing["doc_type"],
        "status": existing["status"],
        "is_workflow": bool(existing["is_workflow"]),
        "version_label": existing["version_label"],
        "source_year": existing["source_year"],
        "superseded_by_id": existing["superseded_by_id"],
        "companion_article_id": existing["companion_article_id"],
        "tags": old_tags,
        "content_md": existing["content_md"],
    }
    after_snapshot = {
        "title": title,
        "slug": slug,
        "summary": summary,
        "category_id": category_id,
        "audience": audience,
        "doc_type": doc_type,
        "status": new_status,
        "is_workflow": bool(is_workflow_val),
        "version_label": version_label,
        "source_year": source_year,
        "superseded_by_id": superseded_id,
        "companion_article_id": companion_id,
        "tags": new_tags,
        "content_md": content_md,
    }
    diff_fields = [
        "title",
        "slug",
        "summary",
        "category_id",
        "audience",
        "doc_type",
        "status",
        "is_workflow",
        "version_label",
        "source_year",
        "superseded_by_id",
        "companion_article_id",
        "tags",
        "content_md",
    ]
    if body.screen_keys is not None:
        before_snapshot["screen_keys"] = before_screen_keys
        after_snapshot["screen_keys"] = [sk.screen_key.strip().upper() for sk in body.screen_keys if sk.screen_key.strip()]
        diff_fields.append("screen_keys")
    field_changes = compute_field_changes(
        before_snapshot,
        after_snapshot,
        fields=diff_fields,
        labels={
            "category_id": "Category ID",
            "doc_type": "Doc Type",
            "is_workflow": "Workflow",
            "version_label": "Version",
            "source_year": "Source Year",
            "superseded_by_id": "Superseded By ID",
            "companion_article_id": "Companion Article ID",
            "screen_keys": "Screen Keys",
            "content_md": "Content",
        },
        long_text_fields={"content_md"},
    )
    log_audit(
        conn,
        action="article.update",
        entity_type="article",
        entity_id=article_id,
        target_label=title,
        summary=format_changes_summary(f"Updated article '{title}' ({body.change_note or 'Updated'})", field_changes),
        user=user,
        request=request,
        details={
            "changed_fields": changed,
            "status": new_status,
            "change_note": body.change_note or "",
            "changes": field_changes,
        },
    )
    return serialize_article(conn, row, user, include_content=True)


@router.post("/articles/{article_id}/status")
def transition_article_status(article_id: int, body: ArticleStatusRequest, request: Request, user=Depends(require_staff), conn=Depends(get_db)):
    needed = "articles.publish" if body.status in ("published", "archived") else "articles.create_edit"
    if not has_permission(user, needed):
        raise HTTPException(status_code=403, detail=f"Missing required permission: {needed}")
    existing = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found")
    # Gene - Dec 15, 2026: Enforce audience permissions on status transitions
    ensure_can_access_audience(user, existing["audience"])
    now = utc_now_iso()
    pub_at = existing["published_at"] or (now if body.status == "published" else None)
    sup_id = body.superseded_by_id if body.status == "archived" else existing["superseded_by_id"]
    _validate_article_fk_refs(
        conn,
        article_id=article_id,
        category_id=None,
        superseded_by_id=sup_id,
        companion_article_id=None,
    )
    # Gene - Dec 26, 2026: Clear scheduled_publish_at on manual publish/archive and increment edit_version
    next_sched = None if body.status in ("published", "archived") else (
        existing["scheduled_publish_at"] if "scheduled_publish_at" in existing.keys() else None
    )

    conn.execute(
        """
        UPDATE articles
        SET status = ?, superseded_by_id = ?, published_at = ?, scheduled_publish_at = ?,
            edit_version = COALESCE(edit_version, 1) + 1, updated_by_id = ?, updated_at = ?
        WHERE id = ?
        """,
        (body.status, sup_id, pub_at, next_sched, user["id"], now, article_id),
    )
    sync_article_fts(conn, article_id)
    row = get_article_row(conn, str(article_id))
    # Gene - Dec 22, 2026: Record structured Before/After diff for status transition
    status_changes = compute_field_changes(
        {"status": existing["status"], "superseded_by_id": existing["superseded_by_id"]},
        {"status": body.status, "superseded_by_id": sup_id},
        fields=("status", "superseded_by_id"),
        labels={"superseded_by_id": "Superseded By ID"},
    )
    log_audit(
        conn,
        action="article.status",
        entity_type="article",
        entity_id=article_id,
        target_label=existing["title"],
        summary=f"Changed '{existing['title']}' status {existing['status']} -> {body.status}",
        user=user,
        request=request,
        details={"from_status": existing["status"], "to_status": body.status, "changes": status_changes},
    )
    return serialize_article(conn, row, user, include_content=False)


@router.delete("/articles/{article_id}")
# def delete_article(article_id: int, user=Depends(require_roles("admin", "editor")), conn=Depends(get_db)):
def delete_article(article_id: int, request: Request, user=Depends(require_permission("articles.delete")), conn=Depends(get_db)):
    # Gene - Dec 15, 2026: Restrict permanent deletion to admin/editor with audience check
    existing = conn.execute("SELECT id, title, slug, audience, status, doc_type FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found")
    ensure_can_access_audience(user, existing["audience"])
    conn.execute("DELETE FROM articles WHERE id = ?", (article_id,))
    conn.execute("DELETE FROM articles_fts WHERE article_id = ?", (str(article_id),))
    # Gene - Dec 22, 2026: Record deleted article summary fields in audit diff
    delete_changes = compute_field_changes(
        {
            "title": existing["title"],
            "slug": existing["slug"],
            "audience": existing["audience"],
            "status": existing["status"],
            "doc_type": existing["doc_type"],
        },
        {},
        fields=("title", "slug", "audience", "status", "doc_type"),
        labels={"doc_type": "Doc Type"},
    )
    log_audit(
        conn,
        action="article.delete",
        entity_type="article",
        entity_id=article_id,
        target_label=existing["title"],
        summary=f"Deleted article '{existing['title']}'",
        user=user,
        request=request,
        details={"audience": existing["audience"], "changes": delete_changes},
    )
    return {"ok": True}


# Gene - Dec, 16, 2026: Duplicate an existing article into a fresh draft copy
@router.post("/articles/{article_id}/duplicate", status_code=201)
# def duplicate_article(article_id: int, user=Depends(require_staff), conn=Depends(get_db)):
def duplicate_article(article_id: int, request: Request, user=Depends(require_permission("articles.create_edit")), conn=Depends(get_db)):
    existing = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found")
    ensure_can_access_audience(user, existing["audience"])

    now = utc_now_iso()
    copy_title = f"{existing['title']} (Copy)"
    copy_slug = _unique_slug(conn, f"{existing['slug']}-copy")
    # Gene - Dec, 17, 2026: Preserve is_workflow flag when duplicating a workflow
    # cur = conn.execute(
    #     """
    #     INSERT INTO articles (
    #         slug, title, summary, category_id, audience, doc_type, status,
    #         content_md, tags_json, version_label, source_year,
    #         author_id, updated_by_id, created_at, updated_at
    #     ) VALUES (?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?, ?, ?, ?, ?, ?)
    #     """,
    #     (
    #         copy_slug,
    #         copy_title,
    #         existing["summary"],
    #         existing["category_id"],
    #         existing["audience"],
    #         existing["doc_type"],
    #         existing["content_md"],
    #         existing["tags_json"],
    #         existing["version_label"],
    #         existing["source_year"],
    #         user["id"],
    #         user["id"],
    #         now,
    #         now,
    #     ),
    # )
    cur = conn.execute(
        """
        INSERT INTO articles (
            slug, title, summary, category_id, audience, doc_type, status, is_workflow,
            content_md, tags_json, version_label, source_year,
            author_id, updated_by_id, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            copy_slug,
            copy_title,
            existing["summary"],
            existing["category_id"],
            existing["audience"],
            existing["doc_type"],
            int(existing["is_workflow"] or 0),
            existing["content_md"],
            existing["tags_json"],
            existing["version_label"],
            existing["source_year"],
            user["id"],
            user["id"],
            now,
            now,
        ),
    )
    new_id = cur.lastrowid
    save_article_content_and_sync(conn, new_id, existing["content_md"] or "")
    conn.execute(
        """
        INSERT INTO article_revisions (
            article_id, revision_number, title, content_md,
            change_note, change_source, created_by, created_at
        ) VALUES (?, 1, ?, ?, ?, 'manual', ?, ?)
        """,
        (new_id, copy_title, existing["content_md"] or "", f"Duplicated from #{article_id}", user["id"], now),
    )
    row = get_article_row(conn, str(new_id))
    log_audit(
        conn,
        action="article.duplicate",
        entity_type="article",
        entity_id=new_id,
        target_label=copy_title,
        summary=f"Duplicated article #{article_id} into '{copy_title}'",
        user=user,
        request=request,
        details={"source_article_id": article_id},
    )
    return serialize_article(conn, row, user, include_content=True)


# Gene - Dec, 16, 2026: Bulk publish, draft, archive, or delete articles in Studio All Articles
@router.post("/articles/bulk-action")
def bulk_article_action(body: ArticleBulkActionRequest, request: Request, user=Depends(require_staff), conn=Depends(get_db)):
    # Gene - Dec, 16, 2026: Check granular permissions per bulk action
    # if body.action == "delete" and user["role"] not in ("admin", "editor"):
    #     raise HTTPException(status_code=403, detail="Only admins and editors can permanently delete articles")
    needed = (
        "articles.delete"
        if body.action == "delete"
        else ("articles.publish" if body.action in ("publish", "archive") else "articles.create_edit")
    )
    if not has_permission(user, needed):
        raise HTTPException(status_code=403, detail=f"Missing required permission: {needed}")

    now = utc_now_iso()
    updated = 0
    for aid in body.article_ids:
        existing = conn.execute("SELECT * FROM articles WHERE id = ?", (aid,)).fetchone()
        if not existing:
            continue
        ensure_can_access_audience(user, existing["audience"])

        if body.action == "delete":
            conn.execute("DELETE FROM articles WHERE id = ?", (aid,))
            conn.execute("DELETE FROM articles_fts WHERE article_id = ?", (str(aid),))
            # Gene - Dec 22, 2026: Log per-article deletion event for record history drawer
            del_changes = compute_field_changes(
                {"title": existing["title"], "status": existing["status"], "audience": existing["audience"]},
                {},
                fields=("title", "status", "audience"),
            )
            log_audit(
                conn,
                action="article.delete",
                entity_type="article",
                entity_id=aid,
                target_label=existing["title"],
                summary=f"Deleted article '{existing['title']}' via bulk action",
                user=user,
                request=request,
                details={"via": "bulk_action", "audience": existing["audience"], "changes": del_changes},
            )
            updated += 1
            continue

        next_status = {"publish": "published", "draft": "draft", "archive": "archived"}[body.action]
        pub_at = existing["published_at"] or (now if next_status == "published" else None)
        # Gene - Dec 26, 2026: Clear scheduled_publish_at on publish/archive and increment edit_version during bulk transitions
        next_sched = None if next_status in ("published", "archived") else (
            existing["scheduled_publish_at"] if "scheduled_publish_at" in existing.keys() else None
        )
        conn.execute(
            """
            UPDATE articles
            SET status = ?, published_at = ?, scheduled_publish_at = ?,
                edit_version = COALESCE(edit_version, 1) + 1, updated_by_id = ?, updated_at = ?
            WHERE id = ?
            """,
            (next_status, pub_at, next_sched, user["id"], now, aid),
        )
        sync_article_fts(conn, aid)
        # Gene - Dec 22, 2026: Log per-article status diff so bulk actions appear in record history
        bulk_changes = compute_field_changes(
            {"status": existing["status"]},
            {"status": next_status},
            fields=("status",),
        )
        log_audit(
            conn,
            action="article.status",
            entity_type="article",
            entity_id=aid,
            target_label=existing["title"],
            summary=f"Changed '{existing['title']}' status {existing['status']} -> {next_status} (bulk)",
            user=user,
            request=request,
            details={
                "via": "bulk_action",
                "from_status": existing["status"],
                "to_status": next_status,
                "changes": bulk_changes,
            },
        )
        updated += 1

    log_audit(
        conn,
        action="article.bulk_action",
        entity_type="article",
        target_label=f"{body.action} ({updated})",
        summary=f"Bulk {body.action} applied to {updated} article(s)",
        user=user,
        request=request,
        details={"action": body.action, "updated": updated, "article_ids": body.article_ids[:50]},
    )
    return {"ok": True, "updated": updated}


@router.get("/articles/{article_id}/revisions")
def list_revisions(article_id: int, user=Depends(require_staff), conn=Depends(get_db)):
    existing = conn.execute("SELECT id, audience FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found")
    # Gene - Dec 15, 2026: Prevent unauthorized staff roles from reading restricted article revisions
    ensure_can_access_audience(user, existing["audience"])
    rows = conn.execute(
        """
        SELECT r.*, u.full_name AS author_name, u.email AS author_email
        FROM article_revisions r
        LEFT JOIN users u ON u.id = r.created_by
        WHERE r.article_id = ?
        ORDER BY r.revision_number DESC
        """,
        (article_id,),
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/articles/{article_id}/revisions/{revision_id}/rollback")
# def rollback_revision(article_id: int, revision_id: int, user=Depends(require_staff), conn=Depends(get_db)):
def rollback_revision(article_id: int, revision_id: int, request: Request, user=Depends(require_permission("articles.create_edit")), conn=Depends(get_db)):
    existing = conn.execute("SELECT id, title, audience, content_md FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found")
    # Gene - Dec 15, 2026: Enforce audience permissions before revision rollback
    ensure_can_access_audience(user, existing["audience"])
    rev = conn.execute(
        "SELECT * FROM article_revisions WHERE id = ? AND article_id = ?",
        (revision_id, article_id),
    ).fetchone()
    if not rev:
        raise HTTPException(status_code=404, detail="Revision not found")

    now = utc_now_iso()
    # Gene - Dec 26, 2026: Increment edit_version on revision rollback so open editor sessions detect the change
    conn.execute(
        "UPDATE articles SET title = ?, edit_version = COALESCE(edit_version, 1) + 1, updated_by_id = ?, updated_at = ? WHERE id = ?",
        (rev["title"], user["id"], now, article_id),
    )
    save_article_content_and_sync(conn, article_id, rev["content_md"])

    max_rev = conn.execute(
        "SELECT COALESCE(MAX(revision_number), 0) FROM article_revisions WHERE article_id = ?",
        (article_id,),
    ).fetchone()[0]
    conn.execute(
        """
        INSERT INTO article_revisions (
            article_id, revision_number, title, content_md,
            change_note, change_source, created_by, created_at
        ) VALUES (?, ?, ?, ?, ?, 'rollback', ?, ?)
        """,
        (
            article_id,
            max_rev + 1,
            rev["title"],
            rev["content_md"],
            f"Rolled back to revision #{rev['revision_number']}",
            user["id"],
            now,
        ),
    )
    row = get_article_row(conn, str(article_id))
    # Gene - Dec 22, 2026: Record structured title/content diff on revision rollback
    rollback_changes = compute_field_changes(
        {"title": existing["title"], "content_md": existing["content_md"]},
        {"title": rev["title"], "content_md": rev["content_md"]},
        fields=("title", "content_md"),
        labels={"content_md": "Content"},
        long_text_fields={"content_md"},
    )
    log_audit(
        conn,
        action="article.rollback",
        entity_type="article",
        entity_id=article_id,
        target_label=rev["title"],
        summary=format_changes_summary(f"Rolled back '{rev['title']}' to revision #{rev['revision_number']}", rollback_changes),
        user=user,
        request=request,
        details={"revision_id": revision_id, "revision_number": rev["revision_number"], "changes": rollback_changes},
    )
    return serialize_article(conn, row, user, include_content=True)


# Gene - Dec 26, 2026: Manage slug redirect history and one-click Mark Reviewed lifecycle cadence
@router.get("/articles/{article_id}/redirects")
def list_article_redirects(article_id: int, user=Depends(require_staff), conn=Depends(get_db)):
    existing = conn.execute("SELECT id, audience FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found")
    ensure_can_access_audience(user, existing["audience"])
    rows = conn.execute(
        "SELECT old_slug, article_id, created_at FROM article_slug_redirects WHERE article_id = ? ORDER BY created_at DESC",
        (article_id,),
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.delete("/articles/{article_id}/redirects/{old_slug}")
def delete_article_redirect(
    article_id: int,
    old_slug: str,
    user=Depends(require_permission("articles.create_edit")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT id, audience FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found")
    ensure_can_access_audience(user, existing["audience"])
    res = conn.execute(
        "DELETE FROM article_slug_redirects WHERE article_id = ? AND old_slug = ?",
        (article_id, old_slug),
    )
    if res.rowcount == 0:
        raise HTTPException(status_code=404, detail="Redirect not found")
    return {"ok": True, "deleted_slug": old_slug}


@router.post("/articles/{article_id}/mark-reviewed")
def mark_article_reviewed(
    article_id: int,
    request: Request,
    body: MarkArticleReviewedRequest | None = None,
    next_review_days: int = Query(default=180, ge=0, le=1825),
    user=Depends(require_permission("articles.create_edit")),
    conn=Depends(get_db),
):
    """Mark an article as reviewed today and roll review_due_at forward (or clear when next_review_days=0)."""
    from datetime import datetime, timedelta, timezone

    # Gene - Dec 30, 2026: Respect JSON body next_review_days when sent by StudioDashboardView or StudioEditorView
    effective_days = (
        int(body.next_review_days)
        if (body is not None and body.next_review_days is not None)
        else int(next_review_days)
    )
    existing = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Article not found")
    ensure_can_access_audience(user, existing["audience"])
    now = utc_now_iso()
    next_due = (
        (datetime.now(timezone.utc).date() + timedelta(days=effective_days)).isoformat()
        if effective_days > 0
        else None
    )
    conn.execute(
        """
        UPDATE articles
        SET review_due_at = ?, edit_version = COALESCE(edit_version, 1) + 1,
            updated_by_id = ?, updated_at = ?
        WHERE id = ?
        """,
        (next_due, user["id"], now, article_id),
    )
    log_audit(
        conn,
        action="article.review",
        entity_type="article",
        entity_id=article_id,
        target_label=existing["title"],
        summary=f"Marked '{existing['title']}' reviewed" + (f" (next review {next_due})" if next_due else " (cleared review date)"),
        user=user,
        request=request,
        details={"previous_review_due_at": existing["review_due_at"], "next_review_due_at": next_due},
    )
    row = get_article_row(conn, str(article_id))
    return serialize_article(conn, row, user, include_content=False)


# Gene - Dec, 17, 2026: Cap uploaded screenshot size at 15 MB
MAX_MEDIA_UPLOAD_BYTES = 15 * 1024 * 1024


@router.post("/media/upload")
# async def upload_media(file: UploadFile = File(...), user=Depends(require_staff), conn=Depends(get_db)):
# async def upload_media(request: Request, file: UploadFile = File(...), user=Depends(require_permission("media.upload")), conn=Depends(get_db)):
async def upload_media(
    request: Request,
    file: UploadFile = File(...),
    category_id: int | None = Form(default=None),
    user=Depends(require_permission("media.upload")),
    conn=Depends(get_db),
):
    # raw = await file.read()
    raw = await file.read(MAX_MEDIA_UPLOAD_BYTES + 1)
    if len(raw) > MAX_MEDIA_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image exceeds the 15 MB upload limit")
    if not raw:
        raise HTTPException(status_code=400, detail="Empty file")
    # Gene - Dec 15, 2026: Reject SVGs and non-raster uploads to prevent stored XSS on /media
    fname_lower = (file.filename or "").lower().strip()
    if fname_lower.endswith((".svg", ".svgz")):
        raise HTTPException(status_code=400, detail="Only valid raster images (PNG, JPG, GIF, WebP) are allowed")
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.verify()
    except Exception:
        raise HTTPException(status_code=400, detail="Only valid raster images (PNG, JPG, GIF, WebP) are allowed")
    # url = save_image_bytes(conn, raw, file.filename or "screenshot.png", file.filename or "Screenshot")
    # log_audit(
    #     conn,
    #     action="media.upload",
    #     entity_type="media",
    #     target_label=file.filename or "screenshot.png",
    #     summary=f"Uploaded media asset '{file.filename or 'screenshot.png'}'",
    #     user=user,
    #     request=request,
    #     details={"url": url, "size_bytes": len(raw)},
    # )
    # return {"url": url}
    # Gene - Dec, 19, 2026: validate optional category before writing image bytes
    resolved_category_id = resolve_media_category(conn, user, category_id)
    url = save_image_bytes(
        conn,
        raw,
        file.filename or "screenshot.png",
        file.filename or "Screenshot",
        category_id=resolved_category_id,
    )
    storage_path = url.removeprefix("/media/")
    stored = conn.execute(
        """
        SELECT m.id, m.category_id, c.default_audience AS category_audience
        FROM media_assets m
        LEFT JOIN categories c ON c.id = m.category_id
        WHERE m.storage_path = ?
        """,
        (storage_path,),
    ).fetchone()
    response_category_id = None
    if stored and stored["category_id"] is not None:
        if not stored["category_audience"] or stored["category_audience"] in allowed_audiences_for_user(user):
            response_category_id = stored["category_id"]
    # Gene - Dec 22, 2026: Link uploaded media audit entry to media_assets.id for per-record history
    log_audit(
        conn,
        action="media.upload",
        entity_type="media",
        entity_id=stored["id"] if stored else "",
        target_label=file.filename or "screenshot.png",
        summary=f"Uploaded media asset '{file.filename or 'screenshot.png'}'",
        user=user,
        request=request,
        details={"url": url, "size_bytes": len(raw), "category_id": response_category_id},
    )
    return {"url": url, "category_id": response_category_id}
