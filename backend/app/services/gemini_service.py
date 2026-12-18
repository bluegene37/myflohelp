# Gene - Dec 12, 2026: Optional Google Gemini AI standardization and grounded Q&A service (via httpx)
import json
import re
import sqlite3
from typing import Any
import httpx
from ..config import get_settings

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def get_gemini_config(conn: sqlite3.Connection) -> tuple[str, str]:
    """Resolve Gemini API key strictly from .env and model from app_settings with .env fallback."""
    settings = get_settings()
    rows = conn.execute(
        "SELECT key, value FROM app_settings WHERE key = 'gemini_model'"
    ).fetchall()
    kv = {r["key"]: r["value"] for r in rows}
    # Gene - Dec 18, 2026: Read Gemini API key strictly from .env/environment (never SQLite app_settings)
    api_key = (settings.gemini_api_key or "").strip()
    model = (kv.get("gemini_model") or settings.gemini_model or "gemini-2.5-flash").strip()
    return api_key, model


def is_ai_configured(conn: sqlite3.Connection) -> bool:
    api_key, _ = get_gemini_config(conn)
    return bool(api_key)


def _call_gemini(api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
    url = GEMINI_ENDPOINT.format(model=model)
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    with httpx.Client(timeout=45.0) as client:
        resp = client.post(url, params={"key": api_key}, json=payload)
        resp.raise_for_status()
        data = resp.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini returned no candidates")
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts).strip()


def standardize_article_with_ai(
    conn: sqlite3.Connection,
    title: str,
    content_md: str,
    audience: str,
) -> dict[str, Any]:
    """
    Standardize legacy converted Markdown into the modern myFLO manual format while preserving
    every existing image token (![...](/media/...)) verbatim.
    """
    api_key, model = get_gemini_config(conn)
    if not api_key:
        raise ValueError("Gemini API key is not configured.")

    image_tokens = re.findall(r"!\[[^\]]*\]\(/media/[^\)]+\)", content_md or "")
    sys_prompt = (
        "You are a senior technical writer for myFLO (by e-Net Solutions). "
        "Reformat the supplied legacy help document into clean, modern Markdown following the myFLO User Manual style: "
        "clear ## Overview, ## Prerequisites (if applicable), ## Step-by-Step Guide (numbered steps), "
        "> [!TIP] / > [!NOTE] / > [!WARNING] callouts where helpful, and ## Troubleshooting / FAQ if relevant. "
        "CRITICAL RULE: Preserve EVERY existing image token ![...](/media/...) verbatim in its logical place — never drop, rename, or invent image URLs. "
        "Return ONLY valid JSON with keys: title, summary, content_md, suggested_tags (array of strings), "
        "suggested_doc_type (one of: user_guide, release_note, how_to, dev_doc, internal_sop), "
        "suggested_audience (one of: public, internal, developer)."
    )
    user_prompt = (
        f"Current Title: {title}\nCurrent Audience: {audience}\n\n"
        f"Source Markdown:\n{content_md[:24000]}"
    )

    raw_text = _call_gemini(api_key, model, sys_prompt, user_prompt)
    cleaned = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.IGNORECASE | re.DOTALL).strip()
    result = json.loads(cleaned)

    # Gene - Dec 12, 2026: Guarantee no existing screenshots are accidentally lost by the model
    out_md = result.get("content_md") or content_md
    for tok in image_tokens:
        url_m = re.search(r"\((/media/[^\)]+)\)", tok)
        if url_m and url_m.group(1) not in out_md:
            out_md += f"\n\n{tok}"

    return {
        "title": result.get("title") or title,
        "summary": result.get("summary") or "",
        "content_md": out_md,
        "suggested_tags": result.get("suggested_tags") or [],
        "suggested_doc_type": result.get("suggested_doc_type") or "user_guide",
        "suggested_audience": result.get("suggested_audience") or audience,
    }


def ask_knowledge_base_with_ai(
    conn: sqlite3.Connection,
    question: str,
    allowed_audiences: list[str],
) -> dict[str, Any]:
    """
    Run strict audience-scoped FTS5 retrieval and ask Gemini to answer strictly from
    matching documentation with clickable article citations.
    """
    api_key, model = get_gemini_config(conn)
    if not api_key:
        raise ValueError("Gemini API key is not configured.")

    tokens = re.findall(r"[a-zA-Z0-9]{2,}", question)
    fts_query = " OR ".join(f'"{t}"*' for t in tokens[:8])
    placeholders = ",".join("?" for _ in allowed_audiences)

    rows = []
    if fts_query:
        rows = conn.execute(
            f"""
            SELECT a.id, a.slug, a.title, a.summary, a.content_md, COALESCE(c.name, 'General') AS category_name
            FROM articles_fts f
            JOIN articles a ON a.id = CAST(f.article_id AS INTEGER)
            LEFT JOIN categories c ON c.id = a.category_id
            WHERE articles_fts MATCH ?
              AND a.status = 'published'
              AND a.audience IN ({placeholders})
            ORDER BY bm25(articles_fts, 0.0, 10.0, 5.0, 4.0, 6.0, 6.0, 1.0)
            LIMIT 6
            """,
            (fts_query, *allowed_audiences),
        ).fetchall()

    if not rows:
        return {
            "answer_md": "I couldn't find any published myFLO documentation matching your question. Try different keywords or contact support@myflo.com.au.",
            "citations": [],
        }

    excerpts = []
    citations = []
    for idx, r in enumerate(rows, start=1):
        citations.append(
            {
                "index": idx,
                "article_id": r["id"],
                "slug": r["slug"],
                "title": r["title"],
                "category_name": r["category_name"],
            }
        )
        excerpts.append(
            f"[{idx}] Title: {r['title']} (Category: {r['category_name']})\n"
            f"Summary: {r['summary']}\n"
            f"Content:\n{(r['content_md'] or '')[:3500]}\n---"
        )

    sys_prompt = (
        "You are the myFLO Help Center assistant. Answer the user's question ONLY using the provided "
        "documentation excerpts. Cite sources inline as [1], [2], etc. If the excerpts do not contain "
        "enough information to answer completely, clearly state what is missing and suggest contacting support@myflo.com.au."
    )
    user_prompt = f"Question: {question}\n\nDocumentation Excerpts:\n\n" + "\n\n".join(excerpts)
    answer_md = _call_gemini(api_key, model, sys_prompt, user_prompt)
    return {"answer_md": answer_md, "citations": citations}
