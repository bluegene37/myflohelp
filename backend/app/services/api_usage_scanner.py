# Gene - Dec 30, 2026: Cross-codebase "Where Used" scanner for myFLO API Reference (Chips HTML/JS, uniPaaS XML, Flutter Offline/Mobile App, and External/Area mapping)
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
from typing import Any
from xml.sax.saxutils import unescape as xml_unescape

from .api_catalog_scanner import _camel_to_words, _clean_text

USAGE_SOURCE_LABELS: dict[str, str] = {
    "unipaas": "uniPaaS Program",
    "chips_html": "Web HTML (Chips)",
    "chips_js": "Web Script (Chips JS)",
    "offline_app": "Offline Mobile App",
    "mobile_app": "Mobile App",
    "external": "External / Utility",
}

# Directories in Chips that never contain production myFLO API callers
_CHIPS_SKIP_DIRS: set[str] = {
    "node_modules",
    ".git",
    ".svn",
    ".agents",
    ".gemini",
    ".superpowers",
    ".vscode",
    "venv",
    "graphify-out",
    "DrawerJs_1_4_0",
    "DrawerJs_1.8.2",
    "DrawerJs_1.9.0",
    "JavaScriptSpellCheck",
    "DayPilotPro",
    "DBRResources",
    "Dictionaries",
    "docs",
    "docsZIP",
    "images",
    "imagesZIP",
    "EmailImages",
    "fonts",
    "OfflineResources",
    "mgerror",
    "scratch",
    "test",
    "APDF",
    "CDN",
    "clippy.js",
    "exportdatatable",
    "fullcalendar-2.1.1",
    "hover",
    "jQueryFileUpload",
    "jqueryforcalendar",
    "jqueryforganttchart",
    "Signature",
    "SYSSignature",
    "SaveSignatureImage",
    "RTF2HTML",
    "WebcamJavaScript",
    "iOSUpload",
    "ImageWorkBench",
    "player",
    "Reports",
    "fellowshiptech-slablet-45298a1",
    "aspnet_client",
    "credentials",
    "_notes",
    "vendor",
    "vue",
    "AdminScripts",
}

# Skip third-party vendor scripts and developer scratch/backup files in Chips
_CHIPS_SKIP_FILE_PREFIXES = (
    "jquery",
    "bootstrap",
    "datatables",
    "fabric",
    "apexcharts",
    "fullcalendar",
    "gmap3",
    "summernote",
    "pdfmake",
    "vfs_fonts",
    "jszip",
    "d3",
    "testfile",
    "testcustomer",
    "rueltest",
)

# Large shared scripts in Chips where we match enclosing JS function calls instead of attaching every HTML that loads the script
_CHIPS_GLOBAL_SCRIPTS = {
    "myflo_api_1.0.js",
    "myflo_api_2.0.js",
    "dashboardmain2.js",
    "mob-global.js",
    "global.js",
    "globallite.js",
    "myflolite.js",
    "apidashboardlevelv4.js",
    "apipmjobsystems.js",
}

# Extra safety scrub tokens to keep repo seed free of customer names or internal hostnames
_EXTRA_BANNED_RE = re.compile(
    r"(?:192\.168\.\d+\.\d+|enets\.local|myflots\w*|myflofs\w*|myfloprod\w*|myfloweb\w*|waterbrothers|argaerh|d3v1gene|svc_webapi)",
    re.IGNORECASE,
)

# Friendly product area titles for well-known Chips templates and JS modules
_CHIPS_AREA_OVERRIDES: dict[str, str] = {
    "scripts/job-scheduler-v2/": "Web Portal: Job Scheduler v2",
    "scripts/dashboard-studio/": "Web Portal: Dashboard Studio",
    "scripts/print-studio/": "Web Portal: Print Template Studio",
    "scripts/stripe/": "Web Portal: Stripe Payments",
    "webjobschedulerv2.html": "Web Portal: Job Scheduler v2",
    "webjobschedulerv2preview.html": "Web Portal: Job Scheduler v2",
    "webadmindashboardbuilder.html": "Web Portal: Dashboard Studio",
    "webadmindashboardbuilderpreview.html": "Web Portal: Dashboard Studio",
    "webadmindashboardviewer.html": "Web Portal: Dashboard Studio",
    "webadmindashboardviewerpreview.html": "Web Portal: Dashboard Studio",
    "webprinttemplatestudio.html": "Web Portal: Print Template Studio",
    "webprinttemplatestudiopreview.html": "Web Portal: Print Template Studio",
    "stripepaymentfrommyflo.html": "Web Portal: Stripe Payments",
    "mob-payment-jquery.html": "Mobile Web: Stripe Payments",
    "stripeonboarding.html": "Web Portal: Stripe Onboarding",
    "strippaymentcomplete.html": "Web Portal: Stripe Payments",
    "customeraddcard.html": "Web Portal: Customer Saved Cards",
    "viewjobdetailslight.html": "Web Portal: Job Details (Light)",
    "viewjobs-jquery.html": "Web Portal: Jobs List",
    "viewcustomers.html": "Web Portal: Customers",
    "viewsuppliers.html": "Web Portal: Suppliers",
    "viewenquiries.html": "Web Portal: Enquiries",
    "viewpayments.html": "Web Portal: Payments",
    "viewdashboard2.html": "Web Portal: Dashboards",
    "dashboardmainfull.html": "Web Portal: Main Dashboard",
    "apidashboardlevelv4.html": "Web Portal: Dashboard Drilldown",
    "pageheader-html5.html": "Web Portal: Navigation & Global Header",
    "programmaintdetail.html": "Web Portal: Preventive Maintenance",
    "chargeitems.html": "Web Portal: Charge Items",
    "webdetailedgroupitems.html": "Web Portal: Charge Master",
    "reschedulerequests.html": "Web Portal: Reschedule Requests",
    "websetuptrackers.html": "Web Portal: GPS Trackers",
    "websystemsbytype.html": "Web Portal: Systems",
    "weborderimportlog.html": "Web Portal: Order Import Log",
    "globalsearchcallin.html": "Web Portal: Global Search",
    "viewworkrequest-jquery.html": "Mobile Web: Work Requests",
    "sysreportinformationquestions-jquery.html": "Mobile Web: Reports & Weather",
    "webexampollrptaddedit.html": "Web Portal: Report Templates",
    "addeditquoteterms.html": "Web Portal: Quote Terms",
    "webautobatchhistory.html": "Web Portal: Auto Batch History",
    "scripts/dashboardmain2.js": "Web Portal: Main Dashboard",
    "scripts/myflo_api_1.0.js": "Web Portal: Shared API Client (v1)",
    "scripts/myflo_api_2.0.js": "Web Portal: Auth & Token Refresh",
    "scripts/mob-global.js": "Mobile Web: Shared Client",
    "scripts/apidashboardlevelv4.js": "Web Portal: Dashboard Drilldown",
    "scripts/apipmjobsystems.js": "Web Portal: Preventive Maintenance",
}

