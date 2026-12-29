# Gene - Dec 12, 2026: Sub-20ms SQLite FTS5 BM25 search + client MiniSearch index endpoints
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
import json
import re
import time
from typing import Any
# from fastapi import APIRouter, Depends, Query, Request
# Gene - Dec, 25, 2026: import Response and weak ETag helper for client search index caching
from fastapi import APIRouter, Depends, Query, Request, Response
from ..auth import allowed_audiences_for_user, get_current_user_optional
# from ..database import get_db, utc_now_iso
# Gene - Dec, 25, 2026: auto-promote due scheduled articles before search queries and index generation
# Gene - Dec 30, 2026: Use best-effort write helper so search_logs inserts never stall GET /search during scans
from ..database import get_db, promote_due_scheduled_articles, try_best_effort_write, utc_now_iso
from ..http_cache import build_weak_etag, check_not_modified
# Gene - Dec, 25, 2026: throttle public search_logs writes and prune stale entries periodically
from ..rate_limit import search_log_limiter

router = APIRouter(prefix="/api/v1/search", tags=["search"])
_search_log_writes = 0


def _build_fts_query(raw_q: str) -> str:
    # Gene - Dec 26, 2026: Preserve quoted "exact phrases" alongside prefix tokens for cleaner technical search
    cleaned = raw_q.strip()
    if not cleaned:
        return ""
    parts: list[str] = []
    consumed = cleaned
    for phrase_m in re.finditer(r'"([^"]+)"', cleaned):
        phrase_tokens = re.findall(r"[a-zA-Z0-9]+", phrase_m.group(1))
        if phrase_tokens:
            parts.append('"' + " ".join(phrase_tokens[:8]) + '"')
    consumed = re.sub(r'"[^"]+"', " ", consumed)
    tokens = re.findall(r"[a-zA-Z0-9]+", consumed)
    for t in tokens[: max(0, 8 - len(parts))]:
        parts.append(f'"{t}"*')
    return " AND ".join(parts)


# Gene - Dec, 25, 2026: fuzzy single-word and typo fallback when FTS5 strict/OR queries return zero rows
def _fuzzy_fallback_rows(
    conn,
    q_tokens: list[str],
    target_audiences: list[str],
    extra_sql: str,
    extra_params: list[Any],
) -> list[dict[str, Any]]:
    if not q_tokens:
        return []
    aud_placeholders = ",".join("?" for _ in target_audiences)
    candidates = conn.execute(
        f"""
        SELECT a.id, a.slug, a.title, a.summary, a.audience, a.doc_type, a.source_year,
               a.updated_at, a.view_count, a.toc_json, a.tags_json,
               c.name AS category_name, c.slug AS category_slug
        FROM articles a
        LEFT JOIN categories c ON c.id = a.category_id
        WHERE a.status = 'published'
          AND a.audience IN ({aud_placeholders})
          {extra_sql}
        ORDER BY a.updated_at DESC
        LIMIT 500
        """,
        (*target_audiences, *extra_params),
    ).fetchall()
    if not candidates:
        return []

    cand_ids = [int(r["id"]) for r in candidates]
    ph = ",".join("?" for _ in cand_ids)
    sk_map: dict[int, list[str]] = {}
    for sr in conn.execute(
        f"SELECT article_id, screen_key FROM article_screen_keys WHERE article_id IN ({ph})",
        cand_ids,
    ).fetchall():
        sk_map.setdefault(int(sr["article_id"]), []).append(sr["screen_key"])

    scored: list[tuple[float, dict[str, Any]]] = []
    for r in candidates:
        try:
            tags = json.loads(r["tags_json"] or "[]")
        except json.JSONDecodeError:
            tags = []
        hay_words = re.findall(
            r"[a-z0-9]+",
            f"{r['title']} {r['summary']} {' '.join(str(t) for t in tags)} {' '.join(sk_map.get(int(r['id']), []))}".lower(),
        )
        if not hay_words:
            continue
        best_sum = 0.0
        matched_tokens = 0
        for tok in q_tokens[:6]:
            best_tok = 0.0
            for hw in hay_words:
                if tok in hw:
                    best_tok = max(best_tok, 0.95)
                    break
                if len(tok) >= 3 and abs(len(tok) - len(hw)) <= 3:
                    ratio = SequenceMatcher(None, tok, hw).ratio()
                    if ratio > best_tok:
                        best_tok = ratio
            if best_tok >= 0.72:
                matched_tokens += 1
                best_sum += best_tok
        if matched_tokens > 0:
            row_dict = dict(r)
            row_dict["body_snippet"] = r["summary"] or ""
            row_dict["rank_score"] = -best_sum
            scored.append((best_sum, row_dict))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["updated_at"] or ""), reverse=False)
    return [pair[1] for pair in scored]


