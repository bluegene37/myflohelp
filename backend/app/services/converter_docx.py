# Gene - Dec 12, 2026: Smart deterministic .docx to standardized Markdown converter with image deduplication
import io
import os
import re
import sqlite3
from typing import Any
from docx import Document
from docx.oxml.ns import qn
from .media_store import save_image_bytes

HEADING_PATTERN_RE = re.compile(
    r"^(overview|what is new|what happened before|what changed|key changes|prerequisites|"
    r"troubleshooting|summary|conclusion|faq|background|purpose|notes?|"
    r"part\s+\d+[:\s–-].*|step\s+\d+[:\s–-].*|how to\s+.+|fix:\s+.+|enhancement:\s+.+)$",
    re.IGNORECASE,
)
FIGURE_CAPTION_RE = re.compile(r"^(?:figure|fig\.?)\s+\d+\s*[:.\-–]?\s*(.+)$", re.IGNORECASE)
BULLET_PREFIX_RE = re.compile(r"^[•●▪◦▫‣\-]\s+")
NUMBERED_PREFIX_RE = re.compile(r"^\d+[.)]\s+")
CALLOUT_PREFIX_RE = re.compile(r"^(note|tip|important|warning|caution)\s*:\s*(.+)$", re.IGNORECASE)

# Gene - Dec 12, 2026: XML namespaces used in Word drawings and VML images
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_V = "urn:schemas-microsoft-com:vml"


def _clean_filename_title(filename: str) -> str:
    stem = os.path.splitext(os.path.basename(filename))[0]
    cleaned = re.sub(r"[_\-]+", " ", stem).strip()
    return cleaned or "Untitled Document"


def _extract_paragraph_runs_md(p_el: Any) -> tuple[str, bool, int]:
    """
    Extract formatted inline Markdown from a w:p element, plus whether the paragraph
    is predominantly bold and its max font size (in half-points, e.g., 28 = 14pt).
    """
    parts: list[str] = []
    total_chars = 0
    bold_chars = 0
    max_sz = 0

    # Gene - Dec 26, 2026: Skip mc:Fallback subtrees inside mc:AlternateContent to avoid duplicating shapes/textboxes
    def _iter_non_fallback_runs(node: Any):
        for child in node:
            tag = child.tag.split("}")[-1]
            if tag == "Fallback":
                continue
            if tag == "r":
                yield child
            else:
                yield from _iter_non_fallback_runs(child)

    for child in _iter_non_fallback_runs(p_el):
        if True:
            # Gene - Dec 12, 2026: Collect run formatting (skip runs nested inside alternateContent fallback if duplicate)
            rpr = child.find(qn("w:rPr"))
            is_bold = False
            is_italic = False
            sz_val = 0
            if rpr is not None:
                b_el = rpr.find(qn("w:b"))
                if b_el is not None and b_el.get(qn("w:val"), "1") not in ("0", "false"):
                    is_bold = True
                i_el = rpr.find(qn("w:i"))
                if i_el is not None and i_el.get(qn("w:val"), "1") not in ("0", "false"):
                    is_italic = True
                sz_el = rpr.find(qn("w:sz"))
                if sz_el is not None:
                    try:
                        sz_val = int(sz_el.get(qn("w:val"), "0"))
                    except ValueError:
                        sz_val = 0
            if sz_val > max_sz:
                max_sz = sz_val

            run_text = "".join(t.text for t in child.findall(qn("w:t")) if t.text)
            if not run_text:
                continue
            total_chars += len(run_text.strip())
            if is_bold:
                bold_chars += len(run_text.strip())

            # Gene - Dec 12, 2026: Preserve leading/trailing whitespace outside Markdown emphasis markers
            lead_ws = run_text[: len(run_text) - len(run_text.lstrip())]
            trail_ws = run_text[len(run_text.rstrip()) :]
            core = run_text.strip()
            if not core:
                parts.append(run_text)
                continue
            if is_bold and is_italic:
                formatted = f"***{core}***"
            elif is_bold:
                formatted = f"**{core}**"
            elif is_italic:
                formatted = f"*{core}*"
            else:
                formatted = core
            parts.append(f"{lead_ws}{formatted}{trail_ws}")

    raw_text = "".join(parts)
    # Gene - Dec 12, 2026: Collapse adjacent identical bold markers like **foo****bar** -> **foobar**
    # Gene - Dec 26, 2026: Do not inject a space when collapsing adjacent **** inside a single word
    raw_text = re.sub(r"\*\*\*\*", "", raw_text)
    raw_text = re.sub(r"\*\*\s+\*\*", " ", raw_text)
    predominantly_bold = total_chars > 0 and (bold_chars / total_chars) >= 0.8
    return raw_text.strip(), predominantly_bold, max_sz


def _plain_text_from_p(p_el: Any) -> str:
    return "".join(t.text for t in p_el.iter(qn("w:t")) if t.text).strip()


