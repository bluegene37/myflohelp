# Gene - Dec 12, 2026: Deterministic converters for .md, .pdf, and .html/.htm documents
import hashlib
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
    cleaned = re.sub(r"[_\-]+", " ", stem)
    return re.sub(r"\s+", " ", cleaned).strip() or "Untitled Document"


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


_MONTH_NAMES = (
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
)
_MONTH_YEAR_RE = re.compile(rf"\b({_MONTH_NAMES})\s+(201[5-9]|202[0-9])\b", re.IGNORECASE)
_SLASH_YEAR_RE = re.compile(r"\b\d{1,2}/\d{1,2}/(201[5-9]|202[0-9])\b")
_COPYRIGHT_LINE_RE = re.compile(r"^copyright\s+e-net\s+solutions\b.*$", re.IGNORECASE)
_PAGE_ONLY_RE = re.compile(r"^page\s+\d+(?:\s+of\s+\d+)?$", re.IGNORECASE)
_MONTH_YEAR_ONLY_RE = re.compile(rf"^(?:{_MONTH_NAMES})\s+20\d{{2}}$", re.IGNORECASE)
_HEADER_PAGE_SUFFIX_RE = re.compile(r"\bpage\s+\d+(?:\s+of\s+\d+)?\s*$", re.IGNORECASE)
_HEADER_DATE_SUFFIX_RE = re.compile(
    rf"(?:(?:{_MONTH_NAMES})\s+20\d{{2}}|\d{{1,2}}/\d{{1,2}}/20\d{{2}})\s*$",
    re.IGNORECASE,
)
_BULLET_PREFIX_RE = re.compile(r"^[\uf0b7\uf0a7\uf0d8\u2022\u25aa\u25cf\u25cb•▪●○]\s*")


def _extract_pdf_page1_year(page1_text: str) -> int | None:
    """Extract archive year from Page 1 letterhead dates (e.g. 'November 2024' or '13/03/2024')."""
    # Gene - Dec 15, 2026: Detect publication year from PDF header text when folder path lacks year
    m = _MONTH_YEAR_RE.search(page1_text or "")
    if m:
        return int(m.group(2))
    m2 = _SLASH_YEAR_RE.search(page1_text or "")
    if m2:
        return int(m2.group(1))
    return None


def _is_pdf_section_heading(line: str, next_line: str) -> bool:
    """Heuristically identify standalone section headings in extracted PDF lines."""
    if not line or len(line) > 80 or line.startswith("- "):
        return False
    if line.endswith((".", ",", ";", "!", "?")):
        return False
    if not next_line:
        return False
    if next_line.startswith("- ") or len(next_line) >= 35 or next_line.endswith("."):
        words = line.split()
        if 1 <= len(words) <= 10 and re.search(r"[A-Za-z]", line) and not line.endswith(":"):
            if re.match(r"^\d+(?:\.\d+)?\.?\s+[A-Z]", line) or words[0][0].isupper():
                return True
    return False