# @router.get("")
# def search_articles(
#     request: Request,
#     q: str = Query(default="", max_length=200),
#     category: str | None = None,
#     doc_type: str | None = None,
#     audience: str | None = None,
#     year: int | None = None,
#     limit: int = Query(default=25, ge=1, le=100),
#     user=Depends(get_current_user_optional),
#     conn=Depends(get_db),
# ):
# Gene - Dec, 25, 2026: add page, sort, true total, full facets (including years), and single-word fuzzy fallback
@router.get("")
def search_articles(
    request: Request,
    q: str = Query(default="", max_length=200),
    category: str | None = None,
    doc_type: str | None = None,
    audience: str | None = None,
    year: int | None = None,
    sort: str = Query(default="relevance"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    # Gene - Dec 26, 2026: Allow live CommandPalette autocomplete calls to pass log=false so partial keystrokes do not pollute search_logs
    log: bool = Query(default=True),
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    started = time.perf_counter()
    promote_due_scheduled_articles(conn)
    allowed = allowed_audiences_for_user(user)
    if audience and audience not in allowed:
        return {
            "items": [],
            "total": 0,
            "page": page,
            "limit": limit,
            "facets": {"categories": {}, "doc_types": {}, "audiences": {}, "years": {}},
            "fuzzy_fallback": False,
            "took_ms": 0.0,
        }

    target_audiences = [audience] if audience else allowed
    aud_placeholders = ",".join("?" for _ in target_audiences)

    fts_expr = _build_fts_query(q)
    if not fts_expr:
        return {
            "items": [],
            "total": 0,
            "page": page,
            "limit": limit,
            "facets": {"categories": {}, "doc_types": {}, "audiences": {}, "years": {}},
            "fuzzy_fallback": False,
            "took_ms": 0.0,
        }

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
    order_map = {
        "updated": "a.updated_at DESC, rank_score ASC",
        "popular": "a.view_count DESC, rank_score ASC",
        "title": "LOWER(a.title) ASC, rank_score ASC",
    }
    order_sql = order_map.get(sort, "rank_score ASC, a.updated_at DESC")
    candidate_cap = 500

    # Gene - Dec 26, 2026: Compute cross-facet counts from base audience+keyword rows so selecting a facet chip does not hide sibling choices
    base_rows = conn.execute(
        f"""
        SELECT a.id, a.slug, a.title, a.summary, a.audience, a.doc_type, a.source_year,
               a.updated_at, a.view_count, a.toc_json, a.tags_json,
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
        ORDER BY {order_sql}
        LIMIT ?
        """,
        (fts_expr, *target_audiences, candidate_cap),
    ).fetchall()

    q_tokens = [t.lower() for t in re.findall(r"[a-zA-Z0-9]+", q)]
    fuzzy_fallback = False

    # Fallback OR-search if strict AND yields zero matches (handles multi-word typos/synonyms)
    if not base_rows and len(q_tokens) > 1:
        or_expr = " OR ".join(f'"{t}"*' for t in q_tokens[:8])
        base_rows = conn.execute(
            f"""
            SELECT a.id, a.slug, a.title, a.summary, a.audience, a.doc_type, a.source_year,
                   a.updated_at, a.view_count, a.toc_json, a.tags_json,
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
            ORDER BY {order_sql}
            LIMIT ?
            """,
            (or_expr, *target_audiences, candidate_cap),
        ).fetchall()

    # Single-word or zero-hit fuzzy similarity fallback
    if not base_rows and q_tokens:
        fuzzy_rows = _fuzzy_fallback_rows(conn, q_tokens, target_audiences, "", [])
        if fuzzy_rows:
            fuzzy_fallback = True
            if sort == "updated":
                fuzzy_rows.sort(key=lambda r: r.get("updated_at") or "", reverse=True)
            elif sort == "popular":
                fuzzy_rows.sort(key=lambda r: int(r.get("view_count") or 0), reverse=True)
            elif sort == "title":
                fuzzy_rows.sort(key=lambda r: (r.get("title") or "").lower())
            base_rows = fuzzy_rows

    def _matches(r: Any, *, ignore: str = "") -> bool:
        if ignore != "category" and category and (r["category_slug"] or "") != category:
            return False
        if ignore != "doc_type" and doc_type and r["doc_type"] != doc_type:
            return False
        if ignore != "year" and year and r["source_year"] != year:
            return False
        return True

    facet_categories: dict[str, int] = {}
    facet_doc_types: dict[str, int] = {}
    facet_audiences: dict[str, int] = {}
    facet_years: dict[str, int] = {}
    rows: list[Any] = []

    for r in base_rows:
        cat_slug = r["category_slug"] or "general"
        if _matches(r, ignore="category"):
            facet_categories[cat_slug] = facet_categories.get(cat_slug, 0) + 1
        if _matches(r, ignore="doc_type"):
            facet_doc_types[r["doc_type"]] = facet_doc_types.get(r["doc_type"], 0) + 1
        if _matches(r, ignore="year") and r["source_year"]:
            yr_key = str(r["source_year"])
            facet_years[yr_key] = facet_years.get(yr_key, 0) + 1
        if _matches(r):
            rows.append(r)
            facet_audiences[r["audience"]] = facet_audiences.get(r["audience"], 0) + 1

    total = len(rows)
    offset = (page - 1) * limit
    paged_rows = rows[offset : offset + limit]

    items: list[dict[str, Any]] = []
    for r in paged_rows:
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
        items.append(
            {
                "id": r["id"],
                "slug": r["slug"],
                "title": r["title"],
                # Gene - Dec 26, 2026: Expose SQL-computed title_highlight for search result cards
                "title_highlight": r["title_highlight"] if "title_highlight" in r.keys() else r["title"],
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
    # Gene - Dec 26, 2026: Skip logging when log=false (live autocomplete keystrokes)
    global _search_log_writes
    if log and q.strip() and page == 1 and search_log_limiter.allow(request):
        # Gene - Dec 30, 2026: Skip search_logs write cleanly if SQLite writer is busy so searches stay responsive
        log_q = q.strip()[:200]
        log_scope = ",".join(target_audiences)
        log_ts = utc_now_iso()

        def _log_search(c):
            global _search_log_writes
            c.execute(
                "INSERT INTO search_logs (query, result_count, audience_scope, created_at) VALUES (?, ?, ?, ?)",
                (log_q, total, log_scope, log_ts),
            )
            _search_log_writes += 1
            if _search_log_writes % 200 == 0:
                cutoff = (datetime.now(timezone.utc) - timedelta(days=180)).strftime("%Y-%m-%dT%H:%M:%SZ")
                c.execute("DELETE FROM search_logs WHERE created_at < ?", (cutoff,))

        try_best_effort_write(conn, _log_search)

    took_ms = round((time.perf_counter() - started) * 1000, 2)
    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "facets": {
            "categories": facet_categories,
            "doc_types": facet_doc_types,
            "audiences": facet_audiences,
            "years": facet_years,
        },
        "fuzzy_fallback": fuzzy_fallback,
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
    promote_due_scheduled_articles(conn)
    allowed = allowed_audiences_for_user(user)
    placeholders = ",".join("?" for _ in allowed)

    # Gene - Dec 26, 2026: Fast lightweight fingerprint check to return 304 Not Modified before scanning all rows
    fp_art = conn.execute(
        f"""
        SELECT COUNT(*) AS cnt, COALESCE(MAX(updated_at), '') AS max_upd,
               COALESCE(SUM(COALESCE(edit_version, 1)), 0) AS sum_ver
        FROM articles
        WHERE status = 'published' AND audience IN ({placeholders})
        """,
        (*allowed,),
    ).fetchone()
    fp_cat = conn.execute("SELECT COUNT(*) AS cnt, COALESCE(MAX(id), 0) AS max_id FROM categories").fetchone()
    fp_sk = conn.execute("SELECT COUNT(*) AS cnt, COALESCE(MAX(id), 0) AS max_id FROM article_screen_keys").fetchone()
    etag = build_weak_etag(
        "search-index-v2",
        sorted(allowed),
        fp_art["cnt"],
        fp_art["max_upd"],
        fp_art["sum_ver"],
        fp_cat["cnt"],
        fp_cat["max_id"],
        fp_sk["cnt"],
        fp_sk["max_id"],
    )
    not_modified = check_not_modified(request, response, etag)
    if not_modified is not None:
        return not_modified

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

    sk_rows = conn.execute(
        f"""
        SELECT sk.article_id, sk.screen_key
        FROM article_screen_keys sk
        JOIN articles a ON a.id = sk.article_id
        WHERE a.status = 'published' AND a.audience IN ({placeholders})
        """,
        (*allowed,),
    ).fetchall()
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

    return {"items": docs}
