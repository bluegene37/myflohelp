# Gene - Dec 26, 2026: Server-side inline SVG and summary renderer for myFLO workflow and chart JSON fences during PDF/DOCX export
from __future__ import annotations

import html
import json
import re
from typing import Any

_ACCENT_STYLES: dict[str, tuple[str, str, str]] = {
    "emerald": ("#ECF7F1", "#0A8F5C", "#055C3A"),
    "blue": ("#EFF6FF", "#2563EB", "#1E40AF"),
    "amber": ("#FFFBEB", "#D97706", "#92400E"),
    "purple": ("#F5F3FF", "#7C3AED", "#5B21B6"),
    "rose": ("#FFF1F2", "#E11D48", "#9F1239"),
    "slate": ("#F8FAFC", "#475569", "#1E293B"),
    "teal": ("#F0FDFA", "#0D9488", "#115E59"),
}


def parse_workflow_json(raw: str) -> dict[str, Any] | None:
    try:
        data = json.loads(raw or "")
    except Exception:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
        return None
    return data


def parse_chart_json(raw: str) -> dict[str, Any] | None:
    try:
        data = json.loads(raw or "")
    except Exception:
        return None
    if not isinstance(data, dict) or not isinstance(data.get("labels"), list):
        return None
    return data


def render_workflow_svg(spec: dict[str, Any]) -> str:
    """Render a myFLO workflow JSON spec into clean self-contained inline SVG for print/PDF export."""
    raw_nodes = [n for n in (spec.get("nodes") or []) if isinstance(n, dict)]
    raw_edges = [e for e in (spec.get("edges") or []) if isinstance(e, dict)]
    if not raw_nodes:
        return ""

    direction = str(spec.get("direction") or "TB").upper()
    node_w = 188
    node_h = 62
    pad = 24
    positioned: dict[str, dict[str, Any]] = {}

    for idx, n in enumerate(raw_nodes):
        nid = str(n.get("id") or f"n{idx + 1}")
        has_xy = isinstance(n.get("x"), (int, float)) and isinstance(n.get("y"), (int, float))
        if has_xy:
            x = float(n["x"])
            y = float(n["y"])
        elif direction == "LR":
            x = pad + idx * (node_w + 56)
            y = pad + 20
        else:
            x = pad + 40
            y = pad + idx * (node_h + 44)
        w = float(n.get("w") or n.get("width") or node_w)
        h = float(n.get("h") or n.get("height") or node_h)
        color_key = str(n.get("color") or n.get("theme") or "emerald").lower()
        positioned[nid] = {
            "id": nid,
            "x": x,
            "y": y,
            "w": max(110.0, min(320.0, w)),
            "h": max(44.0, min(140.0, h)),
            "label": str(n.get("label") or nid).strip()[:70],
            "subtitle": str(n.get("subtitle") or "").strip()[:80],
            "shape": str(n.get("shape") or "rounded").lower(),
            "color": color_key,
        }

    min_x = min(p["x"] for p in positioned.values())
    min_y = min(p["y"] for p in positioned.values())
    max_x = max(p["x"] + p["w"] for p in positioned.values())
    max_y = max(p["y"] + p["h"] for p in positioned.values())

    ox = pad - min_x
    oy = pad - min_y
    vb_w = max(320.0, (max_x - min_x) + pad * 2)
    vb_h = max(120.0, (max_y - min_y) + pad * 2)
    title = html.escape(str(spec.get("title") or "Workflow Diagram").strip())

    edge_parts: list[str] = []
    for e in raw_edges:
        src = positioned.get(str(e.get("from") or ""))
        dst = positioned.get(str(e.get("to") or ""))
        if not src or not dst:
            continue
        sx, sy = src["x"] + ox + src["w"] / 2.0, src["y"] + oy + src["h"] / 2.0
        dx, dy = dst["x"] + ox + dst["w"] / 2.0, dst["y"] + oy + dst["h"] / 2.0
        if abs(dx - sx) >= abs(dy - sy):
            x1 = (src["x"] + ox + src["w"]) if dx >= sx else (src["x"] + ox)
            y1 = sy
            x2 = (dst["x"] + ox) if dx >= sx else (dst["x"] + ox + dst["w"])
            y2 = dy
            mx = (x1 + x2) / 2.0
            d_path = f"M {x1:.1f} {y1:.1f} C {mx:.1f} {y1:.1f}, {mx:.1f} {y2:.1f}, {x2:.1f} {y2:.1f}"
            lx, ly = mx, (y1 + y2) / 2.0 - 6.0
        else:
            x1 = sx
            y1 = (src["y"] + oy + src["h"]) if dy >= sy else (src["y"] + oy)
            x2 = dx
            y2 = (dst["y"] + oy) if dy >= sy else (dst["y"] + oy + dst["h"])
            my = (y1 + y2) / 2.0
            d_path = f"M {x1:.1f} {y1:.1f} C {x1:.1f} {my:.1f}, {x2:.1f} {my:.1f}, {x2:.1f} {y2:.1f}"
            lx, ly = (x1 + x2) / 2.0, my - 4.0

        dashed = ' stroke-dasharray="5 4"' if str(e.get("style") or "").lower() == "dashed" else ""
        edge_parts.append(
            f'<path d="{d_path}" fill="none" stroke="#0A8F5C" stroke-width="1.8"{dashed} marker-end="url(#myflo-wf-arrow)" />'
        )
        elbl = str(e.get("label") or "").strip()[:40]
        if elbl:
            esc = html.escape(elbl)
            pw = max(36.0, len(elbl) * 5.8 + 12.0)
            edge_parts.append(
                f'<rect x="{lx - pw / 2.0:.1f}" y="{ly - 9.0:.1f}" width="{pw:.1f}" height="16" rx="8" fill="#FFFFFF" stroke="#C8E9D7" stroke-width="1" />'
                f'<text x="{lx:.1f}" y="{ly + 2.5:.1f}" text-anchor="middle" font-size="9.5" font-weight="600" fill="#077349">{esc}</text>'
            )

    node_parts: list[str] = []
    for p in positioned.values():
        x = p["x"] + ox
        y = p["y"] + oy
        w = p["w"]
        h = p["h"]
        fill, stroke, ink = _ACCENT_STYLES.get(p["color"], _ACCENT_STYLES["emerald"])
        rx = "22" if p["shape"] == "pill" else "10"
        if p["shape"] == "diamond":
            cx, cy = x + w / 2.0, y + h / 2.0
            pts = f"{cx:.1f},{y:.1f} {x + w:.1f},{cy:.1f} {cx:.1f},{y + h:.1f} {x:.1f},{cy:.1f}"
            shape_el = f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.8" />'
        else:
            shape_el = f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.8" />'
        lbl_esc = html.escape(p["label"])
        sub_esc = html.escape(p["subtitle"])
        cx = x + w / 2.0
        if sub_esc:
            text_el = (
                f'<text x="{cx:.1f}" y="{y + h / 2.0 - 4.0:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="{ink}">{lbl_esc}</text>'
                f'<text x="{cx:.1f}" y="{y + h / 2.0 + 12.0:.1f}" text-anchor="middle" font-size="9.2" fill="#4B6359">{sub_esc}</text>'
            )
        else:
            text_el = f'<text x="{cx:.1f}" y="{y + h / 2.0 + 4.0:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="{ink}">{lbl_esc}</text>'
        node_parts.append(shape_el + text_el)

    svg = (
        f'<figure class="myflo-figure" style="text-align:left;padding:10px 12px;">'
        f'<div style="font-size:9pt;font-weight:700;color:#077349;margin-bottom:6px;">Workflow: {title}</div>'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb_w:.1f} {vb_h:.1f}" '
        f'style="width:100%;max-height:460px;height:auto;display:block;background:#FFFFFF;border:1px solid #DCEAE2;border-radius:8px;">'
        f'<defs><marker id="myflo-wf-arrow" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">'
        f'<path d="M 0 1 L 10 5 L 0 9 z" fill="#0A8F5C" /></marker></defs>'
        + "".join(edge_parts)
        + "".join(node_parts)
        + "</svg></figure>"
    )
    return svg


