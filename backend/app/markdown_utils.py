# Gene - Dec 12, 2026: Markdown rendering, TOC extraction, callout blocks, and HTML sanitization
import json
import re
from typing import Any
import bleach
import markdown as md_lib
from bs4 import BeautifulSoup

# Gene - Dec 12, 2026: Allowed HTML tags and attributes for safe knowledge base rendering
# Gene - Dec 26, 2026: Remove raw <input> and arbitrary id from bleach whitelist (TOC heading IDs and disabled task checkboxes are injected post-sanitization)
ALLOWED_TAGS = [
    "h1", "h2", "h3", "h4", "h5", "h6",
    "p", "br", "hr", "blockquote", "pre", "code",
    "ul", "ol", "li", "dl", "dt", "dd",
    "strong", "b", "em", "i", "u", "s", "del", "mark", "sup", "sub", "kbd",
    "a", "img", "figure", "figcaption",
    "table", "thead", "tbody", "tfoot", "tr", "th", "td",
    "div", "span", "details", "summary", "label",
]

ALLOWED_ATTRIBUTES = {
    "*": ["class"],
    "a": ["href", "title", "target", "rel"],
    "img": ["src", "alt", "title", "loading", "width", "height"],
    "td": ["colspan", "rowspan", "align"],
    "th": ["colspan", "rowspan", "align"],
    "div": ["data-callout"],
    "pre": ["data-lang"],
    "ul": ["data-type"],
    "li": ["data-type", "data-checked"],
}

CALLOUT_RE = re.compile(
    r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]\s*(.*)$",
    re.IGNORECASE,
)
# Gene - Dec, 17, 2026: Fenced diagram blocks rendered on the client and indexed for search
DIAGRAM_FENCE_LANGS = ("mermaid", "workflow", "chart")


def slugify(text: str) -> str:
    """Create a URL/anchor-safe slug from text."""
    s = text.lower().strip()
    s = re.sub(r"[^a-z0-9\s-]", "", s)
    s = re.sub(r"[\s_-]+", "-", s)
    return s.strip("-") or "section"


def _preprocess_mermaid_and_callouts(md_text: str) -> str:
    """Normalize fenced mermaid blocks and GitHub-style callout blockquotes."""
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    in_fence = False
    fence_lang = ""

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            if not in_fence:
                in_fence = True
                fence_lang = stripped[3:].strip().lower()
                # Gene - Dec, 17, 2026: Handle workflow and chart diagram fences alongside mermaid
                # if fence_lang == "mermaid":
                #     out.append('<pre class="mermaid">')
                if fence_lang in DIAGRAM_FENCE_LANGS:
                    out.append(f'<pre class="{fence_lang}">')
                    i += 1
                    continue
            else:
                in_fence = False
                # if fence_lang == "mermaid":
                if fence_lang in DIAGRAM_FENCE_LANGS:
                    out.append("</pre>")
                    fence_lang = ""
                    i += 1
                    continue
                fence_lang = ""
            out.append(line)
            i += 1
            continue

        if in_fence:
            # if fence_lang == "mermaid":
            if fence_lang in DIAGRAM_FENCE_LANGS:
                # Gene - Dec 12, 2026: Escape HTML brackets inside mermaid diagram source
                safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                out.append(safe)
            else:
                out.append(line)
            i += 1
            continue

        # Gene - Dec 12, 2026: Group consecutive blockquote lines to convert [!NOTE]/[TIP]/[WARNING]/[IMPORTANT]
        if line.lstrip().startswith(">"):
            bq_lines: list[str] = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                content = lines[i].lstrip()[1:]
                if content.startswith(" "):
                    content = content[1:]
                bq_lines.append(content)
                i += 1

            first_match = CALLOUT_RE.match(bq_lines[0].strip()) if bq_lines else None
            if first_match:
                kind = first_match.group(1).lower()
                if kind == "caution":
                    kind = "warning"
                first_rest = first_match.group(2).strip()
                body_lines = ([first_rest] if first_rest else []) + bq_lines[1:]
                inner_md = "\n".join(body_lines).strip()
                inner_html = md_lib.markdown(
                    inner_md,
                    extensions=["tables", "fenced_code", "nl2br"],
                )
                # Gene - Dec 26, 2026: Collapse raw newlines inside pre-rendered callout HTML so outer nl2br pass does not inject spurious <br> tags
                inner_html = re.sub(r">\s*\n\s*<", "><", inner_html).replace("\n", " ")
                label = kind.capitalize()
                out.append(
                    f'<div class="myflo-callout myflo-callout-{kind}" data-callout="{kind}">'
                    f'<div class="myflo-callout-title">{label}</div>'
                    f'<div class="myflo-callout-body">{inner_html}</div>'
                    f"</div>"
                )
            else:
                for bl in bq_lines:
                    out.append(f"> {bl}")
            continue

        out.append(line)
        i += 1

    return "\n".join(out)


