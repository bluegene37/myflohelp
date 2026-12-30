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
from ..auth import allowed_audiences_for_user, get_current_user_optional, has_menu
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


# Gene - Dec 30, 2026: Federated multi-entity search across Help Docs, API Reference, Database Map, Programs, and Dev Playbook
@router.get("/federated")
def federated_search(
    q: str = Query(default="", max_length=200),
    scope: str = Query(default="all", pattern="^(all|articles|apis|tables|programs|playbook)$"),
    audience: str | None = None,
    limit_per_group: int = Query(default=6, ge=1, le=20),
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    """Search across Help Guides and permission-gated Studio engineering modules in a single round-trip."""
    started = time.perf_counter()
    promote_due_scheduled_articles(conn)
    allowed = allowed_audiences_for_user(user)
    can_apis = bool(user and has_menu(user, "api_catalog"))
    can_schema = bool(user and has_menu(user, "schema_map"))
    can_playbook = bool(user and has_menu(user, "dev_playbook"))

    available_scopes = ["articles"]
    if can_apis:
        available_scopes.append("apis")
    if can_schema:
        available_scopes.extend(["tables", "programs"])
    if can_playbook:
        available_scopes.append("playbook")

    term = q.strip()
    if not term:
        return {
            "items": [],
            "groups": {},
            "counts": {k: 0 for k in available_scopes},
            "available_scopes": available_scopes,
            "took_ms": 0.0,
        }

    fts_expr = _build_fts_query(term)
    q_tokens = [t.lower() for t in re.findall(r"[a-zA-Z0-9_]+", term)]
    or_expr = " OR ".join(f'"{t}"*' for t in q_tokens[:8]) if len(q_tokens) > 1 else ""
    groups: dict[str, list[dict[str, Any]]] = {}
    counts: dict[str, int] = {k: 0 for k in available_scopes}

    # Gene - Dec 30, 2026: 1. Help Center Articles
    if scope in ("all", "articles"):
        target_audiences = [audience] if (audience and audience in allowed) else (
            [] if (audience and audience not in allowed) else allowed
        )
        art_items: list[dict[str, Any]] = []
        if target_audiences and fts_expr:
            aud_ph = ",".join("?" for _ in target_audiences)
            art_rows = conn.execute(
                f"""
                SELECT a.id, a.slug, a.title, a.summary, a.audience, a.doc_type,
                       a.toc_json, COALESCE(c.name, 'General') AS category_name,
                       snippet(articles_fts, 6, '<mark>', '</mark>', ' ... ', 24) AS body_snippet,
                       snippet(articles_fts, 1, '<mark>', '</mark>', '', 14) AS title_highlight,
                       bm25(articles_fts, 0.0, 10.0, 5.0, 4.0, 6.0, 6.0, 1.0) AS rank_score
                FROM articles_fts
                JOIN articles a ON a.id = CAST(articles_fts.article_id AS INTEGER)
                LEFT JOIN categories c ON c.id = a.category_id
                WHERE articles_fts MATCH ?
                  AND a.status = 'published'
                  AND a.audience IN ({aud_ph})
                ORDER BY rank_score ASC, a.updated_at DESC
                LIMIT ?
                """,
                (fts_expr, *target_audiences, limit_per_group),
            ).fetchall()
            if not art_rows and or_expr:
                art_rows = conn.execute(
                    f"""
                    SELECT a.id, a.slug, a.title, a.summary, a.audience, a.doc_type,
                           a.toc_json, COALESCE(c.name, 'General') AS category_name,
                           snippet(articles_fts, 6, '<mark>', '</mark>', ' ... ', 24) AS body_snippet,
                           snippet(articles_fts, 1, '<mark>', '</mark>', '', 14) AS title_highlight,
                           bm25(articles_fts, 0.0, 10.0, 5.0, 4.0, 6.0, 6.0, 1.0) AS rank_score
                    FROM articles_fts
                    JOIN articles a ON a.id = CAST(articles_fts.article_id AS INTEGER)
                    LEFT JOIN categories c ON c.id = a.category_id
                    WHERE articles_fts MATCH ?
                      AND a.status = 'published'
                      AND a.audience IN ({aud_ph})
                    ORDER BY rank_score ASC, a.updated_at DESC
                    LIMIT ?
                    """,
                    (or_expr, *target_audiences, limit_per_group),
                ).fetchall()
            if not art_rows and q_tokens:
                art_rows = _fuzzy_fallback_rows(conn, q_tokens, target_audiences, "", [])[:limit_per_group]

            for r in art_rows:
                r_keys = r.keys() if hasattr(r, "keys") else r
                try:
                    toc = json.loads((r["toc_json"] if "toc_json" in r_keys else "[]") or "[]")
                except json.JSONDecodeError:
                    toc = []
                matched_section = None
                for h in toc:
                    htext = (h.get("text") or "").lower()
                    if any(tok in htext for tok in q_tokens):
                        matched_section = {"id": h.get("id"), "text": h.get("text")}
                        break
                sec_hash = f"#{matched_section['id']}" if matched_section and matched_section.get("id") else ""
                art_items.append(
                    {
                        "kind": "article",
                        "key": f"article:{r['slug']}",
                        "id": int(r["id"]),
                        "slug": r["slug"],
                        "title": r["title"],
                        "title_highlight": r["title_highlight"] if "title_highlight" in r_keys else r["title"],
                        "snippet": (r["body_snippet"] if "body_snippet" in r_keys else "") or r["summary"] or "",
                        "summary": r["summary"] or "",
                        "badge": "GUIDE",
                        "category_name": r["category_name"] or "General",
                        "audience": r["audience"],
                        "matched_section": matched_section,
                        "route": f"/docs/{r['slug']}{sec_hash}",
                    }
                )
        groups["articles"] = art_items
        counts["articles"] = len(art_items)

    # Gene - Dec 30, 2026: 2. API Reference Endpoints
    if can_apis and scope in ("all", "apis"):
        api_items: list[dict[str, Any]] = []
        api_rows: list[Any] = []
        if q_tokens:
            api_fts_expr = " AND ".join(f'"{t}"*' for t in q_tokens[:8])
            try:
                api_rows = conn.execute(
                    """
                    SELECT e.id, e.slug, e.http_method, e.route, e.title, e.category,
                           e.api_group, e.controller_name, e.summary, e.is_deprecated,
                           bm25(api_catalog_fts, 0.0, 6.0, 2.0, 10.0, 3.0, 3.0, 5.0, 5.0, 2.0, 6.0, 6.0, 4.0, 7.0) AS score
                    FROM api_catalog_fts
                    JOIN api_catalog_endpoints e ON e.id = CAST(api_catalog_fts.endpoint_id AS INTEGER)
                    WHERE api_catalog_fts MATCH ?
                    ORDER BY score ASC
                    LIMIT ?
                    """,
                    (api_fts_expr, limit_per_group),
                ).fetchall()
            except Exception:
                api_rows = []
        if not api_rows:
            like = f"%{term.lower()}%"
            api_rows = conn.execute(
                """
                SELECT id, slug, http_method, route, title, category, api_group,
                       controller_name, summary, is_deprecated
                FROM api_catalog_endpoints
                WHERE LOWER(route) LIKE ? OR LOWER(title) LIKE ? OR LOWER(controller_name) LIKE ?
                ORDER BY route ASC
                LIMIT ?
                """,
                (like, like, like, limit_per_group),
            ).fetchall()
        for r in api_rows:
            method = str(r["http_method"] or "GET").upper()
            ctrl = f" · {r['controller_name']}" if r["controller_name"] else ""
            api_items.append(
                {
                    "kind": "api",
                    "key": f"api:{r['id']}",
                    "id": int(r["id"]),
                    "title": f"{method} {r['route']}",
                    "title_highlight": "",
                    "snippet": f"{r['title']}{ctrl}" + (f" — {r['summary']}" if r["summary"] else ""),
                    "summary": r["summary"] or r["title"],
                    "badge": method,
                    "category_name": f"API · {str(r['api_group'] or 'v2').upper()}",
                    "audience": "developer",
                    "is_deprecated": bool(r["is_deprecated"]),
                    "route": f"/studio/api-catalog?endpoint={r['id']}",
                }
            )
        groups["apis"] = api_items
        counts["apis"] = len(api_items)

    # Gene - Dec 30, 2026: 3 & 4. Database Map Tables/Columns and uniPaaS Programs
    if can_schema and scope in ("all", "tables", "programs"):
        scan_row = conn.execute("SELECT id FROM schema_scans ORDER BY id DESC LIMIT 1").fetchone()
        if scan_row:
            scan_id = int(scan_row["id"])
            like = f"%{term}%"
            exact_low = term.lower()

            if scope in ("all", "tables"):
                tbl_items: list[dict[str, Any]] = []
                t_rows = conn.execute(
                    """
                    SELECT id, name, physical_name, data_source, column_count,
                           outgoing_link_count, incoming_link_count, program_usage_count, sql_row_count
                    FROM schema_tables
                    WHERE scan_id = ? AND (name LIKE ? OR physical_name LIKE ? OR comment LIKE ?)
                    ORDER BY CASE WHEN LOWER(name) = ? OR LOWER(physical_name) = ? THEN 0 ELSE 1 END,
                             program_usage_count DESC, name ASC
                    LIMIT ?
                    """,
                    (scan_id, like, like, like, exact_low, exact_low, limit_per_group),
                ).fetchall()
                for tr in t_rows:
                    phys = (
                        f" ({tr['physical_name']})"
                        if tr["physical_name"] and tr["physical_name"].lower() != tr["name"].lower()
                        else ""
                    )
                    rows_note = (
                        f" · ~{int(tr['sql_row_count']):,} rows"
                        if tr["sql_row_count"] is not None
                        else ""
                    )
                    tbl_items.append(
                        {
                            "kind": "table",
                            "key": f"table:{tr['id']}",
                            "id": int(tr["id"]),
                            "title": f"{tr['name']}{phys}",
                            "title_highlight": "",
                            "snippet": (
                                f"{tr['column_count']} cols · "
                                f"{int(tr['outgoing_link_count'] or 0) + int(tr['incoming_link_count'] or 0)} links · "
                                f"{tr['program_usage_count']} programs{rows_note}"
                            ),
                            "summary": "",
                            "badge": "TABLE",
                            "category_name": f"DB · {tr['data_source'] or 'Schema'}",
                            "audience": "developer",
                            "route": f"/studio/schema-map?tab=tables&table={tr['id']}",
                        }
                    )

                remaining_slots = max(0, limit_per_group - len(tbl_items))
                if remaining_slots > 0 and len(term) >= 2:
                    c_rows = conn.execute(
                        """
                        SELECT c.id AS col_id, c.table_id, c.name AS col_name, c.data_type,
                               c.sql_data_type, c.program_usage_count, t.name AS table_name
                        FROM schema_columns c
                        JOIN schema_tables t ON t.id = c.table_id
                        WHERE c.scan_id = ? AND (c.name LIKE ? OR c.db_column_name LIKE ?)
                        ORDER BY CASE WHEN LOWER(c.name) = ? THEN 0 ELSE 1 END,
                                 c.program_usage_count DESC, t.name ASC
                        LIMIT ?
                        """,
                        (scan_id, like, like, exact_low, remaining_slots),
                    ).fetchall()
                    for cr in c_rows:
                        dtype = cr["sql_data_type"] or cr["data_type"] or "col"
                        tbl_items.append(
                            {
                                "kind": "column",
                                "key": f"column:{cr['table_id']}:{cr['col_id']}",
                                "id": int(cr["col_id"]),
                                "title": f"{cr['table_name']}.{cr['col_name']}",
                                "title_highlight": "",
                                "snippet": f"Column ({dtype}) · used in {cr['program_usage_count']} programs",
                                "summary": "",
                                "badge": "COLUMN",
                                "category_name": "Database Map",
                                "audience": "developer",
                                "route": f"/studio/schema-map?tab=tables&table={cr['table_id']}&col={cr['col_id']}",
                            }
                        )
                groups["tables"] = tbl_items
                counts["tables"] = len(tbl_items)

            if scope in ("all", "programs"):
                prog_items: list[dict[str, Any]] = []
                id_probe = term[1:].strip() if term.startswith("#") else term
                p_rows = conn.execute(
                    """
                    SELECT program_id, name, public_name, folder_name, filename,
                           table_count, sql_task_count, incoming_call_count, outgoing_call_count
                    FROM schema_programs
                    WHERE scan_id = ?
                      AND (
                          CAST(program_id AS TEXT) = ?
                          OR name LIKE ?
                          OR public_name LIKE ?
                          OR filename LIKE ?
                      )
                    ORDER BY CASE
                        WHEN CAST(program_id AS TEXT) = ? THEN 0
                        WHEN LOWER(public_name) = ? OR LOWER(name) = ? THEN 1
                        ELSE 2
                    END, table_count DESC, program_id ASC
                    LIMIT ?
                    """,
                    (
                        scan_id,
                        id_probe,
                        like,
                        like,
                        like,
                        id_probe,
                        exact_low,
                        exact_low,
                        limit_per_group,
                    ),
                ).fetchall()
                for pr in p_rows:
                    pub = f" · Public: {pr['public_name']}" if pr["public_name"] else ""
                    fld = f" · {pr['folder_name']}" if pr["folder_name"] else ""
                    prog_items.append(
                        {
                            "kind": "program",
                            "key": f"program:{pr['program_id']}",
                            "id": int(pr["program_id"]),
                            "title": f"#{pr['program_id']} {pr['name']}",
                            "title_highlight": "",
                            "snippet": (
                                f"{pr['filename']}{pub}{fld} · "
                                f"{pr['table_count']} tables · {pr['sql_task_count']} SQL tasks"
                            ),
                            "summary": "",
                            "badge": "PROGRAM",
                            "category_name": "uniPaaS",
                            "audience": "developer",
                            "route": f"/studio/schema-map?tab=programs&prog={pr['program_id']}",
                        }
                    )
                groups["programs"] = prog_items
                counts["programs"] = len(prog_items)

    # Gene - Dec 30, 2026: 5. Dev Playbook
    if can_playbook and scope in ("all", "playbook"):
        pb_items: list[dict[str, Any]] = []
        pb_rows: list[Any] = []
        if fts_expr:
            try:
                pb_rows = conn.execute(
                    """
                    SELECT p.id, p.slug, p.title, p.section, p.subcategory, p.summary,
                           bm25(dev_playbook_fts, 0.0, 8.0, 3.0, 5.0, 2.0, 3.0, 4.0, 2.0) AS score
                    FROM dev_playbook_fts
                    JOIN dev_playbook_items p ON p.id = CAST(dev_playbook_fts.item_id AS INTEGER)
                    WHERE dev_playbook_fts MATCH ?
                    ORDER BY score ASC
                    LIMIT ?
                    """,
                    (fts_expr, limit_per_group),
                ).fetchall()
            except Exception:
                pb_rows = []
        if not pb_rows:
            like = f"%{term.lower()}%"
            pb_rows = conn.execute(
                """
                SELECT id, slug, title, section, subcategory, summary
                FROM dev_playbook_items
                WHERE LOWER(title) LIKE ? OR LOWER(summary) LIKE ? OR LOWER(code_snippet) LIKE ?
                ORDER BY is_pinned DESC, sort_order ASC
                LIMIT ?
                """,
                (like, like, like, limit_per_group),
            ).fetchall()
        for pr in pb_rows:
            sec_label = str(pr["section"] or "playbook").capitalize()
            if pr["subcategory"]:
                sec_label = f"{sec_label} · {pr['subcategory']}"
            pb_items.append(
                {
                    "kind": "playbook",
                    "key": f"playbook:{pr['id']}",
                    "id": int(pr["id"]),
                    "title": pr["title"],
                    "title_highlight": "",
                    "snippet": pr["summary"] or sec_label,
                    "summary": pr["summary"] or "",
                    "badge": "PLAYBOOK",
                    "category_name": sec_label,
                    "audience": "developer",
                    "route": f"/studio/dev-playbook?q={pr['title']}",
                }
            )
        groups["playbook"] = pb_items
        counts["playbook"] = len(pb_items)

    flat_items: list[dict[str, Any]] = []
    for key in ("articles", "apis", "tables", "programs", "playbook"):
        if key in groups:
            flat_items.extend(groups[key])

    took_ms = round((time.perf_counter() - started) * 1000, 2)
    return {
        "items": flat_items,
        "groups": groups,
        "counts": counts,
        "available_scopes": available_scopes,
        "took_ms": took_ms,
    }
