# Gene - Dec 12, 2026: Context-sensitive MyFlo / Chips integration lookup endpoint
import re
from fastapi import APIRouter, Depends, HTTPException, Query
from ..auth import allowed_audiences_for_user, get_current_user_optional, has_menu, require_staff
# Gene - Dec 26, 2026: Promote due scheduled guides before resolving Chips screen context
# Gene - Dec 30, 2026: Use best-effort write helper so view_count updates never stall /api/v1/context during scans
from ..database import get_db, promote_due_scheduled_articles, try_best_effort_write
from .articles import serialize_article

router = APIRouter(prefix="/api/v1/context", tags=["context"])


@router.get("")
def lookup_screen_context(
    screen: str = Query(default="", max_length=120),
    legacyDocId: str = Query(default="", max_length=64),
    q: str = Query(default="", max_length=150),
    track_view: bool = Query(default=True),
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    """
    Resolve a MyFlo screen key (PageID / PRGNAME) or legacy Chips Doc ID into the primary
    help article and related guides, strictly respecting caller audience permissions.
    """
    promote_due_scheduled_articles(conn)
    allowed = allowed_audiences_for_user(user)
    placeholders = ",".join("?" for _ in allowed)

    rows = []
    if screen.strip():
        sk_upper = screen.strip().upper()
        rows = conn.execute(
            f"""
            SELECT a.*, c.name AS category_name, c.slug AS category_slug, sk.is_primary
            FROM article_screen_keys sk
            JOIN articles a ON a.id = sk.article_id
            LEFT JOIN categories c ON c.id = a.category_id
            WHERE UPPER(sk.screen_key) = ?
              AND a.status = 'published'
              AND a.audience IN ({placeholders})
            ORDER BY sk.is_primary DESC, a.updated_at DESC
            """,
            (sk_upper, *allowed),
        ).fetchall()

    if not rows and legacyDocId.strip():
        rows = conn.execute(
            f"""
            SELECT a.*, c.name AS category_name, c.slug AS category_slug, sk.is_primary
            FROM article_screen_keys sk
            JOIN articles a ON a.id = sk.article_id
            LEFT JOIN categories c ON c.id = a.category_id
            WHERE sk.legacy_doc_id = ?
              AND a.status = 'published'
              AND a.audience IN ({placeholders})
            ORDER BY sk.is_primary DESC, a.updated_at DESC
            """,
            (legacyDocId.strip(), *allowed),
        ).fetchall()

    # Optional keyword fallback if no explicit screen mapping matches yet
    if not rows and (q.strip() or screen.strip()):
        probe = q.strip() or screen.strip()
        # Gene - Dec 15, 2026: Sanitize FTS5 query tokens so quotes/punctuation cannot trigger syntax 500 errors
        tokens = re.findall(r"[a-zA-Z0-9]+", probe)
        if tokens:
            fts_expr = " AND ".join(f'"{t}"*' for t in tokens[:8])
            rows = conn.execute(
                f"""
                SELECT a.*, c.name AS category_name, c.slug AS category_slug, 0 AS is_primary
                FROM articles_fts f
                JOIN articles a ON a.id = CAST(f.article_id AS INTEGER)
                LEFT JOIN categories c ON c.id = a.category_id
                WHERE articles_fts MATCH ?
                  AND a.status = 'published'
                  AND a.audience IN ({placeholders})
                ORDER BY bm25(articles_fts, 0.0, 10.0, 5.0, 4.0, 6.0, 6.0, 1.0)
                LIMIT 5
                """,
                (fts_expr, *allowed),
            ).fetchall()
            # Gene - Dec 26, 2026: Fall back to OR matching for multi-token screen keys (e.g. PRG_JOB_SCHEDULER)
            if not rows and len(tokens) > 1:
                or_expr = " OR ".join(f'"{t}"*' for t in tokens[:8])
                rows = conn.execute(
                    f"""
                    SELECT a.*, c.name AS category_name, c.slug AS category_slug, 0 AS is_primary
                    FROM articles_fts f
                    JOIN articles a ON a.id = CAST(f.article_id AS INTEGER)
                    LEFT JOIN categories c ON c.id = a.category_id
                    WHERE articles_fts MATCH ?
                      AND a.status = 'published'
                      AND a.audience IN ({placeholders})
                    ORDER BY bm25(articles_fts, 0.0, 10.0, 5.0, 4.0, 6.0, 6.0, 1.0)
                    LIMIT 5
                    """,
                    (or_expr, *allowed),
                ).fetchall()

    # Gene - Dec 26, 2026: Count Chips contextual help opens in article view_count analytics
    # Gene - Dec 30, 2026: Skip view_count increment cleanly if SQLite writer is busy so contextual help never times out
    if rows and track_view:
        primary_id = rows[0]["id"]
        try_best_effort_write(
            conn,
            lambda c: c.execute("UPDATE articles SET view_count = view_count + 1 WHERE id = ?", (primary_id,)),
        )
    primary = serialize_article(conn, rows[0], user, include_content=True) if rows else None
    related = [serialize_article(conn, r, user, include_content=False) for r in rows[1:6]]

    return {
        "screen": screen.strip(),
        "legacyDocId": legacyDocId.strip(),
        "primaryArticle": primary,
        "relatedArticles": related,
    }


# Gene - Dec 30, 2026: Resolve engineering cross-links (uniPaaS programs, SQL tables, API endpoints) for screen keys on ArticleView
@router.get("/engineering")
def lookup_screen_engineering_context(
    screens: str = Query(default="", max_length=400),
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    """Return matching Database Map programs/tables and API Reference endpoints for one or more screen keys."""
    can_schema = has_menu(user, "schema_map")
    can_apis = has_menu(user, "api_catalog")
    if not (can_schema or can_apis):
        raise HTTPException(status_code=403, detail="Missing engineering menu access")

    raw_keys = [s.strip() for s in screens.split(",") if s.strip()]
    screen_keys = list(dict.fromkeys(raw_keys))[:10]
    if not screen_keys:
        return {"screen_keys": [], "programs": [], "tables": [], "endpoints": []}

    upper_keys = [s.upper() for s in screen_keys]
    lower_keys = [s.lower() for s in screen_keys]
    programs: list[dict] = []
    tables: list[dict] = []
    matched_pids: list[int] = []

    if can_schema:
        scan_row = conn.execute("SELECT id FROM schema_scans ORDER BY id DESC LIMIT 1").fetchone()
        if scan_row:
            scan_id = int(scan_row["id"])
            ph = ",".join("?" for _ in upper_keys)
            p_rows = conn.execute(
                f"""
                SELECT program_id, name, public_name, folder_name, filename,
                       table_count, sql_task_count
                FROM schema_programs
                WHERE scan_id = ?
                  AND (UPPER(public_name) IN ({ph}) OR UPPER(name) IN ({ph}))
                ORDER BY table_count DESC, program_id ASC
                LIMIT 12
                """,
                (scan_id, *upper_keys, *upper_keys),
            ).fetchall()
            if not p_rows:
                like_clauses = " OR ".join("(UPPER(public_name) LIKE ? OR UPPER(name) LIKE ?)" for _ in upper_keys[:4])
                like_params: list[str | int] = [scan_id]
                for uk in upper_keys[:4]:
                    like_params.extend([f"%{uk}%", f"%{uk}%"])
                p_rows = conn.execute(
                    f"""
                    SELECT program_id, name, public_name, folder_name, filename,
                           table_count, sql_task_count
                    FROM schema_programs
                    WHERE scan_id = ? AND ({like_clauses})
                    ORDER BY table_count DESC, program_id ASC
                    LIMIT 8
                    """,
                    like_params,
                ).fetchall()

            for pr in p_rows:
                pid = int(pr["program_id"])
                matched_pids.append(pid)
                programs.append(
                    {
                        "program_id": pid,
                        "name": pr["name"],
                        "public_name": pr["public_name"],
                        "folder_name": pr["folder_name"],
                        "filename": pr["filename"],
                        "table_count": int(pr["table_count"] or 0),
                        "sql_task_count": int(pr["sql_task_count"] or 0),
                    }
                )

            if matched_pids:
                pph = ",".join("?" for _ in matched_pids)
                t_rows = conn.execute(
                    f"""
                    SELECT t.id, t.name, t.physical_name,
                           MAX(CASE WHEN u.access_mode = 'W' THEN 1 ELSE 0 END) AS has_write,
                           COUNT(DISTINCT u.program_id) AS prog_hits
                    FROM schema_table_usages u
                    JOIN schema_tables t ON t.id = u.table_id
                    WHERE u.scan_id = ? AND u.program_id IN ({pph})
                    GROUP BY t.id
                    ORDER BY has_write DESC, prog_hits DESC, t.name ASC
                    LIMIT 12
                    """,
                    (scan_id, *matched_pids),
                ).fetchall()
                tables = [
                    {
                        "id": int(tr["id"]),
                        "name": tr["name"],
                        "physical_name": tr["physical_name"],
                        "has_write": bool(tr["has_write"]),
                    }
                    for tr in t_rows
                ]

    endpoints: list[dict] = []
    if can_apis:
        ep_rows = conn.execute(
            """
            SELECT id, http_method, route, title, api_group, controller_name, usages_json, tags_json
            FROM api_catalog_endpoints
            ORDER BY route ASC
            """
        ).fetchall()
        pid_set = set(matched_pids)
        for er in ep_rows:
            raw_usages = str(er["usages_json"] or "")
            hay = f"{er['route']} {er['title']} {er['controller_name']} {er['tags_json']} {raw_usages}".lower()
            hit = any(lk in hay for lk in lower_keys)
            if not hit and pid_set and '"program_id":' in raw_usages:
                for pid in pid_set:
                    if f'"program_id": {pid}' in raw_usages or f'"program_id":{pid}' in raw_usages:
                        hit = True
                        break
            if hit:
                endpoints.append(
                    {
                        "id": int(er["id"]),
                        "http_method": er["http_method"],
                        "route": er["route"],
                        "title": er["title"],
                        "api_group": er["api_group"],
                    }
                )
                if len(endpoints) >= 10:
                    break

    return {
        "screen_keys": screen_keys,
        "programs": programs,
        "tables": tables,
        "endpoints": endpoints,
    }
