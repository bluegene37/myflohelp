# Gene - Dec 12, 2026: Branded PDF exporter using self-contained print HTML and headless Edge/Chrome
import base64
import html
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any
from ..config import get_settings
# Gene - Dec 26, 2026: Render workflow JSON to inline SVG and chart JSON to HTML tables in static PDF/print output
from .workflow_svg import render_diagrams_for_print_html

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def find_browser_executables() -> list[str]:
    """Return all available Edge/Chrome executables in priority order."""
    # Gene - Dec 15, 2026: Allow fallback across installed browsers if one fails in Session 0
    found: list[str] = []
    seen: set[str] = set()
    for p in EDGE_CANDIDATES:
        if os.path.exists(p) and p.lower() not in seen:
            found.append(p)
            seen.add(p.lower())
    for cmd in ("msedge", "google-chrome", "chromium", "chromium-browser"):
        w = shutil.which(cmd)
        if w and w.lower() not in seen:
            found.append(w)
            seen.add(w.lower())
    return found


def find_browser_executable() -> str | None:
    """Locate Microsoft Edge or Google Chrome executable cleanly across Windows/Linux."""
    browsers = find_browser_executables()
    return browsers[0] if browsers else None


def _file_to_data_uri(path: Path, mime_hint: str = "image/png") -> str:
    raw = path.read_bytes()
    ext = path.suffix.lower().lstrip(".")
    mime = {
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "webp": "image/webp",
        "gif": "image/gif",
        "svg": "image/svg+xml",
    }.get(ext, mime_hint)
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _inline_media_uris(body_html: str) -> str:
    """Replace /media/<file> src references with base64 data URIs for offline headless print."""
    settings = get_settings()

    def _repl(match: re.Match) -> str:
        url = match.group(1)
        if url.startswith("/media/"):
            rel = url[len("/media/") :].lstrip("/")
            candidate = (settings.media_dir / rel).resolve()
            # Gene - Dec, 17, 2026: Use is_relative_to instead of string prefix check
            # if str(candidate).startswith(str(settings.media_dir.resolve())) and candidate.exists():
            if candidate.is_relative_to(settings.media_dir.resolve()) and candidate.exists():
                return f'src="{_file_to_data_uri(candidate)}"'
        return match.group(0)

    return re.sub(r'src="([^"]+)"', _repl, body_html)


# def build_branded_print_html(article: dict[str, Any], autoprint: bool = False) -> str:
# Gene - Dec, 25, 2026: accept configurable support contact values from app_settings for PDF/print footer
def build_branded_print_html(
    article: dict[str, Any],
    autoprint: bool = False,
    support_email: str = "support@myflo.com.au",
    support_phone: str = "02 9146 6210",
) -> str:
    """Build self-contained myFLO-branded print HTML for PDF rendering."""
    settings = get_settings()
    logo_path = settings.assets_dir / "myflo-logo.png"
    logo_uri = _file_to_data_uri(logo_path) if logo_path.exists() else ""

    title = html.escape(article.get("title") or "myFLO Guide")
    summary = html.escape(article.get("summary") or "")
    cat_name = html.escape(article.get("category_name") or "General")
    doc_type = html.escape((article.get("doc_type") or "user_guide").replace("_", " ").title())
    version = html.escape(article.get("version_label") or "1.0")
    audience = html.escape((article.get("audience") or "public").title())
    updated = html.escape((article.get("updated_at") or "")[:10])
    esc_support_email = html.escape((support_email or "support@myflo.com.au").strip())
    esc_support_phone = html.escape((support_phone or "02 9146 6210").strip())
    screen_keys = [html.escape(sk["screen_key"]) for sk in article.get("screen_keys", []) if sk.get("screen_key")]
    # Gene - Dec 26, 2026: Convert workflow/chart pre fences to SVG/tables before inlining media URIs
    body_html = _inline_media_uris(render_diagrams_for_print_html(article.get("content_html") or ""))

    logo_img = f'<img src="{logo_uri}" alt="myFLO" style="height:36px;width:auto;" />' if logo_uri else "<strong>myFLO</strong>"
    screens_pill = f'<span><strong>Screens:</strong> {", ".join(screen_keys)}</span>' if screen_keys else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{title} - myFLO Help Center</title>