def _extract_images_from_p(
    conn: sqlite3.Connection,
    doc: Document,
    p_el: Any,
) -> list[str]:
    """Extract all embedded DrawingML/VML images from a paragraph element and deduplicate them."""
    urls: list[str] = []
    seen_rids: set[str] = set()

    for blip in p_el.iter(f"{{{NS_A}}}blip"):
        rid = blip.get(f"{{{NS_R}}}embed")
        if rid and rid not in seen_rids:
            seen_rids.add(rid)
            rel = doc.part.rels.get(rid)
            if rel and getattr(rel, "target_part", None) is not None:
                part = rel.target_part
                url = save_image_bytes(
                    conn,
                    part.blob,
                    os.path.basename(str(part.partname)),
                    "Screenshot",
                )
                if url:
                    urls.append(url)

    for vimg in p_el.iter(f"{{{NS_V}}}imagedata"):
        rid = vimg.get(f"{{{NS_R}}}id")
        if rid and rid not in seen_rids:
            seen_rids.add(rid)
            rel = doc.part.rels.get(rid)
            if rel and getattr(rel, "target_part", None) is not None:
                part = rel.target_part
                url = save_image_bytes(
                    conn,
                    part.blob,
                    os.path.basename(str(part.partname)),
                    "Screenshot",
                )
                if url:
                    urls.append(url)

    return urls


def _convert_table_to_md(tbl_el: Any) -> str:
    """Convert a Word w:tbl element into a clean GFM Markdown table."""
    rows_data: list[list[str]] = []
    for tr in tbl_el.findall(qn("w:tr")):
        cells: list[str] = []
        for tc in tr.findall(qn("w:tc")):
            cell_lines = [
                _plain_text_from_p(p)
                for p in tc.findall(qn("w:p"))
            ]
            cell_text = " ".join(l for l in cell_lines if l).replace("|", "\\|").strip()
            cells.append(cell_text)
        if any(cells):
            rows_data.append(cells)

    if not rows_data:
        return ""

    col_count = max(len(r) for r in rows_data)
    normalized = [r + [""] * (col_count - len(r)) for r in rows_data]
    header = normalized[0]
    sep = ["---"] * col_count
    md_rows = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(sep) + " |",
    ]
    for r in normalized[1:]:
        md_rows.append("| " + " | ".join(r) + " |")
    return "\n".join(md_rows)


def _iter_body_elements(container_el: Any):
    """Yield w:p and w:tbl elements in document order, unwrapping w:sdt blocks if present."""
    for child in container_el:
        tag = child.tag.split("}")[-1]
        if tag in ("p", "tbl"):
            yield tag, child
        elif tag == "sdt":
            sdt_content = child.find(qn("w:sdtContent"))
            if sdt_content is not None:
                yield from _iter_body_elements(sdt_content)