def convert_pdf_bytes(
    conn: sqlite3.Connection,
    raw_bytes: bytes,
    filename: str = "document.pdf",
    skip_image_hashes: set[str] | None = None,
) -> dict[str, Any]:
    """Extract readable Markdown sections and embedded images from a PDF document."""
    reader = PdfReader(io.BytesIO(raw_bytes))

    # Gene - Dec 15, 2026: Detect repeating small letterhead logos across multi-page PDFs
    local_skip_hashes: set[str] = set(skip_image_hashes or ())
    if len(reader.pages) >= 2:
        page_hits: dict[str, int] = {}
        for page in reader.pages:
            seen_on_page: set[str] = set()
            try:
                for img_file in page.images:
                    if len(img_file.data) <= 65536:
                        h = hashlib.sha256(img_file.data).hexdigest()
                        seen_on_page.add(h)
            except Exception:
                pass
            for h in seen_on_page:
                page_hits[h] = page_hits.get(h, 0) + 1
        for h, cnt in page_hits.items():
            if cnt >= 2:
                local_skip_hashes.add(h)

    page1_raw = (reader.pages[0].extract_text() or "") if reader.pages else ""
    detected_year = _extract_pdf_page1_year(page1_raw)

    base_name = os.path.basename(filename or "").strip()
    cleaned_fname = _clean_filename_title(filename) if base_name else ""
    has_meaningful_filename = (
        bool(cleaned_fname)
        and base_name.lower() != "document.pdf"
        and bool(re.search(r"[a-zA-Z]", cleaned_fname))
    )

    md_sections: list[str] = []
    image_count = 0
    first_clean_line = ""
    title = cleaned_fname if has_meaningful_filename else ""
    norm_title = re.sub(r"[^a-z0-9]", "", title.lower()) if title else ""
    summary = ""

    for page_idx, page in enumerate(reader.pages, start=1):
        txt = (page.extract_text() or "").replace("\xa0", " ").strip()
        cleaned_lines: list[str] = []
        if txt:
            raw_lines = [re.sub(r"\s+", " ", l).strip() for l in txt.splitlines()]
            non_empty = [l for l in raw_lines if l]

            # Gene - Dec 15, 2026: Strip myFLO PDF running letterhead lines, page numbers, and copyright footers
            non_empty_idx = 0
            for line in non_empty:
                is_top_header = non_empty_idx < 3
                non_empty_idx += 1
                if _COPYRIGHT_LINE_RE.match(line) or _PAGE_ONLY_RE.match(line) or _MONTH_YEAR_ONLY_RE.match(line):
                    continue
                if is_top_header and (
                    _HEADER_PAGE_SUFFIX_RE.search(line) or _HEADER_DATE_SUFFIX_RE.search(line)
                ):
                    continue
                line = _BULLET_PREFIX_RE.sub("- ", line)
                if not first_clean_line:
                    first_clean_line = line[:140]
                cleaned_lines.append(line)

            if page_idx == 1:
                if not title:
                    title = first_clean_line or "Untitled Document"
                    norm_title = re.sub(r"[^a-z0-9]", "", title.lower())
                if cleaned_lines:
                    norm_first = re.sub(r"[^a-z0-9]", "", cleaned_lines[0].lower())
                    base_norm_title = re.sub(r"v\d+(?:\.\d+)?$", "", norm_title)
                    if norm_title and (norm_first == norm_title or norm_first == base_norm_title):
                        cleaned_lines = cleaned_lines[1:]

            # Gene - Dec 15, 2026: Reflow wrapped PDF lines and promote genuine standalone section headings
            blocks: list[str] = []
            i = 0
            while i < len(cleaned_lines):
                cur = cleaned_lines[i]
                next_l = cleaned_lines[i + 1] if i + 1 < len(cleaned_lines) else ""
                if cur.startswith("- "):
                    blocks.append(cur)
                    i += 1
                    continue
                if _is_pdf_section_heading(cur, next_l):
                    heading_txt = cur.rstrip(":").strip()
                    blocks.append(f"## {heading_txt}")
                    i += 1
                    continue

                para = cur
                while i + 1 < len(cleaned_lines):
                    nxt = cleaned_lines[i + 1]
                    if nxt.startswith("- "):
                        break
                    after_nxt = cleaned_lines[i + 2] if i + 2 < len(cleaned_lines) else ""
                    if _is_pdf_section_heading(nxt, after_nxt):
                        break
                    prev_closed = para.endswith((".", ":", "?", "!"))
                    if not prev_closed and (len(para) >= 45 or (nxt and nxt[0].islower())):
                        para = f"{para} {nxt}"
                        i += 1
                    else:
                        break
                blocks.append(para)
                i += 1

            if blocks:
                if not summary:
                    for b in blocks:
                        if not b.startswith(("## ", "- ")) and len(b) >= 20:
                            summary = (b[:237] + "...") if len(b) > 240 else b
                            break
                md_sections.append("\n\n".join(blocks))

        # Gene - Dec 12, 2026: Extract embedded PDF images cleanly via pypdf + media_store
        try:
            for img_file in page.images:
                img_hash = hashlib.sha256(img_file.data).hexdigest()
                if img_hash in local_skip_hashes:
                    continue
                url = save_image_bytes(conn, img_file.data, img_file.name, f"Figure {image_count + 1}")
                if url:
                    image_count += 1
                    md_sections.append(f"![Figure {image_count}]({url})")
        except Exception:
            pass

    if not title:
        title = cleaned_fname or "Untitled Document"
    body_md = f"# {title}\n\n" + "\n\n".join(md_sections)
    return {
        "title": title,
        "summary": summary,
        "content_md": body_md.strip(),
        "image_count": image_count,
        "source_year": detected_year,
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
