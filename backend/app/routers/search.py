# Gene - Dec 12, 2026: Sub-20ms SQLite FTS5 BM25 search + client MiniSearch index endpoints
from datetime import datetime, timedelta, timezone
import json
import re
import time
from typing import Any
# from fastapi import APIRouter, Depends, Query, Request
# Gene - Dec, 25, 2026: import Response and weak ETag helper for client search index caching
from fastapi import APIRouter, Depends, Query, Request, Response
from ..auth import allowed_audiences_for_user, get_current_user_optional
from ..database import get_db, utc_now_iso
from ..http_cache import build_weak_etag, check_not_modified
# Gene - Dec, 25, 2026: throttle public search_logs writes and prune stale entries periodically
from ..rate_limit import search_log_limiter

router = APIRouter(prefix="/api/v1/search", tags=["search"])
_search_log_writes = 0


def _build_fts_query(raw_q: str) -> str:
    tokens = re.findall(r"[a-zA-Z0-9]+", raw_q.strip())
    if not tokens:
        return ""
    # Prefix wildcard matching on last token for instant search-as-you-type
    parts = [f'"{t}"*' for t in tokens[:8]]
    return " AND ".join(parts)


@router.get("")
def search_articles(
    request: Request,
    q: str = Query(default="", max_length=200),
    category: str | None = None,
    doc_type: str | None = None,
    audience: str | None = None,
    year: int | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    started = time.perf_counter()
    allowed = allowed_audiences_for_user(user)
    if audience and audience not in allowed:
        return {"items": [], "total": 0, "facets": {}, "took_ms": 0.0}

    target_audiences = [audience] if audience else allowed
    aud_placeholders = ",".join("?" for _ in target_audiences)

    fts_expr = _build_fts_query(q)
    if not fts_expr:
        return {"items": [], "total": 0, "facets": {}, "took_ms": 0.0}

    extra_filters = []
    extra_params: list[Any] = []
    if category:
        extra_filters.append("c.slug = ?")
        extra_params.append(category)
    if doc_type:
        extra_filters.append("a.doc_type = ?")
        extra_params.append(doc_type)
    if year:
        extra_filters.append("a.source_year = ?")
        extra_params.append(year)

    extra_sql = (" AND " + " AND ".join(extra_filters)) if extra_filters else ""

    rows = conn.execute(
        f"""
        SELECT a.id, a.slug, a.title, a.summary, a.audience, a.doc_type, a.source_year,
               a.updated_at, a.toc_json, a.tags_json,
               c.name AS category_name, c.slug AS category_slug,
               snippet(articles_fts, 6, '<mark>', '</mark>', ' ... ', 28) AS body_snippet,
               snippet(articles_fts, 1, '<mark>', '</mark>', '', 16) AS title_highlight,
               bm25(articles_fts, 0.0, 10.0, 5.0, 4.0, 6.0, 6.0, 1.0) AS rank_score
        FROM articles_fts
        JOIN articles a ON a.id = CAST(articles_fts.article_id AS INTEGER)
        LEFT JOIN categories c ON c.id = a.category_id
        WHERE articles_fts MATCH ?
          AND a.status = 'published'
          AND a.audience IN ({aud_placeholders})
          {extra_sql}
        ORDER BY rank_score ASC
        LIMIT ?
        """,
        (fts_expr, *target_audiences, *extra_params, limit),
    ).fetchall()

    # Fallback OR-search if strict AND yields zero matches (handles multi-word typos/synonyms gracefully)
    if not rows and len(re.findall(r"[a-zA-Z0-9]+", q)) > 1:
        or_expr = " OR ".join(f'"{t}"*' for t in re.findall(r"[a-zA-Z0-9]+", q)[:8])
        rows = conn.execute(
            f"""
            SELECT a.id, a.slug, a.title, a.summary, a.audience, a.doc_type, a.source_year,
                   a.updated_at, a.toc_json, a.tags_json,
                   c.name AS category_name, c.slug AS category_slug,
                   snippet(articles_fts, 6, '<mark>', '</mark>', ' ... ', 28) AS body_snippet,
                   -- Gene - Dec 15, 2026: Match primary query column indices and 7 bm25 weights (article_id is col 0)
                   snippet(articles_fts, 1, '<mark>', '</mark>', '', 16) AS title_highlight,
                   bm25(articles_fts, 0.0, 10.0, 5.0, 4.0, 6.0, 6.0, 1.0) AS rank_score
            FROM articles_fts
            JOIN articles a ON a.id = CAST(articles_fts.article_id AS INTEGER)
            LEFT JOIN categories c ON c.id = a.category_id
            WHERE articles_fts MATCH ?
              AND a.status = 'published'
              AND a.audience IN ({aud_placeholders})
              {extra_sql}
            ORDER BY rank_score ASC
            LIMIT ?
            """,
            (or_expr, *target_audiences, *extra_params, limit),
        ).fetchall()

    q_tokens = [t.lower() for t in re.findall(r"[a-zA-Z0-9]+", q)]
    items: list[dict[str, Any]] = []
    facet_categories: dict[str, int] = {}
    facet_doc_types: dict[str, int] = {}
    facet_audiences: dict[str, int] = {}

    for r in rows:
        try:
            toc = json.loads(r["toc_json"] or "[]")
        except json.JSONDecodeError:
            toc = []
        matched_section = None
        for h in toc:
            htext = (h.get("text") or "").lower()
            if any(tok in htext for tok in q_tokens):
                matched_section = {"id": h.get("id"), "text": h.get("text")}
                break

        cat_slug = r["category_slug"] or "general"
        facet_categories[cat_slug] = facet_categories.get(cat_slug, 0) + 1
        facet_doc_types[r["doc_type"]] = facet_doc_types.get(r["doc_type"], 0) + 1
        facet_audiences[r["audience"]] = facet_audiences.get(r["audience"], 0) + 1

        items.append(
            {
                "id": r["id"],
                "slug": r["slug"],
                "title": r["title"],
                "summary": r["summary"],
                "audience": r["audience"],
                "doc_type": r["doc_type"],
                "source_year": r["source_year"],
                "updated_at": r["updated_at"],
                "category_name": r["category_name"] or "General",
                "category_slug": cat_slug,
                "snippet": r["body_snippet"] or r["summary"],
                "matched_section": matched_section,
            }
        )

    # Log searches for analytics
    # if q.strip():
    #     conn.execute(
    #         "INSERT INTO search_logs (query, result_count, audience_scope, created_at) VALUES (?, ?, ?, ?)",
    #         (q.strip()[:200], len(items), ",".join(target_audiences), utc_now_iso()),
    #     )
    # Gene - Dec, 25, 2026: throttle search_logs inserts per IP and prune rows older than 180 days
    global _search_log_writes
    if q.strip() and search_log_limiter.allow(request):
        conn.execute(
            "INSERT INTO search_logs (query, result_count, audience_scope, created_at) VALUES (?, ?, ?, ?)",
            (q.strip()[:200], len(items), ",".join(target_audiences), utc_now_iso()),
        )
        _search_log_writes += 1
        if _search_log_writes % 200 == 0:
            cutoff = (datetime.now(timezone.utc) - timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%SZ")
            conn.execute("DELETE FROM search_logs WHERE created_at < ?", (cutoff,))

    took_ms = round((time.perf_counter() - started) * 1000, 2)
    return {
        "items": items,
        "total": len(items),
        "facets": {
            "categories": facet_categories,
            "doc_types": facet_doc_types,
            "audiences": facet_audiences,
        },
        "took_ms": took_ms,
    }


# @router.get("/index")
# def client_search_index(user=Depends(get_current_user_optional), conn=Depends(get_db)):
# Gene - Dec, 25, 2026: support weak ETag and 304 Not Modified on /search/index
@router.get("/index")
def client_search_index(
    request: Request,
    response: Response,
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    """Compact audience-scoped index payload for instant client-side MiniSearch autocomplete."""
    allowed = allowed_audiences_for_user(user)
    placeholders = ",".join("?" for _ in allowed)

    rows = conn.execute(
        f"""
        SELECT a.id, a.slug, a.title, a.summary, a.audience, a.doc_type, a.source_year,
               a.toc_json, a.tags_json, COALESCE(c.name, 'General') AS category_name,
               COALESCE(c.slug, 'general') AS category_slug
        FROM articles a
        LEFT JOIN categories c ON c.id = a.category_id
        WHERE a.status = 'published' AND a.audience IN ({placeholders})
        ORDER BY a.updated_at DESC
        """,
        (*allowed,),
    ).fetchall()

    sk_rows = conn.execute("SELECT article_id, screen_key FROM article_screen_keys").fetchall()
    sk_map: dict[int, list[str]] = {}
    for sr in sk_rows:
        sk_map.setdefault(sr["article_id"], []).append(sr["screen_key"])

    docs = []
    for r in rows:
        try:
            toc = json.loads(r["toc_json"] or "[]")
        except json.JSONDecodeError:
            toc = []
        try:
            tags = json.loads(r["tags_json"] or "[]")
        except json.JSONDecodeError:
            tags = []
        docs.append(
            {
                "id": r["id"],
                "slug": r["slug"],
                "title": r["title"],
                "summary": r["summary"],
                "headings": " | ".join(h.get("text", "") for h in toc),
                "tags": " ".join(str(t) for t in tags),
                "screen_keys": " ".join(sk_map.get(r["id"], [])),
                "category_name": r["category_name"],
                "category_slug": r["category_slug"],
                "doc_type": r["doc_type"],
                "audience": r["audience"],
                "source_year": r["source_year"],
            }
        )

    # return {"items": docs}
    # Gene - Dec, 25, 2026: emit weak ETag and return 304 when search index is unchanged
    payload = {"items": docs}
    etag = build_weak_etag("search-index", sorted(allowed), payload)
    not_modified = check_not_modified(request, response, etag)
    if not_modified is not None:
        return not_modified
    return payload