def convert_docx_bytes(
    conn: sqlite3.Connection,
    raw_bytes: bytes,
    filename: str = "document.docx",
) -> dict[str, Any]:
    """
    Deterministically convert a .docx file into standardized Markdown, extracting all
    images with SHA-256 deduplication and promoting visual/unstyled headings.
    """
    doc = Document(io.BytesIO(raw_bytes))
    blocks: list[dict[str, Any]] = []
    image_count = 0
    seen_title = ""

    # Gene - Dec 12, 2026: Inspect numbering definitions to distinguish ordered vs unordered lists
    num_fmt_map: dict[str, str] = {}
    try:
        numbering_part = doc.part.numbering_part
        if numbering_part is not None:
            nroot = numbering_part.numbering_definitions._numbering
            abstract_fmt: dict[str, str] = {}
            for anum in nroot.findall(qn("w:abstractNum")):
                aid = anum.get(qn("w:abstractNumId"), "")
                lvl0 = anum.find(qn("w:lvl"))
                if lvl0 is not None:
                    nf = lvl0.find(qn("w:numFmt"))
                    if nf is not None:
                        abstract_fmt[aid] = nf.get(qn("w:val"), "bullet")
            for num in nroot.findall(qn("w:num")):
                nid = num.get(qn("w:numId"), "")
                aref = num.find(qn("w:abstractNumId"))
                if aref is not None:
                    aid = aref.get(qn("w:val"), "")
                    num_fmt_map[nid] = abstract_fmt.get(aid, "bullet")
    except Exception:
        pass

    for idx, (kind, el) in enumerate(_iter_body_elements(doc.element.body)):
        if kind == "tbl":
            tbl_md = _convert_table_to_md(el)
            if tbl_md:
                blocks.append({"type": "table", "md": tbl_md})
            continue

        # Gene - Dec 12, 2026: Process paragraph images first, then text
        imgs = _extract_images_from_p(conn, doc, el)
        for img_url in imgs:
            image_count += 1
            blocks.append({"type": "image", "url": img_url, "caption": f"Screenshot {image_count}"})

        plain = _plain_text_from_p(el)
        if not plain:
            continue

        # Gene - Dec 12, 2026: Merge Figure N captions straight onto preceding screenshot block
        fig_match = FIGURE_CAPTION_RE.match(plain)
        if fig_match and blocks and blocks[-1]["type"] == "image":
            blocks[-1]["caption"] = plain
            continue

        ppr = el.find(qn("w:pPr"))
        style_val = ""
        has_num_pr = False
        num_id = ""
        ilvl = 0
        if ppr is not None:
            st = ppr.find(qn("w:pStyle"))
            if st is not None:
                style_val = st.get(qn("w:val"), "")
            npr = ppr.find(qn("w:numPr"))
            if npr is not None:
                has_num_pr = True
                nid_el = npr.find(qn("w:numId"))
                ilvl_el = npr.find(qn("w:ilvl"))
                if nid_el is not None:
                    num_id = nid_el.get(qn("w:val"), "")
                if ilvl_el is not None:
                    try:
                        ilvl = int(ilvl_el.get(qn("w:val"), "0"))
                    except ValueError:
                        ilvl = 0

        md_line, is_bold, max_sz = _extract_paragraph_runs_md(el)
        if not md_line:
            md_line = plain

        low_style = style_val.lower()
        is_explicit_list = has_num_pr or bool(BULLET_PREFIX_RE.match(plain)) or bool(NUMBERED_PREFIX_RE.match(plain))

        # Gene - Dec 12, 2026: Detect Word heading styles or visual/pattern headings
        heading_level = 0
        if low_style in ("title",):
            heading_level = 1
        elif low_style in ("subtitle",):
            heading_level = 2
        elif low_style.startswith("heading"):
            m_lvl = re.search(r"(\d+)", low_style)
            heading_level = min(4, max(1, int(m_lvl.group(1)))) if m_lvl else 2
        elif not is_explicit_list and 3 <= len(plain) <= 115 and not plain.endswith((".", "!", "?", ";", ",")):
            if not seen_title and len(blocks) <= 2 and (max_sz >= 26 or is_bold):
                heading_level = 1
            elif max_sz >= 32:
                heading_level = 2
            elif max_sz >= 26:
                heading_level = 3
            elif HEADING_PATTERN_RE.match(plain):
                heading_level = 2 if plain.lower().startswith(("overview", "what is new", "part ", "how to ")) else 3
            elif is_bold and len(plain) <= 75 and ":" not in plain[:25]:
                heading_level = 2 if len(plain.split()) <= 6 else 3

        if heading_level == 1 and not seen_title:
            seen_title = plain
            # Gene - Dec 12, 2026: Top H1 stored as article title; keep H1 in body only if helpful
            blocks.append({"type": "heading", "level": 1, "text": plain})
            continue
        if heading_level > 0:
            lvl = 2 if heading_level == 1 else heading_level
            blocks.append({"type": "heading", "level": lvl, "text": plain})
            continue

        # Gene - Dec 12, 2026: Format bullet and numbered lists cleanly
        if has_num_pr:
            indent = "  " * min(3, ilvl)
            clean_item = BULLET_PREFIX_RE.sub("", NUMBERED_PREFIX_RE.sub("", md_line)).strip()
            fmt = num_fmt_map.get(num_id, "bullet")
            marker = "1." if fmt != "bullet" else "-"
            blocks.append({"type": "list", "md": f"{indent}{marker} {clean_item}"})
            continue
        if BULLET_PREFIX_RE.match(plain):
            clean_item = BULLET_PREFIX_RE.sub("", plain).strip()
            blocks.append({"type": "list", "md": f"- {clean_item}"})
            continue
        if NUMBERED_PREFIX_RE.match(plain):
            blocks.append({"type": "list", "md": md_line})
            continue

        # Gene - Dec 12, 2026: Upgrade Note:/Tip:/Important:/Warning: paragraphs to callout blocks
        callout_m = CALLOUT_PREFIX_RE.match(plain)
        if callout_m:
            kind_c = callout_m.group(1).upper()
            if kind_c == "CAUTION":
                kind_c = "WARNING"
            body_c = callout_m.group(2).strip()
            blocks.append({"type": "callout", "md": f"> [!{kind_c}]\n> {body_c}"})
            continue

        blocks.append({"type": "paragraph", "md": md_line})

    # Gene - Dec 12, 2026: Assemble clean Markdown from structured blocks
    md_parts: list[str] = []
    for i, blk in enumerate(blocks):
        btype = blk["type"]
        if btype == "heading":
            md_parts.append(f"{'#' * blk['level']} {blk['text']}")
        elif btype == "image":
            alt = blk["caption"].replace("[", "(").replace("]", ")")
            md_parts.append(f"![{alt}]({blk['url']})")
        elif btype == "list":
            # Keep consecutive list items separated by single newline
            if i > 0 and blocks[i - 1]["type"] == "list":
                md_parts[-1] = md_parts[-1] + "\n" + blk["md"]
            else:
                md_parts.append(blk["md"])
        else:
            md_parts.append(blk["md"])

    title = seen_title or _clean_filename_title(filename)
    summary = ""
    for blk in blocks:
        if blk["type"] == "paragraph":
            txt = re.sub(r"[*_`]", "", blk["md"]).strip()
            if len(txt) >= 20:
                summary = (txt[:237] + "...") if len(txt) > 240 else txt
                break

    content_md = "\n\n".join(md_parts).strip()
    return {
        "title": title,
        "summary": summary,
        "content_md": content_md,
        "image_count": image_count,
    }