def render_chart_html_table(spec: dict[str, Any]) -> str:
    """Render a myFLO chart JSON spec as a crisp branded HTML data table for static print/PDF export."""
    title = html.escape(str(spec.get("title") or "Data Chart").strip())
    labels = [str(x) for x in (spec.get("labels") or [])]
    datasets = [d for d in (spec.get("datasets") or []) if isinstance(d, dict)]
    if not datasets and isinstance(spec.get("values"), list):
        datasets = [{"label": str(spec.get("unit") or "Value"), "data": spec.get("values") or []}]
    if not labels or not datasets:
        return ""

    hdr_cells = "".join(f"<th>{html.escape(str(ds.get('label') or f'Series {i + 1}'))}</th>" for i, ds in enumerate(datasets))
    body_rows: list[str] = []
    for idx, lbl in enumerate(labels):
        vals = "".join(
            f"<td>{html.escape(str((ds.get('data') or [])[idx] if idx < len(ds.get('data') or []) else ''))}</td>"
            for ds in datasets
        )
        body_rows.append(f"<tr><td><strong>{html.escape(lbl)}</strong></td>{vals}</tr>")

    return (
        f'<div class="myflo-chart-export" style="margin:14px 0;break-inside:avoid;">'
        f'<div style="font-size:9.5pt;font-weight:700;color:#077349;margin-bottom:4px;">Chart: {title}</div>'
        f'<table><thead><tr><th>Item</th>{hdr_cells}</tr></thead><tbody>{"".join(body_rows)}</tbody></table>'
        f"</div>"
    )


_PRE_DIAGRAM_RE = re.compile(r'<pre\s+class="(workflow|chart)">([\s\S]*?)</pre>', re.IGNORECASE)


def render_diagrams_for_print_html(body_html: str) -> str:
    """Replace raw JSON workflow/chart <pre> blocks in print HTML with rendered SVGs and tables."""
    def _repl(match: re.Match) -> str:
        kind = match.group(1).lower()
        raw = html.unescape(match.group(2) or "")
        if kind == "workflow":
            spec = parse_workflow_json(raw)
            if spec:
                svg = render_workflow_svg(spec)
                if svg:
                    return svg
        elif kind == "chart":
            spec = parse_chart_json(raw)
            if spec:
                tbl = render_chart_html_table(spec)
                if tbl:
                    return tbl
        return match.group(0)

    return _PRE_DIAGRAM_RE.sub(_repl, body_html or "")