# Gene - Dec, 17, 2026: Extract readable titles and node/edge labels from workflow/chart JSON for FTS5
def _extract_diagram_search_text(kind: str, raw_text: str) -> str:
    """Pull readable labels out of workflow or chart JSON so FTS skips raw JSON keys."""
    try:
        data = json.loads(raw_text or "")
    except Exception:
        return ""
    if not isinstance(data, dict):
        return ""
    parts: list[str] = []
    if data.get("title"):
        parts.append(str(data["title"]).strip())
    if kind == "workflow":
        for node in data.get("nodes") or []:
            if isinstance(node, dict):
                if node.get("label"):
                    parts.append(str(node["label"]).strip())
                if node.get("subtitle"):
                    parts.append(str(node["subtitle"]).strip())
        for edge in data.get("edges") or []:
            if isinstance(edge, dict) and edge.get("label"):
                parts.append(str(edge["label"]).strip())
    elif kind == "chart":
        for lbl in data.get("labels") or []:
            s = str(lbl or "").strip()
            if s:
                parts.append(s)
    return " ".join(p for p in parts if p)


def render_markdown_to_html_and_toc(md_text: str) -> tuple[str, list[dict[str, Any]], str]:
    """
    Render Markdown into sanitized HTML, extract heading TOC entries, and return plain text for FTS indexing.
    """
    raw_md = md_text or ""
    preprocessed = _preprocess_mermaid_and_callouts(raw_md)
    raw_html = md_lib.markdown(
        preprocessed,
        extensions=["tables", "fenced_code", "sane_lists", "nl2br"],
    )

    # Gene - Dec 15, 2026: Disallow data: URIs in sanitized HTML links/media
    clean_html = bleach.clean(
        raw_html,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=["http", "https", "mailto"],
        strip=True,
    )

    soup = BeautifulSoup(clean_html, "lxml")
    toc: list[dict[str, Any]] = []
    used_ids: dict[str, int] = {}

    for tag in soup.find_all(["h1", "h2", "h3", "h4"]):
        text = tag.get_text(" ", strip=True)
        if not text:
            continue
        base_id = slugify(text)
        count = used_ids.get(base_id, 0)
        used_ids[base_id] = count + 1
        anchor_id = base_id if count == 0 else f"{base_id}-{count + 1}"
        tag["id"] = anchor_id
        level = int(tag.name[1])
        if level in (2, 3):
            toc.append({"id": anchor_id, "text": text, "level": level})

    # Gene - Dec, 16, 2026: Render GitHub-style - [ ] / - [x] task lists as disabled checkboxes
    # Gene - Dec 26, 2026: Preserve inline bold/code/link children inside loose <p> task items instead of flattening to plain text
    for li in soup.find_all("li"):
        first_node = next((c for c in li.contents if str(c).strip()), None)
        if first_node is None:
            continue
        target_container = first_node if getattr(first_node, "name", None) == "p" else li
        first_text = next(
            (c for c in target_container.contents if isinstance(c, str) and c.strip()),
            None,
        )
        if first_text is None:
            continue
        m_task = re.match(r"^\s*\[( |x|X)\]\s*(.*)$", str(first_text), re.DOTALL)
        if m_task:
            checked = m_task.group(1).lower() == "x"
            rest = m_task.group(2)
            parent_ul = li.find_parent("ul")
            if parent_ul:
                parent_ul["data-type"] = "taskList"
            li["data-type"] = "taskItem"
            li["data-checked"] = "true" if checked else "false"
            cb = soup.new_tag("input", attrs={"type": "checkbox", "disabled": "disabled"})
            if checked:
                cb["checked"] = "checked"
            first_text.replace_with(rest)
            li.insert(0, " ")
            li.insert(0, cb)

    # Gene - Dec 12, 2026: Upgrade standalone image paragraphs to figures with captions
    for img in soup.find_all("img"):
        alt = (img.get("alt") or "").strip()
        img["loading"] = "lazy"
        parent = img.parent
        if parent and parent.name == "p" and len(list(parent.children)) == 1 and alt:
            fig = soup.new_tag("figure", attrs={"class": "myflo-figure"})
            img_copy = soup.new_tag("img", attrs=dict(img.attrs))
            fig.append(img_copy)
            cap = soup.new_tag("figcaption")
            cap.string = alt
            fig.append(cap)
            parent.replace_with(fig)

    # Gene - Dec 12, 2026: Open external links safely in new tab while keeping internal/anchor links same-tab
    for a in soup.find_all("a"):
        href = (a.get("href") or "").strip()
        if href.startswith("http://") or href.startswith("https://"):
            a["target"] = "_blank"
            a["rel"] = "noopener noreferrer"

    body_el = soup.body
    final_html = "".join(str(child) for child in body_el.contents) if body_el else str(soup)
    # Gene - Dec, 17, 2026: Replace raw JSON inside workflow/chart pre tags with readable text before FTS indexing
    for pre in soup.find_all("pre"):
        classes = pre.get("class") or []
        for kind in ("workflow", "chart"):
            if kind in classes:
                pre.string = _extract_diagram_search_text(kind, pre.get_text())
                break
    plain_text = soup.get_text(" ", strip=True)
    return final_html, toc, plain_text


def extract_headings_text(toc: list[dict[str, Any]]) -> str:
    """Join TOC heading strings for weighted FTS indexing."""
    return " ".join(item.get("text", "") for item in toc)


def toc_to_json(toc: list[dict[str, Any]]) -> str:
    return json.dumps(toc, ensure_ascii=False)
