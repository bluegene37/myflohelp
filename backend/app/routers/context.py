# Gene - Dec 12, 2026: Context-sensitive MyFlo / Chips integration lookup endpoint
import re
from fastapi import APIRouter, Depends, Query
from ..auth import allowed_audiences_for_user, get_current_user_optional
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
