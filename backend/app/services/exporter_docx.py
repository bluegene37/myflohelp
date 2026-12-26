# Gene - Dec 12, 2026: Branded Word (.docx) exporter built from the official myFLO letterhead template
import io
import re
from pathlib import Path
from typing import Any
from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image
from ..config import get_settings
# Gene - Dec 26, 2026: Parse workflow and chart JSON fences into clean structured Word tables instead of raw JSON
from .workflow_svg import parse_chart_json, parse_workflow_json

EMERALD = RGBColor(0x0A, 0x8F, 0x5C)
DARK_SLATE = RGBColor(0x10, 0x22, 0x1B)
MUTED_SLATE = RGBColor(0x4B, 0x63, 0x59)

INLINE_TOKEN_RE = re.compile(r"(\*\*\*[^*]+\*\*\*|\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[[^\]]+\]\([^\)]+\))")
IMG_LINE_RE = re.compile(r"^!\[([^\]]*)\]\(([^\)]+)\)$")


def _shade_cell(cell: Any, hex_color: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tc_pr.append(shd)


def _apply_table_borders(tbl: Any, color: str = "C8E9D7", sz: str = "4") -> None:
    """Apply clean hairline borders directly in OOXML so any custom .docx template works."""
    tbl_pr = tbl._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _add_list_paragraph(doc: Document, text_item: str, ordered: bool, index: int) -> None:
    """Add a bulleted or numbered paragraph safely regardless of template built-in styles."""
    style_names = {s.name for s in doc.styles}
    preferred = "List Number" if ordered else "List Bullet"
    if preferred in style_names:
        lp = doc.add_paragraph(style=preferred)
        lp.paragraph_format.space_after = Pt(3)
        _add_inline_runs(lp, text_item)
        return

    lp = doc.add_paragraph(style="List Paragraph" if "List Paragraph" in style_names else None)
    lp.paragraph_format.left_indent = Inches(0.3)
    lp.paragraph_format.first_line_indent = Inches(-0.18)
    lp.paragraph_format.space_after = Pt(3)
    prefix = f"{index}. " if ordered else "• "
    pr = lp.add_run(prefix)
    pr.bold = ordered
    pr.font.color.rgb = EMERALD
    _add_inline_runs(lp, text_item)


def _set_cell_margins(cell: Any, top=80, bottom=80, left=140, right=140) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        mar.append(node)
    tc_pr.append(mar)


# Gene - Dec 26, 2026: Prevent Word table rows from splitting mid-row and repeat header rows across page breaks
def _set_row_cant_split(row: Any, is_header: bool = False) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:cantSplit"))
    if is_header:
        tr_pr.append(OxmlElement("w:tblHeader"))


# Gene - Dec 26, 2026: Insert clickable OOXML hyperlinks in exported Word documents for http(s)/mailto URLs
def _add_hyperlink(paragraph: Any, label: str, url: str) -> None:
    clean_url = (url or "").strip()
    if not clean_url.startswith(("http://", "https://", "mailto:")):
        r = paragraph.add_run(label)
        r.font.color.rgb = EMERALD
        r.underline = True
        return
    try:
        r_id = paragraph.part.relate_to(clean_url, RT.HYPERLINK, is_external=True)
        hyperlink = OxmlElement("w:hyperlink")
        hyperlink.set(qn("r:id"), r_id)
        new_run = OxmlElement("w:r")
        r_pr = OxmlElement("w:rPr")
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "0A8F5C")
        r_pr.append(color)
        u_el = OxmlElement("w:u")
        u_el.set(qn("w:val"), "single")
        r_pr.append(u_el)
        new_run.append(r_pr)
        t_el = OxmlElement("w:t")
        t_el.text = label
        new_run.append(t_el)
        hyperlink.append(new_run)
        paragraph._p.append(hyperlink)
    except Exception:
        r = paragraph.add_run(label)
        r.font.color.rgb = EMERALD
        r.underline = True


def _split_gfm_row(row_line: str) -> list[str]:
    """Split a GFM Markdown table row while preserving escaped pipes (\\|)."""
    trimmed = row_line.strip()
    if trimmed.startswith("|"):
        trimmed = trimmed[1:]
    if trimmed.endswith("|") and not trimmed.endswith("\\|"):
        trimmed = trimmed[:-1]
    parts = re.split(r"(?<!\\)\|", trimmed)
    return [p.replace("\\|", "|").strip() for p in parts]


