# Gene - Dec 12, 2026: Historical archive metadata extraction, duplicate clustering, and classification
import os
import re
import sqlite3
from typing import Any

# Gene - Dec 26, 2026: Match archive years through 2039 instead of stopping at 2029
YEAR_RE = re.compile(r"\b(20[1-3][0-9])\b")
VERSION_NOISE_RE = re.compile(
    r"(?:^|[_\-\s])(v\d+(?:\.\d+)?|rev\d+|orig|original|copy|draft|old|new|final|updated|sent)(?=$|[_\-\s])",
    re.IGNORECASE,
)
STOP_WORDS = {
    "the", "a", "an", "and", "or", "for", "to", "of", "in", "on", "with", "myflo",
    "user", "guide", "manual", "docs", "doc", "document", "help", "how",
}


def extract_source_year(relative_path: str, fallback_year: int | None = None) -> int | None:
    """Extract 4-digit archive year from folder/filename path."""
    m = YEAR_RE.search(relative_path.replace("\\", "/"))
    if m:
        return int(m.group(1))
    return fallback_year


def is_sent_copy(relative_path: str) -> bool:
    """Detect whether file originated from a legacy Sent subfolder."""
    norm = relative_path.replace("\\", "/").lower()
    return "/sent/" in norm or norm.startswith("sent/")


def normalize_cluster_key(filename_or_title: str) -> str:
    """
    Strip extensions, dates, and V1/V2/Orig/Copy markers so variant files group
    together into the same duplicate cluster.
    """
    stem = os.path.splitext(os.path.basename(filename_or_title))[0].lower()
    stem = YEAR_RE.sub(" ", stem)
    # Apply twice to strip consecutive suffixes like _GuideV1_Orig
    for _ in range(3):
        stem = VERSION_NOISE_RE.sub(" ", stem)
    stem = re.sub(r"v\d+$", "", stem)
    tokens = re.findall(r"[a-z0-9]+", stem)
    cleaned = [t for t in tokens if t not in ("orig", "copy", "draft", "final")]
    return "-".join(cleaned) or "untitled"


def classify_document(filename: str, relative_path: str, content_md: str) -> dict[str, str]:
    """Heuristically classify suggested audience, doc_type, and category_slug."""
    text_probe = f"{filename} {relative_path} {content_md[:1200]}".lower()

    # Gene - Dec 12, 2026: Determine suggested audience
    if any(
        kw in text_probe
        for kw in (
            "developer", "dev doc", "api spec", "rest api", "sql", "static ip",
            "bootstrap", "dependency", "mgrqispi", "<!$mg_", "oauth", "flutter stripe",
        )
    ):
        audience = "developer"
        doc_type = "dev_doc"
    elif any(
        kw in text_probe
        for kw in ("wordpress", "internal", "192.168.", "ftp automation", "vm ", "betterdocs", "gemini voice command setup")
    ):
        audience = "internal"
        doc_type = "internal_sop"
    else:
        audience = "public"
        if "release" in text_probe or "what is new" in text_probe:
            doc_type = "release_note"
        elif filename.lower().startswith("how to") or "how-to" in text_probe:
            doc_type = "how_to"
        else:
            doc_type = "user_guide"

    # Gene - Dec 12, 2026: Determine suggested category slug
    if audience == "developer":
        cat_slug = "developer-api-documentation"
    elif audience == "internal":
        cat_slug = "internal-support-setup"
    elif any(k in text_probe for k in ("scheduler", "job detail", "job ", "dispatch", "date range", "date from")):
        cat_slug = "job-management-scheduler"
    elif any(k in text_probe for k in ("dashboard", "report", "kpi", "chart", "query builder")):
        cat_slug = "dashboards-reporting"
    elif any(k in text_probe for k in ("mobile", "offline", "flutter", "gps", "map image", "app")):
        cat_slug = "mobile-app-field-operations"
    elif any(k in text_probe for k in ("gmail", "email", "ftp", "google", "gemini", "calendar", "cache")):
        cat_slug = "integrations-email"
    elif any(k in text_probe for k in ("stripe", "tap to pay", "nfc", "invoice", "billing", "credit", "payment")):
        cat_slug = "billing-invoicing-payments"
    elif doc_type == "release_note":
        cat_slug = "release-notes-updates"
    else:
        cat_slug = "getting-started"

    return {
        "suggested_audience": audience,
        "suggested_doc_type": doc_type,
        "suggested_category_slug": cat_slug,
    }


def _tokenize(text: str) -> set[str]:
    tokens = set(re.findall(r"[a-z0-9]{2,}", text.lower()))
    return tokens - STOP_WORDS


def find_most_similar_article(
    conn: sqlite3.Connection,
    title: str,
    cluster_key: str,
    content_md: str,
    exclude_article_id: int | None = None,
) -> tuple[int | None, float]:
    """
    Compute fast token Jaccard similarity against existing articles (and shared cluster keys)
    to surface likely duplicates or superseded versions in the Triage Queue.
    """
    probe_tokens = _tokenize(f"{title} {content_md[:600]}")
    if not probe_tokens:
        return None, 0.0

    # Check matching cluster_key in import_items first for instant cluster match
    cluster_rows = conn.execute(
        """
        SELECT ii.article_id, a.title, a.content_md
        FROM import_items ii
        JOIN articles a ON a.id = ii.article_id
        WHERE ii.cluster_key = ? AND ii.article_id IS NOT NULL
        ORDER BY ii.id DESC LIMIT 20
        """,
        (cluster_key,),
    ).fetchall()

    best_id: int | None = None
    best_score = 0.0

    for row in cluster_rows:
        aid = row["article_id"]
        if exclude_article_id and aid == exclude_article_id:
            continue
        other_tokens = _tokenize(f"{row['title']} {(row['content_md'] or '')[:600]}")
        union = probe_tokens | other_tokens
        if not union:
            continue
        score = max(0.75, len(probe_tokens & other_tokens) / len(union))
        if score > best_score:
            best_score = score
            best_id = aid

    # Also check published/draft/triage article titles for high lexical overlap
    title_tokens = _tokenize(title)
    if title_tokens:
        art_rows = conn.execute(
            "SELECT id, title FROM articles WHERE status != 'archived' ORDER BY id DESC LIMIT 600"
        ).fetchall()
        for row in art_rows:
            aid = row["id"]
            if exclude_article_id and aid == exclude_article_id:
                continue
            other_t = _tokenize(row["title"] or "")
            if not other_t:
                continue
            union = title_tokens | other_t
            score = len(title_tokens & other_t) / len(union)
            if score > best_score and score >= 0.45:
                best_score = score
                best_id = aid

    return best_id, round(best_score, 3)