# Friendly Mobile / Offline App area mapping by Dart path prefix or filename keyword
_FLUTTER_AREA_RULES: list[tuple[str, str, str]] = [
    # (substring in rel path, source_type, area label)
    ("offline_sync_client", "offline_app", "Offline Mobile App: Job Bundles & Delta Sync"),
    ("offline_sync_coordinator", "offline_app", "Offline Mobile App: Job Bundles & Delta Sync"),
    ("legacy_offline_sync_bridge", "offline_app", "Offline Mobile App: Real-Time & Sync Bridge"),
    ("connectivity_service", "mobile_app", "Mobile App: Connectivity & SignalR Sync"),
    ("storage_service", "mobile_app", "Mobile App: Local Storage & Sync"),
    ("legacy_jobs_gateway", "offline_app", "Offline Mobile App: Job Lifecycle & Reschedule"),
    ("legacy_job_extras_gateway", "offline_app", "Offline Mobile App: Job Checklist, Quotes & POs"),
    ("legacy_parts_gateway", "offline_app", "Offline Mobile App: Parts & Picking List"),
    ("legacy_timesheets_gateway", "offline_app", "Offline Mobile App: Timesheets"),
    ("legacy_forms_gateway", "offline_app", "Offline Mobile App: Leave & Work Requests"),
    ("legacy_qualifications_gateway", "offline_app", "Offline Mobile App: Inductions & Qualifications"),
    ("legacy_notes_gateway", "offline_app", "Offline Mobile App: Job Notes"),
    ("legacy_webview_fallback_gateway", "offline_app", "Offline Mobile App: Payment Webview Fallback"),
    ("defect_rest_write_queue", "offline_app", "Offline Mobile App: Defects Outbox"),
    ("read_unipaas_notice", "offline_app", "Offline Mobile App: System Notices"),
    ("perform_clock_off", "offline_app", "Offline Mobile App: Job Clock-Off"),
    ("perform_clock_on", "offline_app", "Offline Mobile App: Job Clock-On & SWMS"),
    ("complete_job_use_case", "offline_app", "Offline Mobile App: Job Completion"),
    ("accept_job_use_case", "offline_app", "Offline Mobile App: Job Acceptance"),
    ("mark_jobs_offline", "offline_app", "Offline Mobile App: Offline Job Switch"),
    ("send_main_report_question_line", "offline_app", "Offline Mobile App: Report Answers"),
    ("complete_report_use_case", "offline_app", "Offline Mobile App: Report Completion"),
    ("subreport", "offline_app", "Offline Mobile App: Subreports"),
    ("charge_items/", "offline_app", "Offline Mobile App: Charge Items"),
    ("messages_repository", "offline_app", "Offline Mobile App: Messages & Notes"),
    ("google_sso_login", "mobile_app", "Mobile App: Google SSO Login"),
    ("auth_paths", "mobile_app", "Mobile App: Authentication & Session"),
    ("auth_api", "mobile_app", "Mobile App: Authentication & Session"),
    ("auth_service", "mobile_app", "Mobile App: Authentication & Session"),
    ("auth_remote_datasource", "mobile_app", "Mobile App: Authentication & Session"),
    ("gps_paths", "mobile_app", "Mobile App: GPS & Location Tracking"),
    ("maps_api", "mobile_app", "Mobile App: GPS & Maps"),
    ("location_api", "mobile_app", "Mobile App: Locations & Maps"),
    ("log_api_paths", "mobile_app", "Mobile App: Diagnostics & API Logging"),
    ("api_request_log", "mobile_app", "Mobile App: Diagnostics & API Logging"),
    ("stripe_api", "mobile_app", "Mobile App: Stripe Tap to Pay"),
    ("report_api", "mobile_app", "Mobile App: Reports & Poll Questions"),
    ("report_paths", "mobile_app", "Mobile App: Reports & Poll Questions"),
    ("report_remote_datasource", "mobile_app", "Mobile App: Reports & Poll Questions"),
    ("report_image_remote_datasource", "mobile_app", "Mobile App: Report Images & Signatures"),
    ("session_report", "mobile_app", "Mobile App: Session Reports"),
    ("system_api", "mobile_app", "Mobile App: Site & Job Systems"),
    ("system_paths", "mobile_app", "Mobile App: Site & Job Systems"),
    ("system_remote_datasource", "mobile_app", "Mobile App: Site & Job Systems"),
    ("master_data_api", "mobile_app", "Mobile App: Master Data & Poll Questions"),
    ("master_data_paths", "mobile_app", "Mobile App: Master Data & Poll Questions"),
    ("master_data_remote_datasource", "mobile_app", "Mobile App: Master Data & Poll Questions"),
    ("item_api", "mobile_app", "Mobile App: Stock & Inventory"),
    ("preventive_api", "mobile_app", "Mobile App: Preventive Maintenance"),
    ("voice_command_api", "mobile_app", "Mobile App: Voice Commands"),
    ("clock_api", "mobile_app", "Mobile App: Job Clock-On/Off"),
    ("defect_remote_datasource", "mobile_app", "Mobile App: Job Defects"),
    ("job_site_image", "mobile_app", "Mobile App: Job Site Images"),
    ("job_paths", "mobile_app", "Mobile App: Jobs & Field Operations"),
    ("job_api", "mobile_app", "Mobile App: Jobs & Field Operations"),
    ("job_remote_datasource", "mobile_app", "Mobile App: Jobs & Field Operations"),
    ("online_api", "mobile_app", "Mobile App: Core Sync & API Client"),
    ("api_services", "mobile_app", "Mobile App: Images & Clock-On/Off"),
    ("signalr", "mobile_app", "Mobile App: Real-Time SignalR Sync"),
    ("stream_api", "mobile_app", "Mobile App: Real-Time Sync"),
]


def _sanitize_usage_text(text: str) -> str:
    cleaned = _clean_text(text)
    if not cleaned:
        return ""
    if _EXTRA_BANNED_RE.search(cleaned):
        cleaned = _EXTRA_BANNED_RE.sub("[internal]", cleaned)
    return cleaned


def _is_unused_or_scratch_program(name: str) -> bool:
    """Skip NU, BU, Backup, Not Used, and developer scratch test programs in uniPaaS."""
    if not name:
        return True
    low = name.lower()
    if re.search(r"\b(?:backup|not\s+used)\b", low):
        return True
    if re.search(r"(?:^|[\s\-_(])(?:nu|bu)(?:$|[\s\-_).0-9])", low):
        return True
    if re.search(r"[a-z0-9](?:NU|BU)(?:$|[0-9]{2,}|[A-Z]{2}$)", name):
        return True
    if re.match(r"^NU[A-Z]", name):
        return True
    # Skip personal test / conversion scratch programs
    if re.search(
        r"(?:testprogram|progfortesting|jhun\s*test|kristeltest|rueltest|komaltest|sendrequest_test|post_test|run conversion routine)",
        low,
    ):
        return True
    return False


def _is_scratch_chips_file(rel_posix: str) -> bool:
    low = rel_posix.lower()
    base = os.path.basename(low)
    if ".min." in base:
        return True
    if base.startswith(_CHIPS_SKIP_FILE_PREFIXES):
        return True
    if re.search(r"(?:old|backup|_bu|-bu|\bbu\b)\.js$", base):
        return True
    if re.search(r"(?:_old|-old|old|_bu|-bu|backup|testfile|manualtest)\.html?$", base):
        return True
    if _EXTRA_BANNED_RE.search(low):
        return True
    return False


def _chips_area_label(rel_posix: str) -> str:
    low = rel_posix.lower()
    if low in _CHIPS_AREA_OVERRIDES:
        return _CHIPS_AREA_OVERRIDES[low]
    for prefix, label in _CHIPS_AREA_OVERRIDES.items():
        if prefix.endswith("/") and low.startswith(prefix):
            return label
    stem = Path(rel_posix).stem
    stem = re.sub(r"-(?:jquery|html5)$", "", stem, flags=re.IGNORECASE)
    prefix = "Mobile Web" if stem.lower().startswith("mob") else "Web Portal"
    stem = re.sub(r"^(?:web|mob)[-_]?", "", stem, flags=re.IGNORECASE) or stem
    readable = _camel_to_words(stem)
    return _sanitize_usage_text(f"{prefix}: {readable}")