def _add_inline_runs(paragraph: Any, text: str, base_color: RGBColor = DARK_SLATE) -> None:
    """Parse **bold**, *italic*, `code`, and [link](url) tokens into formatted docx runs."""
    pos = 0
    for m in INLINE_TOKEN_RE.finditer(text):
        if m.start() > pos:
            r = paragraph.add_run(text[pos : m.start()])
            r.font.color.rgb = base_color
        tok = m.group(0)
        if tok.startswith("***") and tok.endswith("***"):
            r = paragraph.add_run(tok[3:-3])
            r.bold = True
            r.italic = True
            r.font.color.rgb = base_color
        elif tok.startswith("**") and tok.endswith("**"):
            r = paragraph.add_run(tok[2:-2])
            r.bold = True
            r.font.color.rgb = base_color
        elif tok.startswith("*") and tok.endswith("*"):
            r = paragraph.add_run(tok[1:-1])
            r.italic = True
            r.font.color.rgb = base_color
        elif tok.startswith("`") and tok.endswith("`"):
            r = paragraph.add_run(tok[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(9.5)
            r.font.color.rgb = EMERALD
        elif tok.startswith("["):
            link_m = re.match(r"^\[([^\]]+)\]\(([^\)]+)\)$", tok)
            label = link_m.group(1) if link_m else tok
            href = link_m.group(2) if link_m else ""
            _add_hyperlink(paragraph, label, href)
        pos = m.end()
    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        r.font.color.rgb = base_color


def _resolve_media_path(url: str) -> Path | None:
    settings = get_settings()
    if not url:
        return None
    if url.startswith("/media/"):
        rel = url[len("/media/") :].lstrip("/")
        media_root = settings.media_dir.resolve()
        candidate = (media_root / rel).resolve()
        # Gene - Dec 26, 2026: Use Path.is_relative_to instead of string prefix check for path traversal safety
        if candidate.is_relative_to(media_root) and candidate.is_file():
            return candidate
    return None


def export_article_to_docx_bytes(article: dict[str, Any]) -> bytes:
    """Render an article into a branded Word (.docx) file using the official myFLO template."""
    settings = get_settings()
    template_path = settings.assets_dir / "myflo_template.docx"
    doc = Document(str(template_path)) if template_path.exists() else Document()

    # Gene - Dec 12, 2026: Clear placeholder empty paragraphs from the template body
    for p in list(doc.paragraphs):
        p._element.getparent().remove(p._element)
    for t in list(doc.tables):
        t._element.getparent().remove(t._element)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10.5)

    # Title
    title_p = doc.add_paragraph()
    title_p.paragraph_format.space_before = Pt(4)
    title_p.paragraph_format.space_after = Pt(6)
    tr = title_p.add_run(article.get("title", "myFLO Guide"))
    tr.bold = True
    tr.font.size = Pt(20)
    tr.font.color.rgb = EMERALD

    if article.get("summary"):
        sum_p = doc.add_paragraph()
        sum_p.paragraph_format.space_after = Pt(10)
        sr = sum_p.add_run(article["summary"])
        sr.italic = True
        sr.font.size = Pt(10.5)
        sr.font.color.rgb = MUTED_SLATE

    # Branded Metadata Bar Table
    meta_rows = [
        ("Category", article.get("category_name") or "General"),
        ("Document Type", (article.get("doc_type") or "user_guide").replace("_", " ").title()),
        ("Version / Audience", f"v{article.get('version_label', '1.0')}  •  {(article.get('audience') or 'public').title()}"),
        ("Last Updated", (article.get("updated_at") or "")[:10]),
    ]
    screen_keys = [sk["screen_key"] for sk in article.get("screen_keys", []) if sk.get("screen_key")]
    if screen_keys:
        meta_rows.append(("Applies To Screens", ", ".join(screen_keys)))

    meta_tbl = doc.add_table(rows=len(meta_rows), cols=2)
    _apply_table_borders(meta_tbl, color="C8E9D7")
    for idx, (k, v) in enumerate(meta_rows):
        row = meta_tbl.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Inches(1.8)
        c1.width = Inches(4.5)
        _shade_cell(c0, "ECF7F1")
        _shade_cell(c1, "FFFFFF")
        _set_cell_margins(c0, 60, 60, 110, 110)
        _set_cell_margins(c1, 60, 60, 110, 110)
        p0 = c0.paragraphs[0]
        r0 = p0.add_run(k)
        r0.bold = True
        r0.font.size = Pt(9.5)
        r0.font.color.rgb = EMERALD
        p1 = c1.paragraphs[0]
        r1 = p1.add_run(v)
        r1.font.size = Pt(9.5)
        r1.font.color.rgb = DARK_SLATE

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(6)

    # Parse Markdown content line by line
    lines = (article.get("content_md") or "").splitlines()
    i = 0
    first_h1_skipped = False
    ol_counter = 0

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            ol_counter = 0
            i += 1
            continue

        # Gene - Dec 26, 2026: Render Markdown horizontal rules as clean subtle bottom-bordered dividers
        if stripped in ("---", "***", "___"):
            ol_counter = 0
            hr_p = doc.add_paragraph()
            hr_p.paragraph_format.space_before = Pt(4)
            hr_p.paragraph_format.space_after = Pt(6)
            p_bdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="1" w:color="C8E9D7"/></w:pBdr>')
            hr_p._p.get_or_add_pPr().append(p_bdr)
            i += 1
            continue

        # Code or Diagram block
        if stripped.startswith("```"):
            lang = stripped[3:].strip().lower()
            code_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            raw_block = "\n".join(code_lines)

            # Gene - Dec 26, 2026: Render workflow and chart JSON fences as structured myFLO tables in Word instead of raw JSON
            if lang == "workflow":
                wf_spec = parse_workflow_json(raw_block)
                if wf_spec and wf_spec.get("nodes"):
                    wf_title = str(wf_spec.get("title") or "Workflow Steps")
                    wp = doc.add_paragraph()
                    wp.paragraph_format.keep_with_next = True
                    wr = wp.add_run(f"Workflow: {wf_title}")
                    wr.bold = True
                    wr.font.color.rgb = EMERALD
                    nodes = [n for n in wf_spec.get("nodes") or [] if isinstance(n, dict)]
                    edges = [e for e in wf_spec.get("edges") or [] if isinstance(e, dict)]
                    node_labels = {str(n.get("id") or ""): str(n.get("label") or n.get("id") or "") for n in nodes}
                    next_map: dict[str, list[str]] = {}
                    for e in edges:
                        src_id = str(e.get("from") or "")
                        dst_lbl = node_labels.get(str(e.get("to") or ""), str(e.get("to") or ""))
                        elbl = str(e.get("label") or "").strip()
                        next_map.setdefault(src_id, []).append(f"{dst_lbl} ({elbl})" if elbl else dst_lbl)
                    wtbl = doc.add_table(rows=len(nodes) + 1, cols=3)
                    _apply_table_borders(wtbl, color="C8E9D7")
                    for c_i, hdr_txt in enumerate(("Step", "Details", "Next")):
                        cell = wtbl.rows[0].cells[c_i]
                        _shade_cell(cell, "0A8F5C")
                        _set_cell_margins(cell, 60, 60, 90, 90)
                        run = cell.paragraphs[0].add_run(hdr_txt)
                        run.bold = True
                        run.font.size = Pt(9.5)
                        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                    _set_row_cant_split(wtbl.rows[0], is_header=True)
                    for idx_n, n in enumerate(nodes, start=1):
                        row = wtbl.rows[idx_n]
                        _set_row_cant_split(row)
                        vals = [
                            str(n.get("label") or n.get("id") or f"Step {idx_n}"),
                            str(n.get("subtitle") or ""),
                            ", ".join(next_map.get(str(n.get("id") or ""), [])),
                        ]
                        for c_i, val in enumerate(vals):
                            cell = row.cells[c_i]
                            if idx_n % 2 == 0:
                                _shade_cell(cell, "F6FAF8")
                            _set_cell_margins(cell, 60, 60, 90, 90)
                            r = cell.paragraphs[0].add_run(val)
                            r.font.size = Pt(9.5)
                            r.font.color.rgb = DARK_SLATE
                    doc.add_paragraph().paragraph_format.space_after = Pt(4)
                    continue

            if lang == "chart":
                ch_spec = parse_chart_json(raw_block)
                if ch_spec and ch_spec.get("labels"):
                    labels_list = [str(x) for x in ch_spec.get("labels") or []]
                    datasets = [d for d in (ch_spec.get("datasets") or []) if isinstance(d, dict)]
                    if not datasets and isinstance(ch_spec.get("values"), list):
                        datasets = [{"label": str(ch_spec.get("unit") or "Value"), "data": ch_spec.get("values") or []}]
                    if datasets:
                        cp = doc.add_paragraph()
                        cp.paragraph_format.keep_with_next = True
                        cr = cp.add_run(f"Chart: {str(ch_spec.get('title') or 'Data Chart')}")
                        cr.bold = True
                        cr.font.color.rgb = EMERALD
                        ctbl = doc.add_table(rows=len(labels_list) + 1, cols=len(datasets) + 1)
                        _apply_table_borders(ctbl, color="C8E9D7")
                        headers = ["Item"] + [str(ds.get("label") or f"Series {idx_d + 1}") for idx_d, ds in enumerate(datasets)]
                        for c_i, htxt in enumerate(headers):
                            cell = ctbl.rows[0].cells[c_i]
                            _shade_cell(cell, "0A8F5C")
                            _set_cell_margins(cell, 60, 60, 90, 90)
                            r = cell.paragraphs[0].add_run(htxt)
                            r.bold = True
                            r.font.size = Pt(9.5)
                            r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                        _set_row_cant_split(ctbl.rows[0], is_header=True)
                        for r_i, lbl in enumerate(labels_list, start=1):
                            row = ctbl.rows[r_i]
                            _set_row_cant_split(row)
                            vals = [lbl] + [
                                str((ds.get("data") or [])[r_i - 1] if (r_i - 1) < len(ds.get("data") or []) else "")
                                for ds in datasets
                            ]
                            for c_i, val in enumerate(vals):
                                cell = row.cells[c_i]
                                if r_i % 2 == 0:
                                    _shade_cell(cell, "F6FAF8")
                                _set_cell_margins(cell, 60, 60, 90, 90)
                                r = cell.paragraphs[0].add_run(val)
                                r.font.size = Pt(9.5)
                                r.font.color.rgb = DARK_SLATE
                        doc.add_paragraph().paragraph_format.space_after = Pt(4)
                        continue

            tbl = doc.add_table(rows=1, cols=1)
            _apply_table_borders(tbl, color="DCEAE2")
            cell = tbl.rows[0].cells[0]
            _shade_cell(cell, "F3F6F4")
            _set_cell_margins(cell, 90, 90, 140, 140)
            cp = cell.paragraphs[0]
            if lang:
                hdr = cp.add_run(f"[{lang}]\n")
                hdr.bold = True
                hdr.font.size = Pt(8.5)
                hdr.font.color.rgb = MUTED_SLATE
            cr = cp.add_run(raw_block)
            cr.font.name = "Consolas"
            cr.font.size = Pt(9)
            cr.font.color.rgb = DARK_SLATE
            doc.add_paragraph().paragraph_format.space_after = Pt(4)
            continue

        # Heading
        hm = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if hm:
            lvl = len(hm.group(1))
            htext = hm.group(2).strip()
            if lvl == 1 and not first_h1_skipped and htext.lower() == (article.get("title") or "").lower():
                first_h1_skipped = True
                i += 1
                continue
            hp = doc.add_paragraph()
            hp.paragraph_format.space_before = Pt(12 if lvl <= 2 else 8)
            hp.paragraph_format.space_after = Pt(4)
            # Gene - Dec 26, 2026: Keep headings attached to their following paragraph across page breaks
            hp.paragraph_format.keep_with_next = True
            hr = hp.add_run(htext)
            hr.bold = True
            hr.font.size = Pt(15 if lvl <= 2 else 12.5 if lvl == 3 else 11)
            hr.font.color.rgb = EMERALD if lvl <= 2 else DARK_SLATE
            i += 1
            continue

        # Standalone Image
        im = IMG_LINE_RE.match(stripped)
        if im:
            alt_txt, img_url = im.group(1).strip(), im.group(2).strip()
            img_path = _resolve_media_path(img_url)
            if img_path:
                pic_p = doc.add_paragraph()
                pic_p.alignment = 1
                pic_p.paragraph_format.space_before = Pt(6)
                pic_p.paragraph_format.space_after = Pt(2)
                try:
                    with Image.open(img_path) as pil_im:
                        w_px, h_px = pil_im.size
                        # Convert WebP to PNG in memory because python-docx doesn't natively embed WebP
                        buf = io.BytesIO()
                        pil_im.save(buf, format="PNG")
                        buf.seek(0)
                    # Gene - Dec 26, 2026: Clamp both width and height so tall mobile screenshots never overflow Word pages
                    max_w_in = 6.1
                    max_h_in = 7.2
                    est_w_in = min(max_w_in, max(1.5, w_px / 96.0))
                    if h_px > 0 and w_px > 0:
                        est_h_in = est_w_in * (h_px / float(w_px))
                        if est_h_in > max_h_in:
                            est_w_in = max(1.0, max_h_in * (w_px / float(h_px)))
                    pic_p.add_run().add_picture(buf, width=Inches(est_w_in))
                    if alt_txt:
                        cap_p = doc.add_paragraph()
                        cap_p.alignment = 1
                        cap_p.paragraph_format.space_after = Pt(8)
                        cr = cap_p.add_run(alt_txt)
                        cr.italic = True
                        cr.font.size = Pt(9)
                        cr.font.color.rgb = MUTED_SLATE
                except Exception:
                    pass
            i += 1
            continue

        # Callout / Blockquote
        if stripped.startswith(">"):
            bq_lines: list[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                part = lines[i].strip()[1:].lstrip()
                bq_lines.append(part)
                i += 1
            kind = "NOTE"
            if bq_lines:
                cm = re.match(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*(.*)$", bq_lines[0], re.IGNORECASE)
                if cm:
                    kind = cm.group(1).upper()
                    rest = cm.group(2).strip()
                    bq_lines = ([rest] if rest else []) + bq_lines[1:]
            fill_hex = "FEF3C7" if kind in ("WARNING", "CAUTION") else "ECF7F1"
            tbl = doc.add_table(rows=1, cols=1)
            _apply_table_borders(tbl, color="F59E0B" if fill_hex == "FEF3C7" else "0A8F5C")
            cell = tbl.rows[0].cells[0]
            _shade_cell(cell, fill_hex)
            _set_cell_margins(cell, 80, 80, 140, 140)
            cp = cell.paragraphs[0]
            kr = cp.add_run(f"{kind}: ")
            kr.bold = True
            kr.font.color.rgb = RGBColor(0x92, 0x40, 0x0E) if fill_hex == "FEF3C7" else EMERALD
            _add_inline_runs(cp, " ".join(bq_lines))
            doc.add_paragraph().paragraph_format.space_after = Pt(4)
            continue

        # GFM Table
        if "|" in stripped and i + 1 < len(lines) and re.match(r"^\|?[\s:\-|]+\|?$", lines[i + 1].strip()):
            raw_tbl_lines: list[str] = []
            while i < len(lines) and "|" in lines[i].strip():
                raw_tbl_lines.append(lines[i].strip())
                i += 1
            parsed_rows: list[list[str]] = []
            for ridx, rline in enumerate(raw_tbl_lines):
                if ridx == 1 and re.match(r"^\|?[\s:\-|]+\|?$", rline):
                    continue
                # Gene - Dec 26, 2026: Preserve escaped pipes inside GFM cells
                cells = _split_gfm_row(rline)
                parsed_rows.append(cells)
            if parsed_rows:
                cols = max(len(r) for r in parsed_rows)
                tbl = doc.add_table(rows=len(parsed_rows), cols=cols)
                _apply_table_borders(tbl, color="C8E9D7")
                for r_i, row_vals in enumerate(parsed_rows):
                    _set_row_cant_split(tbl.rows[r_i], is_header=(r_i == 0))
                    for c_i in range(cols):
                        val = row_vals[c_i] if c_i < len(row_vals) else ""
                        cell = tbl.rows[r_i].cells[c_i]
                        _set_cell_margins(cell, 60, 60, 90, 90)
                        p = cell.paragraphs[0]
                        if r_i == 0:
                            _shade_cell(cell, "0A8F5C")
                            run = p.add_run(val)
                            run.bold = True
                            run.font.size = Pt(9.5)
                            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                        else:
                            if r_i % 2 == 0:
                                _shade_cell(cell, "F6FAF8")
                            _add_inline_runs(p, val)
                doc.add_paragraph().paragraph_format.space_after = Pt(4)
            continue

        # Lists (including GitHub task checklists)
        task_m = re.match(r"^[-*]\s+\[( |x|X)\]\s+(.*)$", stripped)
        if task_m:
            ol_counter = 0
            checked = task_m.group(1).lower() == "x"
            tp = doc.add_paragraph()
            tp.paragraph_format.left_indent = Inches(0.28)
            tp.paragraph_format.first_line_indent = Inches(-0.18)
            tp.paragraph_format.space_after = Pt(3)
            box_run = tp.add_run("☑ " if checked else "☐ ")
            box_run.font.color.rgb = EMERALD if checked else MUTED_SLATE
            _add_inline_runs(tp, task_m.group(2))
            i += 1
            continue
        if re.match(r"^[-*]\s+", stripped):
            ol_counter = 0
            text_item = re.sub(r"^[-*]\s+", "", stripped)
            _add_list_paragraph(doc, text_item, ordered=False, index=0)
            i += 1
            continue
        if re.match(r"^\d+[.)]\s+", stripped):
            ol_counter += 1
            text_item = re.sub(r"^\d+[.)]\s+", "", stripped)
            _add_list_paragraph(doc, text_item, ordered=True, index=ol_counter)
            i += 1
            continue

        ol_counter = 0

        # Standard Paragraph
        pp = doc.add_paragraph()
        pp.paragraph_format.space_after = Pt(6)
        _add_inline_runs(pp, stripped)
        i += 1

    out_buf = io.BytesIO()
    doc.save(out_buf)
    return out_buf.getvalue()