<style>
  @page {{ size: A4; margin: 18mm 16mm 18mm 16mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: 'Segoe UI', Inter, Arial, sans-serif;
    color: #10221B;
    line-height: 1.6;
    font-size: 10.5pt;
    margin: 0;
  }}
  .brand-header {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding-bottom: 12px;
    border-bottom: 3px solid #0A8F5C;
    margin-bottom: 18px;
  }}
  .brand-badge {{
    font-size: 9pt;
    font-weight: 700;
    color: #0A8F5C;
    background: #ECF7F1;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid #C5E8D5;
  }}
  h1.doc-title {{
    color: #0A8F5C;
    font-size: 20pt;
    margin: 0 0 6px 0;
    line-height: 1.2;
  }}
  p.doc-summary {{
    color: #4B6359;
    font-size: 11pt;
    margin: 0 0 14px 0;
  }}
  .meta-bar {{
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    background: #F6FAF8;
    border: 1px solid #D9EBE1;
    border-radius: 8px;
    padding: 9px 14px;
    font-size: 9pt;
    color: #354F44;
    margin-bottom: 20px;
  }}
  /* Gene - Dec 26, 2026: Only hide duplicate leading H1 and let multi-page tables split across pages with repeating headers */
  .content h1:first-child {{ display: none; }}
  .content h2 {{
    color: #0A8F5C;
    font-size: 14pt;
    border-bottom: 1px solid #E2EDE7;
    padding-bottom: 4px;
    margin: 20px 0 8px;
    page-break-after: avoid;
  }}
  .content h3 {{
    color: #10221B;
    font-size: 11.5pt;
    margin: 16px 0 6px;
    page-break-after: avoid;
  }}
  .content p {{ margin: 0 0 10px; }}
  .content ul, .content ol {{ margin: 0 0 12px; padding-left: 22px; }}
  .content li {{ margin-bottom: 4px; }}
  .content table {{
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0;
    font-size: 9.5pt;
  }}
  .content thead {{ display: table-header-group; }}
  .content tr {{ break-inside: avoid; page-break-inside: avoid; }}
  .content th {{
    background: #0A8F5C;
    color: #FFFFFF;
    text-align: left;
    padding: 7px 10px;
    border: 1px solid #0A8F5C;
  }}
  .content td {{
    padding: 6px 10px;
    border: 1px solid #DCEAE2;
  }}
  .content tr:nth-child(even) td {{ background: #F8FCFA; }}
  .content figure.myflo-figure {{
    margin: 14px 0;
    text-align: center;
    break-inside: avoid;
  }}
  .content img {{
    max-width: 100%;
    max-height: 460px;
    border: 1px solid #DCEAE2;
    border-radius: 6px;
  }}
  .content figcaption {{
    font-size: 8.8pt;
    color: #4B6359;
    font-style: italic;
    margin-top: 4px;
  }}
  .content pre, .content code {{
    font-family: Consolas, 'Courier New', monospace;
    background: #F2F7F4;
    border-radius: 4px;
  }}
  .content code {{ padding: 1px 5px; font-size: 9pt; color: #077349; }}
  .content pre {{ padding: 10px 12px; border: 1px solid #DCEAE2; overflow-x: auto; font-size: 8.8pt; break-inside: avoid; }}
  .myflo-callout {{
    padding: 10px 14px;
    border-left: 4px solid #0A8F5C;
    background: #ECF7F1;
    border-radius: 0 6px 6px 0;
    margin: 12px 0;
    break-inside: avoid;
  }}
  .myflo-callout-warning {{
    border-left-color: #D97706;
    background: #FEF3C7;
  }}
  .myflo-callout-title {{ font-weight: 700; margin-bottom: 3px; font-size: 9.5pt; color: #077349; }}
  .myflo-callout-warning .myflo-callout-title {{ color: #92400E; }}
  .doc-footer {{
    margin-top: 28px;
    padding-top: 10px;
    border-top: 1px solid #DCEAE2;
    font-size: 8.5pt;
    color: #6B8278;
    display: flex;
    justify-content: space-between;
  }}
</style>
</head>
<body>
  <div class="brand-header">
    {logo_img}
    <div class="brand-badge">myFLO Help Center &bull; {doc_type}</div>
  </div>
  <h1 class="doc-title">{title}</h1>
  {f'<p class="doc-summary">{summary}</p>' if summary else ''}
  <div class="meta-bar">
    <span><strong>Category:</strong> {cat_name}</span>
    <span><strong>Version:</strong> v{version}</span>
    <span><strong>Audience:</strong> {audience}</span>
    <span><strong>Updated:</strong> {updated}</span>
    {screens_pill}
  </div>
  <div class="content">{body_html}</div>
  <div class="doc-footer">
    <span>Copyright e-Net Solutions &bull; myFLO</span>
    <!-- <span>Support: support@myflo.com.au &bull; 02 9146 6210</span> -->
    <span>Support: {esc_support_email} &bull; {esc_support_phone}</span>
  </div>
  {('<script>window.addEventListener("load",function(){setTimeout(function(){window.print();},250);});</script>' if autoprint else '')}
</body>
</html>"""


# def export_article_to_pdf_bytes(article: dict[str, Any]) -> bytes:
# Gene - Dec, 25, 2026: forward configurable support email and phone into PDF HTML footer
def export_article_to_pdf_bytes(
    article: dict[str, Any],
    support_email: str = "support@myflo.com.au",
    support_phone: str = "02 9146 6210",
) -> bytes:
    """Render an article to branded PDF bytes using headless Microsoft Edge/Chrome."""
    browsers = find_browser_executables()
    if not browsers:
        raise RuntimeError(
            "No Chromium/Microsoft Edge executable found on this server for PDF export."
        )

    settings = get_settings()
    html_str = build_branded_print_html(
        article,
        support_email=support_email,
        support_phone=support_phone,
    )
    # Gene - Dec 15, 2026: Use writable app data temp dir and isolated profile env so headless browsers work under SYSTEM Session 0
    base_tmp: str | None = None
    # Gene - Dec, 22, 2026: always use app data temp dir now that Vercel is removed
    # if not settings.is_vercel:
    #     candidate_tmp = settings.data_dir / "_pdf_tmp"
    #     try:
    #         candidate_tmp.mkdir(parents=True, exist_ok=True)
    #         base_tmp = str(candidate_tmp)
    #     except OSError:
    #         base_tmp = None
    candidate_tmp = settings.data_dir / "_pdf_tmp"
    try:
        candidate_tmp.mkdir(parents=True, exist_ok=True)
        base_tmp = str(candidate_tmp)
    except OSError:
        base_tmp = None

    # Gene - Dec 14, 2026: Ignore cleanup errors from Windows Edge CrashpadMetrics locks
    with tempfile.TemporaryDirectory(dir=base_tmp, prefix="myflo_pdf_", ignore_cleanup_errors=True) as tmp_dir:
        tmp_path = Path(tmp_dir)
        html_file = tmp_path / "article.html"
        pdf_file = tmp_path / "article.pdf"
        user_data = tmp_path / "profile"
        local_app_data = tmp_path / "localappdata"
        user_data.mkdir(parents=True, exist_ok=True)
        local_app_data.mkdir(parents=True, exist_ok=True)
        html_file.write_text(html_str, encoding="utf-8")

        env = os.environ.copy()
        env["HOME"] = str(tmp_path)
        env["USERPROFILE"] = str(tmp_path)
        env["LOCALAPPDATA"] = str(local_app_data)
        env["APPDATA"] = str(local_app_data)
        env["TEMP"] = str(tmp_path)
        env["TMP"] = str(tmp_path)

        file_url = html_file.resolve().as_uri()
        last_err = ""
        for browser in browsers:
            flags_variants = [
                [
                    browser,
                    "--headless=new",
                    "--disable-gpu",
                    "--no-sandbox",
                    "--disable-crash-reporter",
                    "--no-first-run",
                    "--disable-extensions",
                    "--no-pdf-header-footer",
                    f"--user-data-dir={user_data}",
                    f"--print-to-pdf={pdf_file}",
                    file_url,
                ],
                [
                    browser,
                    "--headless",
                    "--disable-gpu",
                    "--no-sandbox",
                    "--disable-crash-reporter",
                    "--no-first-run",
                    "--disable-extensions",
                    "--no-pdf-header-footer",
                    f"--user-data-dir={user_data}",
                    f"--print-to-pdf={pdf_file}",
                    file_url,
                ],
            ]

            for cmd in flags_variants:
                proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=45)
                if pdf_file.exists() and pdf_file.stat().st_size > 100:
                    return pdf_file.read_bytes()
                last_err = (proc.stderr or proc.stdout or f"exit={proc.returncode}")[:400]

        raise RuntimeError(f"Headless PDF generation failed: {last_err}")