def _flutter_area_info(rel_posix: str, endpoint_group: str) -> tuple[str, str]:
    low = rel_posix.lower()
    for token, src_type, area in _FLUTTER_AREA_RULES:
        if token in low:
            final_type = "offline_app" if endpoint_group == "v2-offline" else src_type
            return final_type, area
    if endpoint_group == "v2-offline" or "/offline" in low or "legacy_bridge/" in low or "core/sync/" in low:
        stem = _camel_to_words(Path(rel_posix).stem.replace("_use_case", "").replace("_gateway", "")).title()
        return "offline_app", _sanitize_usage_text(f"Offline Mobile App: {stem}")
    stem = _camel_to_words(Path(rel_posix).stem.replace("_use_case", "").replace("_datasource", "")).title()
    return "mobile_app", _sanitize_usage_text(f"Mobile App: {stem}")


def _compile_endpoint_matchers(endpoints: list[dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Build fast route-segment index and SignalR matchers for all catalog endpoints."""
    by_key: dict[str, list[dict[str, Any]]] = {}
    signalr_eps: list[dict[str, Any]] = []

    for ep in endpoints:
        route = str(ep.get("route") or "").strip()
        method = str(ep.get("http_method") or "GET").upper()
        if not route:
            continue
        if route == "/sync" or route.startswith("/sync#"):
            signalr_eps.append(ep)
            continue

        no_api = re.sub(r"^/api(?=/|$)", "", route, flags=re.IGNORECASE)
        segs = [s for s in no_api.strip("/").split("/") if s]
        if not segs:
            continue

        static_segs: list[str] = []
        pat_parts: list[str] = []
        for seg in segs:
            if seg.startswith("{") and seg.endswith("}"):
                pat_parts.append(r"[^/?#]+")
            else:
                pat_parts.append(re.escape(seg))
                static_segs.append(seg.lower())

        key = segs[0].lower()
        if key == "v2" and len(segs) > 1:
            key = "v2/" + segs[1].lower()
        exact_re = re.compile(r"(?i)^(?:/?api)?/" + "/".join(pat_parts) + r"$")
        by_key.setdefault(key, []).append(
            {
                "ep": ep,
                "method": method,
                "segs": segs,
                "static_segs": static_segs,
                "exact_re": exact_re,
            }
        )

    return by_key, signalr_eps


def _normalize_candidate_path(raw: str) -> str:
    s = raw.strip().strip("'\"`")
    s = re.sub(r"^https?://[^/]+", "", s, flags=re.IGNORECASE)
    # Strip leading variable interpolation like ${apiUrl}, $apiEndPoint, $root, ${app.apiEndpoint.value}
    s = re.sub(r"^(?:\$\{[^}]+\}|\$[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)+", "", s)
    # Strip query string and fragment
    s = s.split("?", 1)[0].split("#", 1)[0]
    # Replace interior interpolations with placeholder segment token
    s = re.sub(r"\$\{[^}]+\}", "{p}", s)
    s = re.sub(r"\$[A-Za-z_]\w*", "{p}", s)
    s = re.sub(r"//+", "/", s).strip()
    if s.endswith("/") and len(s) > 1:
        s = s[:-1]
    if s and not s.startswith("/"):
        if re.match(r"^(?:api/|v2/)", s, re.IGNORECASE):
            s = "/" + s
    return s


def _match_path_to_endpoints(
    raw_path: str,
    by_key: dict[str, list[dict[str, Any]]],
    hint_method: str = "",
) -> list[dict[str, Any]]:
    norm = _normalize_candidate_path(raw_path)
    if not norm or not norm.startswith("/"):
        return []
    no_api = re.sub(r"^/api(?=/|$)", "", norm, flags=re.IGNORECASE)
    segs = [s for s in no_api.strip("/").split("/") if s]
    if not segs:
        return []

    key = segs[0].lower()
    if key == "v2" and len(segs) > 1:
        key = "v2/" + segs[1].lower()
    cands = by_key.get(key)
    if not cands:
        return []

    matched = [c for c in cands if len(c["segs"]) == len(segs) and c["exact_re"].match(norm)]
    if not matched:
        return []

    # Prefer routes with more literal static segments over catch-all parameter routes
    max_static = max(len(m["static_segs"]) for m in matched)
    best = [m for m in matched if len(m["static_segs"]) == max_static]

    if hint_method:
        hm = [m for m in best if m["method"] == hint_method.upper()]
        if hm:
            best = hm
    return [m["ep"] for m in best]


_METHOD_HINT_RE = re.compile(
    r"""(?i)\b(?:method\s*[:=]\s*['"](GET|POST|PUT|PATCH|DELETE)['"]|\.(get|post|put|patch|delete)\s*(?:<[^>]+>)?\s*\(|httpMethod\s*[:=]\s*['"](GET|POST|PUT|PATCH|DELETE)['"])"""
)
_STRING_LIT_RE = re.compile(r"""(['"`])([^'"`\n]{3,220})\1""")
_JS_FUNC_RE = re.compile(
    r"""^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(|^\s*(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s+)?(?:function\b|\([^)]*\)\s*=>)|^\s*([A-Za-z_$][\w$]*)\s*:\s*(?:async\s+)?function\s*\("""
)
_DART_MEMBER_RE = re.compile(
    r"""^\s*(?:static\s+)?(?:Future<[^>]+>|Stream<[^>]+>|String|bool|int|void|dynamic|Map<[^>]+>|List<[^>]+>|const\s+String)\s+([A-Za-z_]\w*)\s*(?:\(|=)"""
)


def _collapse_simple_concats(line: str) -> str:
    """Collapse JS/Dart string concatenations like '/v2/job/' + id + '/defect' into '/v2/job/{p}/defect'."""
    out = line
    for _ in range(2):
        out = re.sub(
            r"""(['"`])([^'"`\n]*?/)\1\s*\+\s*[A-Za-z0-9_.()\[\]]+\s*\+\s*(['"`])(/[^'"`\n]*)\3""",
            r"\1\2{p}\4\1",
            out,
        )
    out = re.sub(
        r"""(['"`])((?:/?api)?/[A-Za-z0-9_/\-{}]+/)\1\s*\+\s*[A-Za-z0-9_.()\[\]]+""",
        r"\1\2{p}\1",
        out,
    )
    return out


def _extract_hits_from_lines(
    lines: list[str],
    by_key: dict[str, list[dict[str, Any]]],
    is_dart: bool = False,
) -> list[tuple[dict[str, Any], int, str, str]]:
    """Return list of (endpoint, line_no, enclosing_symbol, matched_snippet)."""
    hits: list[tuple[dict[str, Any], int, str, str]] = []
    seen: set[tuple[str, int]] = set()
    current_symbol = ""
    sym_re = _DART_MEMBER_RE if is_dart else _JS_FUNC_RE

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        if is_dart and stripped.startswith(("import ", "export ", "part ", "//")):
            continue
        if not is_dart and stripped.startswith("//"):
            continue

        sm = sym_re.match(raw_line)
        if sm:
            sym = next((g for g in sm.groups() if g), "")
            if sym and sym not in ("if", "for", "while", "switch", "catch", "return"):
                current_symbol = sym

        if "/" not in raw_line and not (is_dart and "resolveEndpoint" in raw_line):
            continue

        line = _collapse_simple_concats(raw_line)
        # Inspect small multi-line window for HTTP method hint
        ctx_start = max(0, idx - 3)
        ctx_end = min(len(lines), idx + 4)
        ctx = " ".join(lines[ctx_start:ctx_end])
        hm = ""
        mm = _METHOD_HINT_RE.search(ctx)
        if mm:
            hm = next((g for g in mm.groups() if g), "").upper()

        candidates: list[str] = []
        for lm in _STRING_LIT_RE.finditer(line):
            val = lm.group(2).strip()
            if "/" not in val:
                continue
            low_v = val.lower()
            if low_v.startswith(
                (
                    "package:",
                    "dart:",
                    "assets/",
                    "http://www.w3.org",
                    "https://maps.google",
                    "http://maps.google",
                    "/images/",
                    "/css/",
                    "/fonts/",
                    "/uniscripts",
                    "/scripts/",
                )
            ):
                continue
            if low_v.endswith((".js", ".css", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".html", ".htm", ".dart", ".json")):
                continue
            candidates.append(val)

        # Dart-specific helper expansions so dynamic offline paths match 100% accurately
        if is_dart:
            for rm in re.finditer(r"""resolveEndpoint\s*\([^,]+,\s*['"]([^'"]+)['"]\s*\)""", raw_line):
                sub = rm.group(1).strip().lstrip("/")
                if sub:
                    candidates.append(f"/api/v2/offline/{sub}")

            # Expand dynamic job extras segment: $apiRoot/api/v2/offline/jobs/${key.jobId}/$segment
            if "/api/v2/offline/jobs/" in raw_line and "$segment" in raw_line:
                for seg_name in ("checklist", "quotes", "purchase-orders"):
                    candidates.append(f"/api/v2/offline/jobs/{{p}}/{seg_name}")

            # Expand _offlineDefectsBaseUrl(...) helper
            if "_offlineDefectsBaseUrl" in raw_line:
                if "/status" in raw_line:
                    candidates.append("/api/v2/offline/defects/{p}/status")
                elif "/link" in raw_line:
                    candidates.append("/api/v2/offline/defects/{p}/link")
                elif "/$" in raw_line:
                    candidates.append("/api/v2/offline/defects/{p}")

        for cand in candidates:
            eps = _match_path_to_endpoints(cand, by_key, hm)
            for ep in eps:
                key = (ep["slug"], idx)
                if key in seen:
                    continue
                seen.add(key)
                snippet = _normalize_candidate_path(cand)
                if hm:
                    snippet = f"{hm} {snippet}"
                hits.append((ep, idx, current_symbol, snippet[:140]))

    return hits


def _scan_chips_usages(
    chips_dir: Path,
    by_key: dict[str, list[dict[str, Any]]],
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, set[str]]]:
    """Scan Chips HTML/JS files and return (usages_by_slug, html_files_by_slug)."""
    if not chips_dir.is_dir():
        return {}, {}

    chips_files: list[Path] = []
    html_files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(chips_dir):
        dirnames[:] = [d for d in dirnames if d not in _CHIPS_SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in {".html", ".htm", ".js", ".jsx", ".ts", ".tsx", ".vue"}:
                continue
            fp = Path(dirpath) / fn
            rel = fp.relative_to(chips_dir).as_posix()
            if _is_scratch_chips_file(rel):
                continue
            chips_files.append(fp)
            if ext in {".html", ".htm"}:
                html_files.append(fp)

    # Index HTML <script src="..."> includes by normalized relative path suffix (avoids basename collisions like studio-adapter.js)
    script_src_re = re.compile(r"""<script[^>]+src\s*=\s*['"]([^'"]+\.js(?:\?[^'"]*)?)['"]""", re.IGNORECASE)
    js_to_htmls: dict[str, set[str]] = {}
    js_base_to_htmls: dict[str, set[str]] = {}
    html_contents: dict[str, str] = {}

    def _read_html_meta(fp: Path) -> tuple[str, str, list[str]]:
        rel = fp.relative_to(chips_dir).as_posix()
        try:
            if fp.stat().st_size > 2_000_000:
                return rel, "", []
            txt = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return rel, "", []
        srcs: list[str] = []
        for m in script_src_re.finditer(txt):
            clean_src = m.group(1).split("?", 1)[0].replace("\\", "/").strip()
            clean_src = re.sub(r"^(?:https?://[^/]+|\.\.?/|/)+", "", clean_src, flags=re.IGNORECASE).lower()
            if clean_src:
                srcs.append(clean_src)
        return rel, txt, srcs

    with ThreadPoolExecutor(max_workers=8) as ex:
        for rel, txt, srcs in ex.map(_read_html_meta, html_files):
            if txt:
                html_contents[rel] = txt
            for js_norm in srcs:
                js_to_htmls.setdefault(js_norm, set()).add(rel)
                js_base = os.path.basename(js_norm)
                js_base_to_htmls.setdefault(js_base, set()).add(rel)

    def _scan_one(fp: Path) -> list[tuple[str, str, int, str, str]]:
        rel = fp.relative_to(chips_dir).as_posix()
        txt = html_contents.get(rel)
        if txt is None:
            try:
                if fp.stat().st_size > 2_000_000:
                    return []
                txt = fp.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                return []
        lines = txt.splitlines()
        out: list[tuple[str, str, int, str, str]] = []
        for ep, line_no, sym, snippet in _extract_hits_from_lines(lines, by_key, is_dart=False):
            out.append((ep["slug"], rel, line_no, sym, snippet))
        return out

    raw_by_slug: dict[str, list[tuple[str, int, str, str]]] = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(_scan_one, chips_files):
            for slug, rel, line_no, sym, snippet in res:
                raw_by_slug.setdefault(slug, []).append((rel, line_no, sym, snippet))

    usages_by_slug: dict[str, list[dict[str, Any]]] = {}
    html_files_by_slug: dict[str, set[str]] = {}

    # Cache JS function -> HTML callers lookup so we don't rescan HTML repeatedly
    fn_callers_cache: dict[str, list[str]] = {}

    def _find_htmls_calling_fn(fn_name: str) -> list[str]:
        if not fn_name or len(fn_name) < 4:
            return []
        if fn_name in fn_callers_cache:
            return fn_callers_cache[fn_name]
        needle = f"{fn_name}("
        matched_htmls: list[str] = []
        for h_rel, h_txt in html_contents.items():
            if needle in h_txt:
                matched_htmls.append(h_rel)
        matched_htmls.sort()
        fn_callers_cache[fn_name] = matched_htmls[:12]
        return fn_callers_cache[fn_name]

    for slug, entries in raw_by_slug.items():
        # Deduplicate per file (keep first line per file/symbol)
        per_file: dict[str, tuple[int, str, str]] = {}
        for rel, line_no, sym, snippet in sorted(entries, key=lambda x: (x[0].lower(), x[1])):
            if rel not in per_file:
                per_file[rel] = (line_no, sym, snippet)

        slug_usages: list[dict[str, Any]] = []
        slug_htmls: set[str] = set()

        for rel, (line_no, sym, snippet) in per_file.items():
            ext = os.path.splitext(rel)[1].lower()
            is_html = ext in {".html", ".htm"}
            area = _chips_area_label(rel)
            if is_html:
                slug_htmls.add(rel)
                slug_usages.append(
                    {
                        "source_type": "chips_html",
                        "area": area,
                        "target": Path(rel).name,
                        "file": rel,
                        "symbol": sym,
                        "line": line_no,
                        "program_id": None,
                        "program_public": "",
                        "program_folder": "",
                        "relation": "Direct API call in HTML template",
                        "via": "",
                        "snippet": _sanitize_usage_text(snippet),
                        "inferred": False,
                    }
                )
            else:
                js_base = os.path.basename(rel).lower()
                js_rel_low = rel.lower()
                linked_htmls: list[str] = []
                if js_base in _CHIPS_GLOBAL_SCRIPTS:
                    linked_htmls = _find_htmls_calling_fn(sym)
                else:
                    # Prefer exact relative script path match (e.g. scripts/dashboard-studio/studio-adapter.js)
                    exact_set = set(js_to_htmls.get(js_rel_low, set()))
                    for src_key, hset in js_to_htmls.items():
                        if src_key.endswith("/" + js_rel_low) or js_rel_low.endswith("/" + src_key):
                            exact_set.update(hset)
                    if not exact_set and "/" not in js_rel_low:
                        exact_set.update(js_base_to_htmls.get(js_base, set()))
                    linked_htmls = sorted(exact_set)[:10]

                for lh in linked_htmls:
                    slug_htmls.add(lh)

                via_text = ", ".join(Path(h).name for h in linked_htmls[:4])
                if len(linked_htmls) > 4:
                    via_text += f" (+{len(linked_htmls) - 4} more)"

                slug_usages.append(
                    {
                        "source_type": "chips_js",
                        "area": area,
                        "target": Path(rel).name,
                        "file": rel,
                        "symbol": sym,
                        "line": line_no,
                        "program_id": None,
                        "program_public": "",
                        "program_folder": "",
                        "relation": (
                            f"Called in JS script (loaded by {via_text})"
                            if via_text
                            else "Called in Chips JavaScript module"
                        ),
                        "via": via_text,
                        "snippet": _sanitize_usage_text(snippet),
                        "inferred": False,
                    }
                )

                # Also add linked HTML templates for feature-scoped JS modules so HTML filter & uniPaaS bridge catch them cleanly
                for lh in linked_htmls[:6]:
                    if lh in per_file:
                        continue
                    slug_usages.append(
                        {
                            "source_type": "chips_html",
                            "area": _chips_area_label(lh),
                            "target": Path(lh).name,
                            "file": lh,
                            "symbol": sym,
                            "line": None,
                            "program_id": None,
                            "program_public": "",
                            "program_folder": "",
                            "relation": f"Includes {rel}" + (f" ({sym})" if sym else ""),
                            "via": rel,
                            "snippet": _sanitize_usage_text(snippet),
                            "inferred": False,
                        }
                    )

        usages_by_slug[slug] = slug_usages
        if slug_htmls:
            html_files_by_slug[slug] = slug_htmls

    return usages_by_slug, html_files_by_slug


def _parse_unipaas_program_catalog(unipaas_dir: Path) -> tuple[dict[int, dict[str, str]], list[int]]:
    """Read ProgramHeaders.xml and Progs.xml to get active program names, public names, and folders."""
    hdr_path = unipaas_dir / "ProgramHeaders.xml"
    progs_path = unipaas_dir / "Progs.xml"
    if not hdr_path.is_file() or not progs_path.is_file():
        return {}, []

    hdr_txt = hdr_path.read_text(encoding="utf-8", errors="ignore")
    progs_txt = progs_path.read_text(encoding="utf-8", errors="ignore")

    # Parse ordered active program IDs from Progs.xml
    ordered_ids = [int(pid) for pid in re.findall(r'<Program\s+id="(\d+)"', progs_txt)]

    # Map 1-based ordinal positions in Progs.xml to Folder names
    folder_by_id: dict[int, str] = {}
    for fm in re.finditer(
        r'<Folder[^>]*>.*?<Name\s+val="([^"]+)".*?<StartsAt\s+val="(\d+)".*?<NumberOfEntries\s+val="(\d+)"',
        progs_txt,
        re.S,
    ):
        fname = xml_unescape(fm.group(1)).strip()
        starts_at = int(fm.group(2))
        count = int(fm.group(3))
        if starts_at >= 1 and count > 0:
            for pos in range(starts_at - 1, min(len(ordered_ids), starts_at - 1 + count)):
                folder_by_id[ordered_ids[pos]] = fname

    # Parse ProgramHeaders.xml for id -> name + public name
    prog_meta: dict[int, dict[str, str]] = {}
    for pm in re.finditer(r"<Program>(.*?)</Program>", hdr_txt, re.S):
        block = pm.group(1)
        hm = re.search(r"<Header\s+([^>]+)>", block)
        if not hm:
            continue
        attrs = hm.group(1)
        mi = re.search(r'\bid="(\d+)"', attrs)
        md = re.search(r'Description="([^"]+)"', attrs)
        if not mi or not md:
            continue
        pid = int(mi.group(1))
        name = xml_unescape(md.group(1)).strip()
        pub_m = re.search(r'<Public\s+val="([^"]+)"', block)
        pub = xml_unescape(pub_m.group(1)).strip() if pub_m else ""
        prog_meta[pid] = {
            "name": name,
            "public": pub,
            "folder": folder_by_id.get(pid, ""),
        }

    active_ids = [
        pid
        for pid in ordered_ids
        if pid in prog_meta and not _is_unused_or_scratch_program(prog_meta[pid]["name"])
    ]
    return prog_meta, active_ids


def _scan_unipaas_usages(
    unipaas_dir: Path,
    by_key: dict[str, list[dict[str, Any]]],
    html_files_by_slug: dict[str, set[str]],
) -> dict[str, list[dict[str, Any]]]:
    """Scan active uniPaaS programs for HTML Merge templates and direct MyfloAPI references."""
    if not unipaas_dir.is_dir():
        return {}

    # Support pointing either at MyFlo root (C:\Data\MV101Apps\MyFlo) or source folder
    src_dir = unipaas_dir / "source" if (unipaas_dir / "source" / "ProgramHeaders.xml").is_file() else unipaas_dir
    prog_meta, active_ids = _parse_unipaas_program_catalog(src_dir)
    if not active_ids:
        return {}

    needed_html_basenames: set[str] = set()
    for hset in html_files_by_slug.values():
        for h in hset:
            needed_html_basenames.add(Path(h).name.lower())

    html_ref_re = re.compile(r"([A-Za-z0-9_\-]+\.html?)", re.IGNORECASE)
    file_or_exp_html_re = re.compile(r'(?:FileName[^>]+val|ExpSyntax\s+val)="([^"]+\.html?[^"]*)"', re.IGNORECASE)
    exp_syntax_re = re.compile(r'<ExpSyntax\s+val="([^"]+)"')
    myfloapi_code_re = re.compile(r"'(MYFLOAPI_[A-Z0-9_]+)'", re.IGNORECASE)

    prg_files = [src_dir / f"Prg_{pid}.xml" for pid in active_ids if (src_dir / f"Prg_{pid}.xml").is_file()]

    def _scan_prg(fp: Path) -> tuple[int, set[str], list[tuple[str, str]], list[str]]:
        pid = int(fp.stem.split("_")[1])
        try:
            raw = fp.read_bytes()
        except Exception:
            return pid, set(), [], []

        low = raw.lower()
        has_html = b".html" in low or b".htm" in low
        has_api = (
            b"myfloapi" in low
            or b"api/" in low
            or b"/v2/" in low
            or b"/stripe/" in low
            or b"/otp/" in low
            or b"/webpage/" in low
            or b"/dashboard/" in low
        )
        if not has_html and not has_api:
            return pid, set(), [], []

        txt = raw.decode("utf-8", errors="ignore")
        html_matches: set[str] = set()
        if has_html and needed_html_basenames:
            for m in file_or_exp_html_re.finditer(txt):
                val = m.group(1)
                for hm in html_ref_re.finditer(val):
                    base = hm.group(1).lower()
                    if base in needed_html_basenames:
                        html_matches.add(base)

        direct_endpoint_hits: list[tuple[str, str]] = []
        myfloapi_codes: list[str] = []
        if has_api:
            for em in exp_syntax_re.finditer(txt):
                expr = xml_unescape(em.group(1))
                for cm in myfloapi_code_re.finditer(expr):
                    code = cm.group(1).upper()
                    if code not in myfloapi_codes:
                        myfloapi_codes.append(code)
                if "/" in expr:
                    for sm in re.finditer(r"'([^'\n]{3,200})'", expr):
                        cand = sm.group(1)
                        if "/" not in cand or cand.lower().startswith(("/images", "/css", "/uniscripts", "http://maps", "https://maps")):
                            continue
                        for ep in _match_path_to_endpoints(cand, by_key):
                            direct_endpoint_hits.append((ep["slug"], _normalize_candidate_path(cand)))

        return pid, html_matches, direct_endpoint_hits, myfloapi_codes

    html_to_progs: dict[str, list[int]] = {}
    usages_by_slug: dict[str, list[dict[str, Any]]] = {}
    myfloapi_code_progs: list[tuple[int, list[str]]] = []

    with ThreadPoolExecutor(max_workers=12) as ex:
        for pid, htmls, direct_hits, api_codes in ex.map(_scan_prg, prg_files):
            for h in htmls:
                html_to_progs.setdefault(h, []).append(pid)
            if direct_hits:
                meta = prog_meta.get(pid, {})
                folder = meta.get("folder") or ""
                area = _unipaas_area_label(folder, meta.get("name", ""))
                seen_s: set[str] = set()
                for slug, snippet in direct_hits:
                    if slug in seen_s:
                        continue
                    seen_s.add(slug)
                    usages_by_slug.setdefault(slug, []).append(
                        {
                            "source_type": "unipaas",
                            "area": area,
                            "target": _sanitize_usage_text(meta.get("name", f"Program {pid}")),
                            "file": "",
                            "symbol": meta.get("public") or "",
                            "line": None,
                            "program_id": pid,
                            "program_public": _sanitize_usage_text(meta.get("public", "")),
                            "program_folder": _sanitize_usage_text(folder),
                            "relation": "Direct uniPaaS HTTP / API expression",
                            "via": "",
                            "snippet": _sanitize_usage_text(snippet),
                            "inferred": False,
                        }
                    )
            if api_codes:
                myfloapi_code_progs.append((pid, api_codes))

    # Attach uniPaaS programs that render the Chips HTML templates calling each endpoint
    for slug, html_set in html_files_by_slug.items():
        existing_pids = {
            u.get("program_id") for u in usages_by_slug.get(slug, []) if u.get("source_type") == "unipaas"
        }
        prog_to_htmls: dict[int, list[str]] = {}
        for h_rel in sorted(html_set):
            h_base = Path(h_rel).name.lower()
            for pid in html_to_progs.get(h_base, []):
                # Avoid attaching generic Web Master (75) unless pageheader-html5.html directly called the API
                if pid == 75 and h_base != "pageheader-html5.html":
                    continue
                prog_to_htmls.setdefault(pid, []).append(Path(h_rel).name)

        # Sort deterministically, keeping dedicated page programs first
        sorted_pids = sorted(
            prog_to_htmls.keys(),
            key=lambda p: (1 if p == 75 else 0, prog_meta.get(p, {}).get("name", "").lower(), p),
        )
        for pid in sorted_pids[:15]:
            if pid in existing_pids:
                continue
            existing_pids.add(pid)
            meta = prog_meta.get(pid, {})
            folder = meta.get("folder") or ""
            rendered = sorted(set(prog_to_htmls[pid]))
            via_str = ", ".join(rendered[:3])
            if len(rendered) > 3:
                via_str += f" (+{len(rendered) - 3} more)"
            area = _unipaas_area_label(folder, meta.get("name", ""))
            usages_by_slug.setdefault(slug, []).append(
                {
                    "source_type": "unipaas",
                    "area": area,
                    "target": _sanitize_usage_text(meta.get("name", f"Program {pid}")),
                    "file": "",
                    "symbol": meta.get("public") or "",
                    "line": None,
                    "program_id": pid,
                    "program_public": _sanitize_usage_text(meta.get("public", "")),
                    "program_folder": _sanitize_usage_text(folder),
                    "relation": f"Renders {via_str} (HTML Merge)",
                    "via": via_str,
                    "snippet": f"%CHIPSHTML%{rendered[0]}",
                    "inferred": False,
                }
            )

    # Also attach MYFLOAPI_* dashboard/webpage code users onto /api/webpage/dataa & /api/webpage/headera
    webpage_slugs = [
        slug
        for slug in ("post-api-webpage-dataa", "post-api-webpage-headera")
        if slug in html_files_by_slug
    ]
    if webpage_slugs and myfloapi_code_progs:
        for slug in webpage_slugs:
            existing_pids = {
                u.get("program_id") for u in usages_by_slug.get(slug, []) if u.get("source_type") == "unipaas"
            }
            for pid, codes in sorted(myfloapi_code_progs, key=lambda x: prog_meta.get(x[0], {}).get("name", "").lower()):
                if pid in existing_pids or len(existing_pids) >= 18:
                    continue
                existing_pids.add(pid)
                meta = prog_meta.get(pid, {})
                folder = meta.get("folder") or ""
                code_sample = ", ".join(codes[:3])
                area = _unipaas_area_label(folder, meta.get("name", ""))
                usages_by_slug.setdefault(slug, []).append(
                    {
                        "source_type": "unipaas",
                        "area": area,
                        "target": _sanitize_usage_text(meta.get("name", f"Program {pid}")),
                        "file": "",
                        "symbol": meta.get("public") or "",
                        "line": None,
                        "program_id": pid,
                        "program_public": _sanitize_usage_text(meta.get("public", "")),
                        "program_folder": _sanitize_usage_text(folder),
                        "relation": f"Uses {code_sample} grid/query code",
                        "via": code_sample,
                        "snippet": code_sample,
                        "inferred": False,
                    }
                )

    return usages_by_slug


def _scan_flutter_usages(
    offline_app_dir: Path,
    by_key: dict[str, list[dict[str, Any]]],
    signalr_eps: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """Scan Flutter Offline/Mobile App lib/**/*.dart files for API endpoint calls."""
    if not offline_app_dir.is_dir():
        return {}
    lib_dir = offline_app_dir / "lib" if (offline_app_dir / "lib").is_dir() else offline_app_dir
    if not lib_dir.is_dir():
        return {}

    dart_files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(lib_dir):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in {"generated", "l10n"}]
        for fn in filenames:
            if not fn.endswith(".dart") or fn.endswith((".g.dart", ".freezed.dart")):
                continue
            dart_files.append(Path(dirpath) / fn)

    def _scan_dart(fp: Path) -> list[tuple[dict[str, Any], str, int, str, str]]:
        rel = "lib/" + fp.relative_to(lib_dir).as_posix()
        try:
            txt = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return []
        lines = txt.splitlines()
        out: list[tuple[dict[str, Any], str, int, str, str]] = []
        for ep, line_no, sym, snippet in _extract_hits_from_lines(lines, by_key, is_dart=True):
            out.append((ep, rel, line_no, sym, snippet))

        # Check SignalR /sync hub connection and method invocations
        if signalr_eps and ("signalr" in txt.lower() or "hubconnection" in txt.lower()):
            for idx, line in enumerate(lines, start=1):
                if "/sync" in line and ("HubConnection" in txt or "signalr" in txt.lower()):
                    for sep in signalr_eps:
                        if sep.get("route") == "/sync":
                            out.append((sep, rel, idx, "", "SignalR /sync"))
                            break
                for sep in signalr_eps:
                    if "#" in str(sep.get("route") or ""):
                        mname = str(sep["route"]).split("#", 1)[1]
                        if f"'{mname}'" in line or f'"{mname}"' in line:
                            out.append((sep, rel, idx, "", f"invoke('{mname}')"))
        return out

    raw_by_slug: dict[str, list[tuple[dict[str, Any], str, int, str, str]]] = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(_scan_dart, dart_files):
            for ep, rel, line_no, sym, snippet in res:
                raw_by_slug.setdefault(ep["slug"], []).append((ep, rel, line_no, sym, snippet))

    usages_by_slug: dict[str, list[dict[str, Any]]] = {}
    for slug, entries in raw_by_slug.items():
        # Deduplicate per Dart file
        per_file: dict[str, tuple[dict[str, Any], int, str, str]] = {}
        for ep, rel, line_no, sym, snippet in sorted(entries, key=lambda x: (x[1].lower(), x[2])):
            if rel not in per_file:
                per_file[rel] = (ep, line_no, sym, snippet)

        slug_usages: list[dict[str, Any]] = []
        for rel, (ep, line_no, sym, snippet) in list(per_file.items())[:12]:
            src_type, area = _flutter_area_info(rel, str(ep.get("api_group") or ""))
            relation = (
                "Called in myFLO Offline Mobile App (Flutter V2)"
                if src_type == "offline_app"
                else "Called in myFLO Mobile App (Flutter)"
            )
            slug_usages.append(
                {
                    "source_type": src_type,
                    "area": area,
                    "target": Path(rel).name,
                    "file": rel,
                    "symbol": sym,
                    "line": line_no,
                    "program_id": None,
                    "program_public": "",
                    "program_folder": "",
                    "relation": relation,
                    "via": "",
                    "snippet": _sanitize_usage_text(snippet),
                    "inferred": False,
                }
            )
        usages_by_slug[slug] = slug_usages

    return usages_by_slug


def _infer_fallback_usage(ep: dict[str, Any]) -> dict[str, Any]:
    """Build a clean area-level fallback usage when no direct source reference was scanned."""
    api_group = str(ep.get("api_group") or "").lower()
    category = str(ep.get("category") or "").lower()
    route = str(ep.get("route") or "")
    low_route = route.lower()
    ctrl = str(ep.get("controller_name") or "").lower()
    action = str(ep.get("action_name") or "").lower()

    # 1. V2 Offline endpoints always belong to the myFLO Offline Mobile App
    if api_group == "v2-offline" or "/offline/" in low_route:
        area_map = {
            "sync": "Offline Mobile App: Job Bundles & Delta Sync",
            "joblifecycle": "Offline Mobile App: Job Lifecycle (Clock-Off / Complete / Reschedule)",
            "jobextras": "Offline Mobile App: Job Checklist, Quotes & POs",
            "defect": "Offline Mobile App: Job Defects",
            "notes": "Offline Mobile App: Job Notes",
            "notices": "Offline Mobile App: System Notices",
            "parts": "Offline Mobile App: Parts & Picking List",
            "timesheet": "Offline Mobile App: Timesheets",
            "forms": "Offline Mobile App: Leave & Work Requests",
            "induction": "Offline Mobile App: Inductions & Qualifications",
            "master": "Offline Mobile App: Master Data & Poll Questions",
            "report": "Offline Mobile App: Report Answers",
            "session": "Offline Mobile App: Session & Auth",
        }
        area = "Offline Mobile App: Offline Sync"
        for k, v in area_map.items():
            if k in ctrl or k in low_route:
                area = v
                break
        return {
            "source_type": "offline_app",
            "area": area,
            "target": "myFLO Offline Mobile App",
            "file": "",
            "symbol": "",
            "line": None,
            "program_id": None,
            "program_public": "",
            "program_folder": "",
            "relation": "Used in the myFLO Offline Mobile App (V2 Offline Sync API)",
            "via": "",
            "snippet": "",
            "inferred": True,
        }

    # 2. Job Scheduler v2 endpoints belong to Web Portal Job Scheduler v2
    if api_group == "v2-scheduler" or "/scheduler/" in low_route:
        return {
            "source_type": "chips_html",
            "area": "Web Portal: Job Scheduler v2",
            "target": "WebJobSchedulerV2Preview.html",
            "file": "WebJobSchedulerV2Preview.html",
            "symbol": "",
            "line": None,
            "program_id": None,
            "program_public": "",
            "program_folder": "",
            "relation": "Used by the Job Scheduler v2 web application",
            "via": "scripts/job-scheduler-v2/scheduler-api.js",
            "snippet": "",
            "inferred": True,
        }

    # 3. SignalR real-time hub
    if api_group == "signalr" or low_route.startswith("/sync"):
        return {
            "source_type": "mobile_app",
            "area": "Mobile / Offline App: Real-Time SignalR Sync",
            "target": "myFLO Mobile & Offline App",
            "file": "",
            "symbol": "",
            "line": None,
            "program_id": None,
            "program_public": "",
            "program_folder": "",
            "relation": "Used by connected myFLO clients over the SignalR /sync hub for live CDC updates",
            "via": "",
            "snippet": "",
            "inferred": True,
        }

    # 4. Webhooks & third-party integrations
    if "webhook" in low_route or "webhook" in action:
        partner = "Stripe" if "stripe" in ctrl else ("BYDA" if "byda" in low_route or "byda" in action else "External Partner")
        return {
            "source_type": "external",
            "area": f"External Webhook: {partner}",
            "target": f"{partner} Webhook Callback",
            "file": "",
            "symbol": "",
            "line": None,
            "program_id": None,
            "program_public": "",
            "program_folder": "",
            "relation": f"Inbound server-to-server webhook called by {partner}",
            "via": "",
            "snippet": "",
            "inferred": True,
        }

    partner_map = {
        "sap": ("External Integration: SAP", "SAP Integration"),
        "podium": ("External Integration: Podium", "Podium Messaging Integration"),
        "proptrack": ("External Integration: PropTrack", "PropTrack Integration"),
        "platinum": ("External Integration: Platinum", "Platinum Integration"),
        "google": ("External Integration: Google", "Google / OAuth Integration"),
        "videosdk": ("External Integration: VideoSDK", "VideoSDK Integration"),
    }
    for key, (area_lbl, tgt_lbl) in partner_map.items():
        if key in ctrl or f"/{key}" in low_route:
            return {
                "source_type": "external",
                "area": area_lbl,
                "target": tgt_lbl,
                "file": "",
                "symbol": "",
                "line": None,
                "program_id": None,
                "program_public": "",
                "program_folder": "",
                "relation": f"Used for {tgt_lbl} workflows or server-to-server sync",
                "via": "",
                "snippet": "",
                "inferred": True,
            }

    # 5. Internal cache / CDC / diagnostics utilities
    if any(k in ctrl for k in ("cache", "cdc", "version", "logging", "logapi", "curlrequest", "wrapper", "test", "weatherforecast", "values")):
        util_map = {
            "cache": ("Internal Utility: Redis Cache", "Redis Cache Administration"),
            "cdc": ("Internal Real-Time: SQL Server CDC", "CDC Change Dispatcher"),
            "version": ("Internal Diagnostics: API Version & Health", "API Health / Version Check"),
            "logging": ("Internal Diagnostics: API Logging", "Request / App Logging"),
            "logapi": ("Internal Diagnostics: API Logging", "Mobile / API Request Logging"),
            "curlrequest": ("Internal Diagnostics: cURL Audit Logs", "External Request Audit Logs"),
            "wrapper": ("Internal Routing: Tenant Wrapper Lookup", "myFLO Tenant Wrapper Lookup"),
        }
        for key, (area_lbl, tgt_lbl) in util_map.items():
            if key in ctrl:
                return {
                    "source_type": "external",
                    "area": area_lbl,
                    "target": tgt_lbl,
                    "file": "",
                    "symbol": "",
                    "line": None,
                    "program_id": None,
                    "program_public": "",
                    "program_folder": "",
                    "relation": "API operational, diagnostic, or tenant-routing endpoint",
                    "via": "",
                    "snippet": "",
                    "inferred": True,
                }

    # 6. Mobile app oriented controllers / routes
    if (
        low_route.startswith(("/api/m/", "/api/menu/mobile"))
        or any(
            k in ctrl
            for k in (
                "jobclock",
                "defect",
                "jobsystems",
                "vehicles",
                "preventive",
                "master",
                "gps",
                "report",
                "jobcontroller",
                "jobscontroller",
                "itemcontroller",
                "chargescontroller",
                "imagescontroller",
            )
        )
        or category in ("jobs-field-ops", "reports-forms", "systems-assets")
    ):
        area_by_cat = {
            "jobs-field-ops": "Mobile App: Jobs & Field Operations",
            "reports-forms": "Mobile App: Reports & Forms",
            "systems-assets": "Mobile App: Systems, Assets & Master Data",
            "auth-users": "Mobile App: Authentication & Users",
            "billing-payments": "Mobile App: Billing & Payments",
            "files-exports": "Mobile App: Files & Job Images",
            "integrations": "Mobile App: GPS & Weather",
        }
        return {
            "source_type": "mobile_app",
            "area": area_by_cat.get(category, "Mobile App: Field Operations"),
            "target": "myFLO Mobile App (V1 / V2)",
            "file": "",
            "symbol": "",
            "line": None,
            "program_id": None,
            "program_public": "",
            "program_folder": "",
            "relation": "Used in the myFLO Mobile App (no direct string match in scanned files; may be called dynamically or by legacy app versions)",
            "via": "",
            "snippet": "",
            "inferred": True,
        }

    # 7. Web Portal dashboard / admin / portal endpoints
    if category in ("dashboards-menus", "customers-locations", "billing-payments", "files-exports", "auth-users"):
        area_by_cat = {
            "dashboards-menus": "Web Portal: Dashboards & Menus",
            "customers-locations": "Web Portal / Mobile: Customers, Locations & Enquiries",
            "billing-payments": "Web Portal / Mobile: Billing & Stripe Payments",
            "files-exports": "Web Portal / Mobile: Files & Excel Exports",
            "auth-users": "Web Portal & Mobile App: Authentication & OTP",
        }
        return {
            "source_type": "external",
            "area": area_by_cat.get(category, "myFLO API Consumer"),
            "target": "Web Portal / Mobile / Partner Client",
            "file": "",
            "symbol": "",
            "line": None,
            "program_id": None,
            "program_public": "",
            "program_folder": "",
            "relation": "No static caller matched in Chips HTML, uniPaaS, or Mobile App source; may be invoked dynamically, via partner integration, or legacy client",
            "via": "",
            "snippet": "",
            "inferred": True,
        }

    return {
        "source_type": "external",
        "area": "External / Other Client",
        "target": "External or Legacy Client",
        "file": "",
        "symbol": "",
        "line": None,
        "program_id": None,
        "program_public": "",
        "program_folder": "",
        "relation": "No direct caller matched in scanned Chips HTML, uniPaaS, or Mobile App repositories",
        "via": "",
        "snippet": "",
        "inferred": True,
    }


_GENERIC_UNIPAAS_FOLDERS_RE = re.compile(
    r"^(?:new\s*programs?(?:\s*\d+)?|ftp|general|misc|temp|old|test)$",
    re.IGNORECASE,
)


def _unipaas_area_label(folder: str, prog_name: str) -> str:
    clean_folder = _sanitize_usage_text(folder)
    clean_prog = _sanitize_usage_text(prog_name)
    if clean_folder and not _GENERIC_UNIPAAS_FOLDERS_RE.match(clean_folder):
        return f"uniPaaS: {clean_folder}"
    return f"uniPaaS: {clean_prog}" if clean_prog else "uniPaaS Program"


def _collect_usage_areas(usages: list[dict[str, Any]]) -> list[str]:
    """Deduplicate human-readable product areas prioritizing Web/App areas before uniPaaS folders."""
    priority = {
        "chips_html": 1,
        "chips_js": 2,
        "offline_app": 3,
        "mobile_app": 4,
        "unipaas": 5,
        "external": 6,
    }
    ordered = sorted(usages, key=lambda u: priority.get(str(u.get("source_type") or ""), 99))
    out: list[str] = []
    seen: set[str] = set()
    for u in ordered:
        area = _sanitize_usage_text(str(u.get("area") or ""))
        if not area:
            continue
        key = area.lower()
        if key not in seen:
            seen.add(key)
            out.append(area)
    return out[:10]


def enrich_endpoints_with_usages(
    endpoints: list[dict[str, Any]],
    *,
    chips_dir: str | Path | None = None,
    unipaas_dir: str | Path | None = None,
    offline_app_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Attach verified and fallback Where Used references onto a list of API catalog endpoint dicts."""
    by_key, signalr_eps = _compile_endpoint_matchers(endpoints)

    chips_usages: dict[str, list[dict[str, Any]]] = {}
    html_files_by_slug: dict[str, set[str]] = {}
    unipaas_usages: dict[str, list[dict[str, Any]]] = {}
    flutter_usages: dict[str, list[dict[str, Any]]] = {}

    sources_scanned: list[str] = []

    if chips_dir:
        c_path = Path(chips_dir).expanduser().resolve()
        if c_path.is_dir():
            chips_usages, html_files_by_slug = _scan_chips_usages(c_path, by_key)
            sources_scanned.append("chips")

    if unipaas_dir:
        u_path = Path(unipaas_dir).expanduser().resolve()
        if u_path.is_dir():
            unipaas_usages = _scan_unipaas_usages(u_path, by_key, html_files_by_slug)
            sources_scanned.append("unipaas")

    if offline_app_dir:
        f_path = Path(offline_app_dir).expanduser().resolve()
        if f_path.is_dir():
            flutter_usages = _scan_flutter_usages(f_path, by_key, signalr_eps)
            sources_scanned.append("offline_app")

    verified_endpoints = 0
    unipaas_matched = 0
    chips_matched = 0
    flutter_matched = 0

    for ep in endpoints:
        slug = str(ep.get("slug") or "")
        combined: list[dict[str, Any]] = []
        c_list = chips_usages.get(slug, [])
        u_list = unipaas_usages.get(slug, [])
        f_list = flutter_usages.get(slug, [])

        # Order: uniPaaS -> Chips HTML/JS -> Offline/Mobile App
        combined.extend(u_list)
        combined.extend(c_list)
        combined.extend(f_list)

        if combined:
            verified_endpoints += 1
            if u_list:
                unipaas_matched += 1
            if c_list:
                chips_matched += 1
            if f_list:
                flutter_matched += 1
        else:
            combined.append(_infer_fallback_usage(ep))

        # Keep clean cap per endpoint (max 40 entries)
        ep["usages"] = combined[:40]
        ep["usage_areas"] = _collect_usage_areas(ep["usages"])

    return {
        "sources_scanned": sources_scanned,
        "endpoints_total": len(endpoints),
        "endpoints_with_verified_usages": verified_endpoints,
        "endpoints_in_unipaas": unipaas_matched,
        "endpoints_in_chips": chips_matched,
        "endpoints_in_mobile_app": flutter_matched,
    }
