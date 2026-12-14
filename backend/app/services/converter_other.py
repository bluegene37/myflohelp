# Gene - Dec 12, 2026: Deterministic converters for .md, .pdf, and .html/.htm documents
import io
import os
import re
import sqlite3
from typing import Any
from bs4 import BeautifulSoup
from pypdf import PdfReader
from .media_store import save_image_bytes


def _clean_filename_title(filename: str) -> str:
    stem = os.path.splitext(os.path.basename(filename))[0]
    return re.sub(r"[_\-]+", " ", stem).strip() or "Untitled Document"


def convert_markdown_bytes(raw_bytes: bytes, filename: str = "document.md") -> dict[str, Any]:
    """Parse an uploaded .md/.txt file, extracting title and summary while preserving Mermaid/GFM."""
    text = raw_bytes.decode("utf-8", errors="replace").lstrip("\ufeff")
    lines = text.splitlines()

    title = ""
    for line in lines:
        s = line.strip()
        if s.startswith("# "):
            title = s[2:].strip()
            break
    if not title:
        title = _clean_filename_title(filename)

    summary = ""
    in_code = False
    for line in lines:
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not s or s.startswith(("#", "---", "|", ">", "![", "-", "*", "**Version:**", "**Applies to:**")):
            continue
        clean = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", s)
        clean = re.sub(r"[*_`]", "", clean).strip()
        if len(clean) >= 20:
            summary = (clean[:237] + "...") if len(clean) > 240 else clean
            break

    return {
        "title": title,
        "summary": summary,
        "content_md": text.strip(),
        "image_count": len(re.findall(r"!\[[^\]]*\]\([^\)]+\)", text)),
    }


def convert_pdf_bytes(
    conn: sqlite3.Connection,
    raw_bytes: bytes,
    filename: str = "document.pdf",
) -> dict[str, Any]:
    """Extract readable Markdown sections and embedded images from a PDF document."""
    reader = PdfReader(io.BytesIO(raw_bytes))
    md_sections: list[str] = []
    image_count = 0
    first_title = ""
    summary = ""

    for page_idx, page in enumerate(reader.pages, start=1):
        txt = (page.extract_text() or "").strip()
        if txt:
            lines = [l.rstrip() for l in txt.splitlines() if l.strip()]
            if page_idx == 1 and lines and not first_title:
                first_title = lines[0][:140]
            if len(reader.pages) > 1:
                md_sections.append(f"## Page {page_idx}\n\n" + "\n\n".join(lines))
            else:
                md_sections.append("\n\n".join(lines))
            if not summary:
                for l in lines[1:]:
                    if len(l) >= 20:
                        summary = (l[:237] + "...") if len(l) > 240 else l
                        break

        # Gene - Dec 12, 2026: Extract embedded PDF images cleanly via pypdf + media_store
        try:
            for img_file in page.images:
                url = save_image_bytes(conn, img_file.data, img_file.name, f"Page {page_idx} Image")
                if url:
                    image_count += 1
                    md_sections.append(f"![Page {page_idx} Figure {image_count}]({url})")
        except Exception:
            pass

    title = first_title or _clean_filename_title(filename)
    body_md = f"# {title}\n\n" + "\n\n".join(md_sections)
    return {
        "title": title,
        "summary": summary,
        "content_md": body_md.strip(),
        "image_count": image_count,
    }


def convert_html_bytes(raw_bytes: bytes, filename: str = "document.html") -> dict[str, Any]:
    """Convert legacy HTML/Word-exported .htm pages into clean Markdown."""
    html_text = raw_bytes.decode("utf-8", errors="replace")
    soup = BeautifulSoup(html_text, "lxml")

    for bad in soup(["script", "style", "meta", "link", "noscript"]):
        bad.decompose()

    title = ""
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        title = h1.get_text(" ", strip=True)
    elif soup.title and soup.title.string:
        title = soup.title.string.strip()
    if not title:
        title = _clean_filename_title(filename)

    root = soup.body or soup
    md_blocks: list[str] = [f"# {title}"]
    summary = ""

    for el in root.find_all(["h2", "h3", "h4", "p", "ul", "ol", "pre", "table", "blockquote"]):
        # Skip nested children of lists/tables already processed
        if el.find_parent(["table", "ul", "ol", "blockquote"]) and el.name not in ("li",):
            continue
        tag = el.name
        if tag in ("h2", "h3", "h4"):
            lvl = int(tag[1])
            txt = el.get_text(" ", strip=True)
            if txt:
                md_blocks.append(f"{'#' * lvl} {txt}")
        elif tag == "p":
            txt = el.get_text(" ", strip=True)
            if txt:
                md_blocks.append(txt)
                if not summary and len(txt) >= 20:
                    summary = (txt[:237] + "...") if len(txt) > 240 else txt
        elif tag in ("ul", "ol"):
            items = []
            for idx_li, li in enumerate(el.find_all("li", recursive=False), start=1):
                t = li.get_text(" ", strip=True)
                if t:
                    prefix = f"{idx_li}." if tag == "ol" else "-"
                    items.append(f"{prefix} {t}")
            if items:
                md_blocks.append("\n".join(items))
        elif tag == "pre":
            code = el.get_text("\n", strip=False).strip("\n")
            if code:
                md_blocks.append(f"```\n{code}\n```")
        elif tag == "blockquote":
            t = el.get_text(" ", strip=True)
            if t:
                md_blocks.append(f"> {t}")
        elif tag == "table":
            rows = []
            for tr in el.find_all("tr"):
                cells = [c.get_text(" ", strip=True).replace("|", "\\|") for c in tr.find_all(["th", "td"])]
                if any(cells):
                    rows.append(cells)
            if rows:
                cols = max(len(r) for r in rows)
                norm = [r + [""] * (cols - len(r)) for r in rows]
                tbl_lines = [
                    "| " + " | ".join(norm[0]) + " |",
                    "| " + " | ".join(["---"] * cols) + " |",
                ]
                for r in norm[1:]:
                    tbl_lines.append("| " + " | ".join(r) + " |")
                md_blocks.append("\n".join(tbl_lines))

    return {
        "title": title,
        "summary": summary,
        "content_md": "\n\n".join(md_blocks).strip(),
        "image_count": 0,
    }
