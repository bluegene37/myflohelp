# Gene - Dec 29, 2026: Static C# ASP.NET Core controller, DTO, and SignalR hub scanner for myFLO API Reference
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Any

# Ordered category catalog used by both scanner and Studio API Reference UI
API_CATEGORIES: list[dict[str, Any]] = [
    {
        "slug": "auth-users",
        "name": "Authentication & Users",
        "icon": "KeyRound",
        "description": "Login, JWT tokens, refresh sessions, OTP verification, Google account linking, and user management.",
        "sort_order": 10,
    },
    {
        "slug": "jobs-field-ops",
        "name": "Jobs & Field Operations",
        "icon": "Briefcase",
        "description": "Job listing, status updates, job clock-on/off, work orders, preventive maintenance, notes, images, and defects.",
        "sort_order": 20,
    },
    {
        "slug": "job-scheduler",
        "name": "Job Scheduler (V2)",
        "icon": "CalendarRange",
        "description": "Job Scheduler v2 preview bootstrap, grid data queries, date range filters, and scheduling operations.",
        "sort_order": 30,
    },
    {
        "slug": "offline-sync",
        "name": "Offline Mobile Sync (V2)",
        "icon": "WifiOff",
        "description": "Offline-first Flutter app endpoints: pre-warmed job bundles, CDC delta catch-up, idempotent writes, and lifecycle mutations.",
        "sort_order": 40,
    },
    {
        "slug": "systems-assets",
        "name": "Systems, Assets & Master Data",
        "icon": "Cpu",
        "description": "Site systems, job systems, vehicles, inventory items, lookup codes, and mobile master data.",
        "sort_order": 50,
    },
    {
        "slug": "reports-forms",
        "name": "Reports & Forms",
        "icon": "ClipboardCheck",
        "description": "Job reports, poll questions, answer submissions, form headers, and dynamic form payloads.",
        "sort_order": 60,
    },
    {
        "slug": "customers-locations",
        "name": "Customers, Locations & Enquiries",
        "icon": "Building2",
        "description": "Customers, sites and locations, companies, enquiries, orders, lead sources, and service providers.",
        "sort_order": 70,
    },
    {
        "slug": "dashboards-menus",
        "name": "Dashboards, Menus & Search",
        "icon": "LayoutDashboard",
        "description": "Dashboard studio widgets, filters, mobile/web navigation menus, web pages, tables, and global search.",
        "sort_order": 80,
    },
    {
        "slug": "billing-payments",
        "name": "Billing, Charges & Payments",
        "icon": "CreditCard",
        "description": "Job charges, payment processing, Stripe Terminal Tap to Pay, connected accounts, and webhooks.",
        "sort_order": 90,
    },
    {
        "slug": "files-exports",
        "name": "Files, Images & Exports",
        "icon": "FileSpreadsheet",
        "description": "File uploads, document downloads, job images, and Excel spreadsheet exports.",
        "sort_order": 100,
    },
    {
        "slug": "realtime-cdc-cache",
        "name": "Real-Time Sync, CDC & Cache",
        "icon": "Radio",
        "description": "SignalR /sync hub, SQL Server CDC change dispatch, and Redis cache inspection or invalidation.",
        "sort_order": 110,
    },
    {
        "slug": "integrations",
        "name": "Third-Party Integrations",
        "icon": "Plug",
        "description": "Google, Podium, PropTrack, SAP, Platinum, Weather, GPS tracking, and VideoSDK integrations.",
        "sort_order": 120,
    },
    {
        "slug": "system-diagnostics",
        "name": "System Utilities & Diagnostics",
        "icon": "Wrench",
        "description": "API version info, request logging, cURL audit logs, wrapper proxies, and diagnostic endpoints.",
        "sort_order": 130,
    },
]

CATEGORY_BY_SLUG = {c["slug"]: c for c in API_CATEGORIES}

API_GROUP_LABELS = {
    "v1": "V1",
    "v2": "V2",
    "v2-offline": "V2 Offline",
    "v2-scheduler": "V2 Scheduler",
    "signalr": "SignalR",
}

# Explicit controller-file / class name to category mapping
_CONTROLLER_CATEGORY_MAP: dict[str, str] = {
    "authenticate": "auth-users",
    "authsystem": "auth-users",
    "auth": "auth-users",
    "otp": "auth-users",
    "users": "auth-users",
    "jobs": "jobs-field-ops",
    "job": "jobs-field-ops",
    "jobclock": "jobs-field-ops",
    "workorder": "jobs-field-ops",
    "preventive": "jobs-field-ops",
    "jobdefect": "jobs-field-ops",
    "defect": "jobs-field-ops",
    "jobschedulerv2": "job-scheduler",
    "system": "systems-assets",
    "systems": "systems-assets",
    "jobsystems": "systems-assets",
    "vehicles": "systems-assets",
    "item": "systems-assets",
    "code": "systems-assets",
    "master": "systems-assets",
    "report": "reports-forms",
    "reports": "reports-forms",
    "formheader": "reports-forms",
    "form": "reports-forms",
    "customer": "customers-locations",
    "location": "customers-locations",
    "v2location": "customers-locations",
    "enquiry": "customers-locations",
    "enquirysystem": "customers-locations",
    "order": "customers-locations",
    "leadsources": "customers-locations",
    "leadsource": "customers-locations",
    "dcompanies": "customers-locations",
    "provider": "customers-locations",
    "dashboard": "dashboards-menus",
    "dashboarda": "dashboards-menus",
    "menu": "dashboards-menus",
    "v2menu": "dashboards-menus",
    "webmenu": "dashboards-menus",
    "webpage": "dashboards-menus",
    "search": "dashboards-menus",
    "table": "dashboards-menus",
    "charges": "billing-payments",
    "charge": "billing-payments",
    "payment": "billing-payments",
    "stripe": "billing-payments",
    "file": "files-exports",
    "images": "files-exports",
    "download": "files-exports",
    "excel": "files-exports",
    "excelcontrollertest": "files-exports",
    "datahub": "realtime-cdc-cache",
    "cdc": "realtime-cdc-cache",
    "cache": "realtime-cdc-cache",
    "google": "integrations",
    "podium": "integrations",
    "proptrack": "integrations",
    "sap": "integrations",
    "platinum": "integrations",
    "weather": "integrations",
    "v2weather": "integrations",
    "videosdk": "integrations",
    "gps": "integrations",
    "logging": "system-diagnostics",
    "logapi": "system-diagnostics",
    "curlrequest": "system-diagnostics",
    "version": "system-diagnostics",
    "wrapper": "system-diagnostics",
    "m": "system-diagnostics",
    "values": "system-diagnostics",
    "test": "system-diagnostics",
    "weatherforecast": "system-diagnostics",
}

_PRIMITIVE_TYPES = {
    "string",
    "int",
    "int32",
    "int64",
    "long",
    "short",
    "byte",
    "sbyte",
    "uint",
    "ulong",
    "ushort",
    "bool",
    "boolean",
    "decimal",
    "double",
    "float",
    "single",
    "char",
    "guid",
    "datetime",
    "datetimeoffset",
    "dateonly",
    "timeonly",
    "timespan",
    "uri",
    "object",
}

_IGNORED_PARAM_TYPES = {
    "cancellationtoken",
    "httpcontext",
    "httprequest",
    "httpresponse",
}

_FILE_PARAM_TYPES = {
    "iformfile",
    "iformfilecollection",
    "list<iformfile>",
    "ienumerable<iformfile>",
    "icollection<iformfile>",
    "iformfile[]",
}

_SENSITIVE_HEADER_NAMES = {"authorization", "cookie", "set-cookie"}

# Secrets / internal host scrub patterns (keeps public/repo seed clean)
_SCRUB_PATTERNS = [
    re.compile(r"\b192\.168\.\d+\.\d+\b"),
    re.compile(r"\b10\.\d+\.\d+\.\d+\b"),
    re.compile(r"[A-Za-z0-9._%+-]+@(?:gmail\.com|enets\.local)\b", re.IGNORECASE),
]


def _strip_cs_comments(source: str) -> str:
    """Remove // and /* */ comments while preserving string literals and line positions."""
    out: list[str] = []
    n = len(source)
    i = 0
    while i < n:
        ch = source[i]
        nxt = source[i + 1] if i + 1 < n else ""

        # Verbatim string @"..." or $@"..." or @$"..."
        if (ch == "@" and nxt == '"') or (
            ch == "$" and nxt == "@" and i + 2 < n and source[i + 2] == '"'
        ) or (
            ch == "@" and nxt == "$" and i + 2 < n and source[i + 2] == '"'
        ):
            start_q = source.index('"', i)
            out.append(source[i : start_q + 1])
            i = start_q + 1
            while i < n:
                if source[i] == '"':
                    if i + 1 < n and source[i + 1] == '"':
                        out.append('""')
                        i += 2
                        continue
                    out.append('"')
                    i += 1
                    break
                out.append(source[i])
                i += 1
            continue

        # Regular or interpolated string
        if ch == '"' or (ch == "$" and nxt == '"'):
            if ch == "$":
                out.append('$"')
                i += 2
            else:
                out.append('"')
                i += 1
            while i < n:
                if source[i] == "\\" and i + 1 < n:
                    out.append(source[i : i + 2])
                    i += 2
                    continue
                out.append(source[i])
                if source[i] == '"':
                    i += 1
                    break
                i += 1
            continue

        # Char literal
        if ch == "'":
            out.append("'")
            i += 1
            while i < n:
                if source[i] == "\\" and i + 1 < n:
                    out.append(source[i : i + 2])
                    i += 2
                    continue
                out.append(source[i])
                if source[i] == "'":
                    i += 1
                    break
                i += 1
            continue

        # Line comment
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and source[i] != "\n":
                i += 1
            if i < n:
                out.append("\n")
                i += 1
            continue

        # Block comment
        if ch == "/" and nxt == "*":
            i += 2
            while i < n:
                if source[i] == "*" and i + 1 < n and source[i + 1] == "/":
                    i += 2
                    break
                if source[i] == "\n":
                    out.append("\n")
                i += 1
            continue

        out.append(ch)
        i += 1
    return "".join(out)


def _extract_leading_comment_map(raw_source: str) -> dict[int, str]:
    """Map 1-based line number of declarations/attributes to preceding /// or // comments."""
    lines = raw_source.splitlines()
    comment_for_line: dict[int, str] = {}
    buf: list[str] = []
    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("///"):
            text = re.sub(r"</?[^>]+>", "", stripped[3:]).strip()
            if text:
                buf.append(text)
        elif stripped.startswith("//"):
            text = stripped[2:].strip()
            # Skip date-stamped internal comments or commented-out code
            if (
                text
                and not text.startswith("Gene -")
                and not re.match(r"^(using |namespace |public |private |protected |\[Http|\[Route|\[Authorize|//)", text)
                and not text.endswith(";")
                and not text.startswith("{")
                and not text.startswith("}")
                and "==" not in text
                and "!=" not in text
                and len(text) <= 180
            ):
                buf.append(text)
        elif stripped == "" or stripped.startswith("["):
            if stripped.startswith("[") and buf:
                comment_for_line[idx] = " ".join(buf)
        else:
            if buf:
                comment_for_line[idx] = " ".join(buf)
                buf = []
        if stripped == "":
            buf = []
    return comment_for_line


def _find_matching_brace(text: str, open_idx: int) -> int:
    """Find closing '}' matching text[open_idx] == '{', respecting strings."""
    depth = 0
    n = len(text)
    i = open_idx
    while i < n:
        ch = text[i]
        if ch == '"':
            is_verbatim = i > 0 and text[i - 1] == "@"
            i += 1
            while i < n:
                if is_verbatim:
                    if text[i] == '"':
                        if i + 1 < n and text[i + 1] == '"':
                            i += 2
                            continue
                        i += 1
                        break
                else:
                    if text[i] == "\\" and i + 1 < n:
                        i += 2
                        continue
                    if text[i] == '"':
                        i += 1
                        break
                i += 1
            continue
        if ch == "'":
            i += 1
            while i < n:
                if text[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if text[i] == "'":
                    i += 1
                    break
                i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n - 1


def _split_top_level(text: str, sep: str = ",") -> list[str]:
    """Split text by sep ignoring nested (), [], <>, {}, and string literals."""
    parts: list[str] = []
    cur: list[str] = []
    d_paren = d_brack = d_angle = d_brace = 0
    in_str = False
    escape = False
    for ch in text:
        if in_str:
            cur.append(ch)
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            cur.append(ch)
            continue
        if ch == "(":
            d_paren += 1
        elif ch == ")":
            d_paren = max(0, d_paren - 1)
        elif ch == "[":
            d_brack += 1
        elif ch == "]":
            d_brack = max(0, d_brack - 1)
        elif ch == "<":
            d_angle += 1
        elif ch == ">":
            d_angle = max(0, d_angle - 1)
        elif ch == "{":
            d_brace += 1
        elif ch == "}":
            d_brace = max(0, d_brace - 1)
        elif ch == sep and d_paren == 0 and d_brack == 0 and d_angle == 0 and d_brace == 0:
            part = "".join(cur).strip()
            if part:
                parts.append(part)
            cur = []
            continue
        cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def _extract_attr_blocks_before(text: str, decl_start: int) -> list[str]:
    """Collect consecutive [...] attribute blocks immediately preceding decl_start."""
    attrs: list[str] = []
    pos = decl_start
    while pos > 0:
        while pos > 0 and text[pos - 1].isspace():
            pos -= 1
        if pos == 0 or text[pos - 1] != "]":
            break
        end_idx = pos - 1
        depth = 0
        i = end_idx
        while i >= 0:
            if text[i] == "]":
                depth += 1
            elif text[i] == "[":
                depth -= 1
                if depth == 0:
                    attrs.append(text[i + 1 : end_idx].strip())
                    pos = i
                    break
            i -= 1
        else:
            break
    attrs.reverse()
    # Expand comma-separated attributes inside one [...] block (e.g. [FromQuery, BindRequired])
    expanded: list[str] = []
    for block in attrs:
        for item in _split_top_level(block, ","):
            cleaned = item.strip()
            if cleaned:
                expanded.append(cleaned)
    return expanded


def _parse_attr(attr_text: str) -> tuple[str, str]:
    """Split 'HttpPost(\"foo\")' into ('HttpPost', '\"foo\"')."""
    m = re.match(r"^(?:[\w.]+\.)?(\w+)(?:\s*\((.*)\))?$", attr_text.strip(), re.S)
    if not m:
        return attr_text.strip(), ""
    name = m.group(1)
    if name.endswith("Attribute") and len(name) > len("Attribute"):
        name = name[: -len("Attribute")]
    return name, (m.group(2) or "").strip()


def _extract_first_string_literal(args_str: str) -> str:
    """Extract first quoted string literal inside attribute args."""
    if not args_str:
        return ""
    m = re.search(r'@?"((?:[^"\\]|\\.|"")*)"', args_str)
    if not m:
        return ""
    return m.group(1).replace('\\"', '"')


def _extract_named_string_arg(args_str: str, key: str) -> str:
    m = re.search(rf'\b{re.escape(key)}\s*=\s*@?"((?:[^"\\]|\\.)*)"', args_str)
    return m.group(1) if m else ""


def _camel_to_words(name: str) -> str:
    """Convert PascalCase / camelCase / snake_case identifiers into readable words."""
    if not name:
        return ""
    s = name.replace("_", " ").replace("-", " ")
    s = re.sub(r"([a-z])(\d+[A-Z]+)", r"\1 \2", s)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _clean_text(text: str) -> str:
    """Clean prose: remove em/en dashes and redact any accidental IPs or personal emails."""
    if not text:
        return ""
    cleaned = text.replace("\u2014", " - ").replace("\u2013", " - ").replace(" -- ", ", ")
    for pat in _SCRUB_PATTERNS:
        cleaned = pat.sub("[redacted]", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _short_type_name(cs_type: str) -> str:
    """Strip namespace qualifiers while preserving generics and nullability."""
    t = re.sub(r"\s+", "", cs_type or "")
    # Simplify System.Collections.Generic.List<Foo.Bar> -> List<Bar>
    t = re.sub(r"\b(?:[A-Za-z_]\w*\.)+([A-Za-z_]\w*)", r"\1", t)
    return t


def _unwrap_type(cs_type: str) -> tuple[str, bool, bool]:
    """Return (base_name, is_nullable, is_list)."""
    t = _short_type_name(cs_type)
    nullable = t.endswith("?")
    if nullable:
        t = t[:-1]
    if t.startswith("Nullable<") and t.endswith(">"):
        nullable = True
        t = t[len("Nullable<") : -1]
    is_list = False
    if t.endswith("[]"):
        is_list = True
        t = t[:-2]
    else:
        m = re.match(r"^(?:List|IList|IEnumerable|ICollection|IReadOnlyList|IReadOnlyCollection|HashSet)<(.+)>$", t)
        if m:
            is_list = True
            t = m.group(1)
            if t.endswith("?"):
                t = t[:-1]
    return t, nullable, is_list


def _is_primitive_type(cs_type: str) -> bool:
    base, _, _ = _unwrap_type(cs_type)
    return base.lower() in _PRIMITIVE_TYPES


def _is_file_type(cs_type: str) -> bool:
    return _short_type_name(cs_type).lower() in _FILE_PARAM_TYPES


@dataclass
class ModelField:
    name: str
    json_name: str
    type_name: str
    required: bool = False
    nullable: bool = False
    default_value: str = ""
    description: str = ""


@dataclass
class ModelDefinition:
    name: str
    base_name: str = ""
    fields: list[ModelField] = field(default_factory=list)
    enum_values: list[str] = field(default_factory=list)
    source_file: str = ""


def _parse_models_in_file(file_path: Path, rel_path: str) -> list[ModelDefinition]:
    """Extract DTO classes, records, structs, and enums from a C# file."""
    raw = file_path.read_text(encoding="utf-8", errors="replace")
    stripped = _strip_cs_comments(raw)
    models: list[ModelDefinition] = []

    # Parse enums
    for em in re.finditer(r"\bpublic\s+enum\s+(\w+)\s*\{", stripped):
        enum_name = em.group(1)
        open_idx = em.end() - 1
        close_idx = _find_matching_brace(stripped, open_idx)
        body = stripped[open_idx + 1 : close_idx]
        vals = [
            re.split(r"\s*=", item.strip())[0].strip()
            for item in body.split(",")
            if item.strip()
        ]
        vals = [v for v in vals if re.match(r"^\w+$", v)]
        models.append(ModelDefinition(name=enum_name, enum_values=vals, source_file=rel_path))

    # Parse classes / records / structs
    cls_pat = re.compile(
        r"\bpublic\s+(?:sealed\s+|abstract\s+|partial\s+|static\s+)*"
        r"(class|record|struct)\s+(\w+)(?:<[^>]+>)?\s*"
        r"(?:\(([^)]*)\))?\s*"
        r"(?::\s*([^{;]+))?\s*(\{|;)",
        re.S,
    )
    for cm in cls_pat.finditer(stripped):
        kind = cm.group(1)
        cls_name = cm.group(2)
        if cls_name.endswith("Controller") or cls_name.endswith("Service") or cls_name.endswith("Repository"):
            continue
        primary_ctor = cm.group(3) or ""
        bases_raw = (cm.group(4) or "").strip()
        base_name = ""
        if bases_raw:
            first_base = _split_top_level(bases_raw, ",")[0].strip()
            base_name = _short_type_name(first_base).split("<")[0]

        fields: list[ModelField] = []
        seen_names: set[str] = set()

        # Primary constructor parameters for C# records
        if kind == "record" and primary_ctor.strip():
            for param in _split_top_level(primary_ctor, ","):
                pm = re.match(r"^(?:\[[^\]]+\]\s*)*([\w.<>?\[\],\s]+?)\s+(\w+)(?:\s*=\s*(.+))?$", param.strip())
                if pm:
                    t_str = _short_type_name(pm.group(1).strip())
                    p_name = pm.group(2).strip()
                    p_def = (pm.group(3) or "").strip()
                    _, is_null, _ = _unwrap_type(t_str)
                    fields.append(
                        ModelField(
                            name=p_name,
                            json_name=p_name,
                            type_name=t_str,
                            required=(not is_null and not p_def),
                            nullable=is_null,
                            default_value=p_def,
                        )
                    )
                    seen_names.add(p_name.lower())

        if cm.group(5) == "{":
            open_idx = cm.end() - 1
            close_idx = _find_matching_brace(stripped, open_idx)
            body = stripped[open_idx + 1 : close_idx]

            # Match public properties (auto-properties and expression/get-set properties)
            prop_pat = re.compile(
                r"\bpublic\s+(?:virtual\s+|override\s+|new\s+|required\s+)*"
                r"([\w.<>?\[\],]+(?:\s*<[^>]+>)?\??(?:\[\])?)\s+(\w+)\s*\{\s*get\b[^}]*\}"
                r"(?:\s*=\s*([^;]+);)?",
                re.S,
            )
            for pm in prop_pat.finditer(body):
                prop_type = _short_type_name(pm.group(1).strip())
                prop_name = pm.group(2).strip()
                if prop_name.lower() in seen_names:
                    continue
                default_val = (pm.group(3) or "").strip()
                attrs = _extract_attr_blocks_before(body, pm.start())
                is_required = "required " in pm.group(0)[:40]
                json_name = prop_name
                notes: list[str] = []
                for a in attrs:
                    a_name, a_args = _parse_attr(a)
                    if a_name in ("Required", "BindRequired"):
                        is_required = True
                    elif a_name in ("JsonProperty", "JsonPropertyName"):
                        lit = _extract_first_string_literal(a_args) or _extract_named_string_arg(a_args, "PropertyName")
                        if lit:
                            json_name = lit
                    elif a_name in ("MaxLength", "StringLength"):
                        m_len = re.search(r"\d+", a_args)
                        if m_len:
                            notes.append(f"max length {m_len.group(0)}")
                    elif a_name == "Range":
                        notes.append(f"range({a_args})")

                _, is_null, _ = _unwrap_type(prop_type)
                fields.append(
                    ModelField(
                        name=prop_name,
                        json_name=json_name,
                        type_name=prop_type,
                        required=is_required,
                        nullable=is_null,
                        default_value=default_val[:80] if default_val else "",
                        description=", ".join(notes),
                    )
                )
                seen_names.add(prop_name.lower())

        if fields:
            models.append(
                ModelDefinition(
                    name=cls_name,
                    base_name=base_name,
                    fields=fields,
                    source_file=rel_path,
                )
            )
    return models


def _build_model_index(project_root: Path) -> dict[str, ModelDefinition]:
    """Index all DTO models and enums across the API project."""
    index: dict[str, ModelDefinition] = {}
    search_dirs = [
        project_root / "V2Models",
        project_root / "Models",
        project_root / "Authentication",
        project_root / "Data",
        project_root / "Controllers",
        project_root / "V2Controller",
    ]
    for d in search_dirs:
        if not d.is_dir():
            continue
        for cs_file in sorted(d.rglob("*.cs")):
            rel = cs_file.relative_to(project_root).as_posix()
            for model in _parse_models_in_file(cs_file, rel):
                # Prefer richer definition if duplicate name exists
                existing = index.get(model.name)
                if existing is None or len(model.fields) > len(existing.fields):
                    index[model.name] = model
    return index


def _expand_model_fields(
    type_str: str,
    model_index: dict[str, ModelDefinition],
    depth: int = 0,
    visited: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Expand a C# DTO type into documented JSON fields (up to 2 levels deep)."""
    base_name, _, _ = _unwrap_type(type_str)
    if not base_name or base_name.lower() in _PRIMITIVE_TYPES:
        return []
    visited = set(visited or set())
    if base_name in visited or depth > 2:
        return []
    model = model_index.get(base_name)
    if not model:
        return []
    visited.add(base_name)

    all_fields: list[ModelField] = []
    # Include inherited fields first
    if model.base_name and model.base_name in model_index and model.base_name not in visited:
        parent = model_index[model.base_name]
        all_fields.extend(parent.fields)
    all_fields.extend(model.fields)

    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for f in all_fields:
        key = (f.json_name or f.name).lower()
        if key in seen:
            continue
        seen.add(key)
        f_base, _, _ = _unwrap_type(f.type_name)
        desc = f.description
        sub_model = model_index.get(f_base)
        if sub_model and sub_model.enum_values and not desc:
            desc = "Allowed values: " + ", ".join(sub_model.enum_values[:12])
        entry: dict[str, Any] = {
            "name": f.json_name or f.name,
            "cs_name": f.name,
            "type": f.type_name,
            "required": bool(f.required),
            "nullable": bool(f.nullable),
            "default": f.default_value,
            "description": _clean_text(desc),
        }
        if depth < 1 and sub_model and sub_model.fields and f_base not in visited:
            nested = _expand_model_fields(f.type_name, model_index, depth + 1, visited)
            if nested:
                entry["fields"] = nested[:25]
        result.append(entry)
    return result


def _sample_value_for_type(type_str: str, field_name: str, model_index: dict[str, ModelDefinition], depth: int = 0) -> Any:
    """Build a safe, deterministic example JSON value for a DTO field."""
    base, _, is_list = _unwrap_type(type_str)
    low = base.lower()
    fn = field_name.lower()

    if low in ("int", "int32", "int64", "long", "short", "byte", "uint", "ulong"):
        val: Any = 1001 if "job" in fn else (1 if "id" in fn else 0)
    elif low in ("decimal", "double", "float", "single"):
        val = 10.5
    elif low in ("bool", "boolean"):
        val = False
    elif low in ("datetime", "datetimeoffset"):
        val = "2026-01-15T09:00:00Z"
    elif low == "dateonly":
        val = "2026-01-15"
    elif low == "guid":
        val = "00000000-0000-0000-0000-000000000000"
    elif low == "string":
        if "date" in fn:
            val = "2026-01-15"
        elif "time" in fn:
            val = "09:00"
        elif "email" in fn:
            val = "user@example.com"
        elif "guid" in fn:
            val = "00000000-0000-0000-0000-000000000000"
        elif "key" in fn and "idempotency" in fn:
            val = "client-op-001"
        else:
            val = "string"
    else:
        sub = model_index.get(base)
        if sub and sub.enum_values:
            val = sub.enum_values[0]
        elif sub and sub.fields and depth < 1:
            val = {
                (sf.json_name or sf.name): _sample_value_for_type(sf.type_name, sf.name, model_index, depth + 1)
                for sf in sub.fields[:12]
            }
        else:
            val = {}

    return [val] if is_list else val


def _build_sample_body(body_fields: list[dict[str, Any]], model_index: dict[str, ModelDefinition]) -> str:
    if not body_fields:
        return ""
    sample: dict[str, Any] = {}
    for bf in body_fields[:20]:
        sample[bf["name"]] = _sample_value_for_type(bf["type"], bf["name"], model_index, depth=0)
    return json.dumps(sample, indent=2)


def _join_route(base_route: str, action_route: str, controller_token: str, action_name: str) -> str:
    """Resolve ASP.NET Core class + action route templates into a clean normalized path."""
    act = (action_route or "").strip()
    if act.startswith("~/"):
        full = act[1:]
    elif act.startswith("/"):
        full = act
    else:
        base = (base_route or "").strip().strip("/")
        sub = act.strip("/")
        if base and sub:
            full = f"/{base}/{sub}"
        elif base:
            full = f"/{base}"
        elif sub:
            full = f"/{sub}"
        else:
            full = f"/api/{controller_token}"

    full = re.sub(r"\[controller\]", controller_token, full, flags=re.IGNORECASE)
    full = re.sub(r"\[action\]", action_name, full, flags=re.IGNORECASE)
    full = re.sub(r"//+", "/", full)
    if len(full) > 1 and full.endswith("/"):
        full = full[:-1]
    return full


def _infer_category(rel_path: str, controller_token: str, route: str) -> str:
    low_rel = rel_path.lower().replace("\\", "/")
    low_route = route.lower()
    if "/offline/" in low_rel or low_route.startswith("/api/v2/offline"):
        return "offline-sync"
    if "/scheduler/" in low_rel or low_route.startswith("/api/v2/scheduler"):
        return "job-scheduler"
    if low_route == "/sync" or "datahub" in low_rel:
        return "realtime-cdc-cache"

    # Lookup by filename stem without 'Controller' and by controller token
    file_stem = Path(rel_path).stem.lower()
    file_key = re.sub(r"controller$", "", file_stem)
    token_key = controller_token.lower()
    for key in (token_key, file_key):
        if key in _CONTROLLER_CATEGORY_MAP:
            return _CONTROLLER_CATEGORY_MAP[key]

    # Keyword fallback
    if "job" in low_route or "defect" in low_route:
        return "jobs-field-ops"
    if "auth" in low_route or "login" in low_route or "otp" in low_route or "user" in low_route:
        return "auth-users"
    if "report" in low_route or "form" in low_route:
        return "reports-forms"
    if "stripe" in low_route or "payment" in low_route or "charge" in low_route:
        return "billing-payments"
    return "system-diagnostics"


def _infer_api_group(rel_path: str, route: str) -> str:
    low_rel = rel_path.lower().replace("\\", "/")
    low_route = route.lower()
    if low_route == "/sync":
        return "signalr"
    if "/offline/" in low_rel or low_route.startswith("/api/v2/offline"):
        return "v2-offline"
    if "/scheduler/" in low_rel or low_route.startswith("/api/v2/scheduler"):
        return "v2-scheduler"
    if low_rel.startswith("v2controller/") or low_route.startswith("/api/v2/"):
        return "v2"
    return "v1"


_ACTION_VERB_PHRASES: dict[str, str] = {
    "get": "Retrieves",
    "fetch": "Fetches",
    "load": "Loads",
    "list": "Lists",
    "find": "Finds",
    "search": "Searches",
    "filter": "Filters",
    "query": "Queries",
    "check": "Checks",
    "verify": "Verifies",
    "validate": "Validates",
    "create": "Creates",
    "add": "Adds",
    "insert": "Inserts",
    "register": "Registers",
    "update": "Updates",
    "edit": "Edits",
    "modify": "Modifies",
    "save": "Saves",
    "upsert": "Creates or updates",
    "patch": "Partially updates",
    "delete": "Deletes",
    "remove": "Removes",
    "clear": "Clears",
    "flush": "Flushes",
    "cancel": "Cancels",
    "archive": "Archives",
    "send": "Sends",
    "submit": "Submits",
    "upload": "Uploads",
    "download": "Downloads",
    "export": "Exports",
    "import": "Imports",
    "generate": "Generates",
    "calculate": "Calculates",
    "compute": "Computes",
    "sync": "Syncs",
    "push": "Pushes",
    "pull": "Pulls",
    "prepare": "Prepares",
    "bootstrap": "Loads bootstrap data for",
    "plan": "Plans",
    "schedule": "Schedules",
    "reschedule": "Reschedules",
    "complete": "Completes",
    "close": "Closes",
    "reopen": "Reopens",
    "assign": "Assigns",
    "unassign": "Unassigns",
    "confirm": "Confirms",
    "approve": "Approves",
    "reject": "Rejects",
    "connect": "Connects",
    "disconnect": "Disconnects",
    "link": "Links",
    "unlink": "Unlinks",
    "login": "Authenticates a user for",
    "logout": "Signs out the active session for",
    "refresh": "Refreshes",
    "revoke": "Revokes",
    "reset": "Resets",
    "run": "Executes",
    "execute": "Executes",
    "process": "Processes",
    "trigger": "Triggers",
    "start": "Starts",
    "stop": "Stops",
    "clock": "Records clock event for",
    "encrypt": "Encrypts or decrypts data for",
    "decrypt": "Decrypts data for",
    "log": "Records log entries for",
    "record": "Records",
    "mark": "Marks",
    "set": "Sets",
    "toggle": "Toggles",
}


def _infer_summary(
    http_method: str,
    route: str,
    action_name: str,
    controller_token: str,
    leading_comment: str,
    api_group: str,
    body_schema_name: str,
) -> tuple[str, str]:
    """Generate a clear title and plain-English purpose sentence for an endpoint."""
    readable_action = _camel_to_words(action_name)
    readable_ctrl = _camel_to_words(controller_token)

    title = re.sub(r"\s+Async$", "", readable_action, flags=re.IGNORECASE).strip()
    # Strip redundant leading HTTP method word like 'Post Login' -> 'Login'
    title = re.sub(r"^(Post|Put)\s+(?=[A-Z])", "", title).strip() or title

    if title.lower() in ("get", "post", "put", "patch", "delete", "index", "execute", "run", "handle"):
        seg = [s for s in route.strip("/").split("/") if not s.startswith("{") and s not in ("api", "v2", "offline")]
        tail = _camel_to_words(seg[-1]) if seg else readable_ctrl
        verb_map = {"GET": "Get", "POST": "Submit", "PUT": "Update", "PATCH": "Patch", "DELETE": "Delete"}
        title = f"{verb_map.get(http_method, http_method.title())} {tail}".strip()
    elif title.lower() == "to excel":
        title = "Export to Excel"

    clean_schema = body_schema_name.rstrip("?") if body_schema_name else ""
    group_ctx = {
        "v2-offline": "for the V2 offline mobile app",
        "v2-scheduler": "for Job Scheduler v2",
        "v2": "in myFLO API v2",
        "v1": "in myFLO API v1",
        "signalr": "over the SignalR real-time hub",
    }.get(api_group, "")

    # Only adopt leading source comment when it is a real sentence (at least 4 words)
    if (
        leading_comment
        and len(leading_comment.split()) >= 4
        and not leading_comment.lower().startswith(("todo", "fixme", "hack", "note:", "remove "))
    ):
        summary = _clean_text(leading_comment)
        if not summary.endswith("."):
            summary += "."
        return title, summary

    words = title.split()
    first_low = words[0].lower() if words else ""
    rest_phrase = " ".join(words[1:]).strip()

    if first_low in _ACTION_VERB_PHRASES:
        verb_text = _ACTION_VERB_PHRASES[first_low]
        subject = rest_phrase or readable_ctrl or "the resource"
        summary = f"{verb_text} {subject} {group_ctx}."
    else:
        subject = title or readable_ctrl or "resource"
        if http_method == "GET":
            summary = f"Retrieves {subject} {group_ctx}."
        elif http_method == "POST":
            summary = f"Submits {subject} {group_ctx}."
        elif http_method == "PUT":
            summary = f"Updates {subject} {group_ctx}."
        elif http_method == "PATCH":
            summary = f"Partially updates {subject} {group_ctx}."
        elif http_method == "DELETE":
            summary = f"Deletes {subject} {group_ctx}."
        else:
            summary = f"Handles {http_method} requests for {subject} {group_ctx}."

    if clean_schema and clean_schema.lower() not in ("object", "string", "jobject"):
        summary = summary.rstrip(".") + f" using `{clean_schema}`."

    return title, _clean_text(re.sub(r"\s+", " ", summary))


def _detect_response_info(method_body: str) -> tuple[str, list[int]]:
    """Infer response envelope shape and returned HTTP status codes from a C# action body."""
    codes: set[int] = set()
    if re.search(r"\bOk\s*\(", method_body) or re.search(r"\bFile\s*\(", method_body) or re.search(r"\bContent\s*\(", method_body):
        codes.add(200)
    if re.search(r"\bCreated(?:AtAction|AtRoute)?\s*\(|Status201Created", method_body):
        codes.add(201)
    if re.search(r"\bAccepted\s*\(|Status202Accepted", method_body):
        codes.add(202)
    if re.search(r"\bNoContent\s*\(|Status204NoContent", method_body):
        codes.add(204)
    if re.search(r"Status304NotModified", method_body):
        codes.add(304)
    if re.search(r"\bBadRequest\s*\(|BadRequestException|Status400BadRequest", method_body):
        codes.add(400)
    if re.search(r"\bUnauthorized\s*\(|UnauthorizedException|UnauthorizedAccessException|Status401Unauthorized", method_body):
        codes.add(401)
    if re.search(r"\bForbid\s*\(|Status403Forbidden", method_body):
        codes.add(403)
    if re.search(r"\bNotFound\s*\(|NotFoundException|Status404NotFound", method_body):
        codes.add(404)
    if re.search(r"\bConflict\s*\(|Status409Conflict", method_body):
        codes.add(409)
    if not codes:
        codes.add(200)

    if "APIResponseModel" in method_body:
        shape = "APIResponseModel JSON (`{ status, message, data }`)"
    elif re.search(r"\bFile\s*\(", method_body):
        if "application/json" in method_body:
            shape = "Raw JSON payload (supports gzip compression)"
        elif "spreadsheet" in method_body or "excel" in method_body.lower() or ".xlsx" in method_body.lower():
            shape = "Binary Excel spreadsheet file (.xlsx)"
        elif "application/pdf" in method_body:
            shape = "Binary PDF document"
        elif "image/" in method_body:
            shape = "Binary image stream"
        else:
            shape = "Binary file stream"
    elif "ConvertDataTabletoJSON" in method_body:
        shape = "JSON array serialized from SQL DataTable"
    else:
        shape = "JSON response"
    return shape, sorted(codes)


def _detect_headers_and_notes(
    method_body: str,
    inherits_v2_base: bool,
    auth_mode: str,
    api_group: str,
    existing_header_names: set[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Detect required/optional HTTP headers and practical usage notes from method body."""
    headers: list[dict[str, Any]] = []
    seen = {h.lower() for h in existing_header_names}
    notes: list[str] = []

    if auth_mode == "jwt" and "authorization" not in seen:
        headers.append(
            {
                "name": "Authorization",
                "in": "header",
                "type": "string",
                "required": True,
                "default": "",
                "description": "JWT Bearer access token (`Bearer <token>` with `token_type=access`).",
            }
        )
        seen.add("authorization")
    elif auth_mode == "custom_auth" and "authorization" not in seen:
        headers.append(
            {
                "name": "Authorization",
                "in": "header",
                "type": "string",
                "required": True,
                "default": "",
                "description": "Authenticated user token validated by custom MyfloAPI authorization filter.",
            }
        )
        seen.add("authorization")

    uses_system_id = (
        (inherits_v2_base and bool(re.search(r"\b(SystemID|RequireSystemId|RequireIdentity|AuthorizeRequestAsync)\b", method_body)))
        or bool(re.search(r'Headers\s*\[\s*"X-System-ID"\s*\]|TryGetValue\s*\(\s*"X-System-ID"', method_body, re.IGNORECASE))
    )
    if uses_system_id and "x-system-id" not in seen:
        headers.append(
            {
                "name": "X-System-ID",
                "in": "header",
                "type": "string",
                "required": True,
                "default": "",
                "description": "Target myFLO tenant system ID (resolved to tenant SQL database connection).",
            }
        )
        seen.add("x-system-id")

    # Detect additional Request.Headers["..."] or TryGetValue("...") reads (header names only, never secret values)
    for hm in re.finditer(
        r'Request\.Headers(?:\s*\[\s*"([A-Za-z0-9_-]+)"\s*\]|\.TryGetValue\s*\(\s*"([A-Za-z0-9_-]+)")',
        method_body,
    ):
        h_name = hm.group(1) or hm.group(2)
        if not h_name or h_name.lower() in seen:
            continue
        seen.add(h_name.lower())
        desc_map = {
            "idempotency-key": "Client-generated idempotency key to prevent duplicate writes on retry.",
            "if-none-match": "Previously received ETag; returns 304 Not Modified when unchanged.",
            "accept-encoding": "Set to `gzip` to receive compressed response payload.",
            "stripe-signature": "Stripe webhook HMAC signature header used to verify payload authenticity.",
            "x-api-key": "API key header required by this endpoint.",
            "x-refresh-token": "Refresh token header used to issue a new access token.",
        }
        headers.append(
            {
                "name": h_name,
                "in": "header",
                "type": "string",
                "required": h_name.lower() in ("x-system-id", "stripe-signature", "x-api-key"),
                "default": "",
                "description": desc_map.get(h_name.lower(), f"Custom request header `{h_name}` read by the controller."),
            }
        )

    if api_group == "v2-scheduler" and "IsEnetsaUserAsync" in method_body or "AuthorizeRequestAsync" in method_body:
        notes.append("Restricted to authorized `enetsa` users (returns 403 Forbidden for other accounts).")
    if "If-None-Match" in method_body or "ETag" in method_body:
        notes.append("Supports conditional caching with `ETag` and `If-None-Match` (returns 304 when unchanged).")
    if "deduplicated" in method_body or "Idempotency" in method_body:
        notes.append("Idempotent mutation: safely retries using client operation or idempotency key without creating duplicates.")
    if "X-refresh-token" in method_body and "Cookies" in method_body:
        notes.append("Reads or sets the `X-refresh-token` cookie for token rotation.")
    if re.search(r"\bIFormFile\b", method_body) or "Request.Form" in method_body:
        notes.append("Send request as `multipart/form-data`.")

    return headers, notes


def _build_curl_example(
    http_method: str,
    route: str,
    params: list[dict[str, Any]],
    sample_body: str,
    is_multipart: bool = False,
) -> str:
    """Build a clean copy-ready cURL example using placeholder base URL and values."""
    if http_method == "SIGNALR":
        return (
            "# Connect with a SignalR client using JWT Bearer + X-System-ID header\n"
            f"# Hub URL: https://<api-host>{route}?lastSync=<base64-10byte-lsn>"
        )

    url_path = re.sub(r"\{(\w+)(?::[^}]+)?\}", r"<\1>", route)
    query_params = [p for p in params if p.get("in") == "query"]
    if query_params:
        qs = "&".join(f"{p['name']}=<{p['name']}>" for p in query_params[:6])
        url_path = f"{url_path}?{qs}"

    lines = [f'curl -X {http_method} "https://<api-host>{url_path}" \\']
    header_params = [p for p in params if p.get("in") == "header"]
    for hp in header_params:
        if hp["name"].lower() == "authorization":
            lines.append('  -H "Authorization: Bearer <access_token>" \\')
        elif hp["name"].lower() == "x-system-id":
            lines.append('  -H "X-System-ID: <system_id>" \\')
        else:
            lines.append(f'  -H "{hp["name"]}: <value>" \\')

    if is_multipart:
        form_params = [p for p in params if p.get("in") == "form"]
        for fp in form_params:
            if "file" in fp.get("type", "").lower():
                lines.append(f'  -F "{fp["name"]}=@/path/to/file" \\')
            else:
                lines.append(f'  -F "{fp["name"]}=<value>" \\')
    elif sample_body:
        lines.append('  -H "Content-Type: application/json" \\')
        lines.append(f"  -d '{sample_body}'")
        return "\n".join(lines)

    # Strip trailing backslash on last line
    if lines and lines[-1].endswith(" \\"):
        lines[-1] = lines[-1][:-2]
    return "\n".join(lines)


def _extract_method_parameters(
    params_raw: str,
    route: str,
    method_body: str,
    http_method: str,
    model_index: dict[str, ModelDefinition],
) -> tuple[list[dict[str, Any]], str, list[dict[str, Any]], bool]:
    """Parse C# action parameters into structured route/query/header/form/body descriptors."""
    route_param_map: dict[str, tuple[str, bool]] = {}
    for rm in re.finditer(r"\{(\w+)(?::([^}?]+))?(\?)?\}", route):
        r_name = rm.group(1)
        r_constraint = rm.group(2) or "string"
        r_opt = bool(rm.group(3))
        route_param_map[r_name.lower()] = (r_constraint, r_opt)

    params: list[dict[str, Any]] = []
    body_schema_name = ""
    body_fields: list[dict[str, Any]] = []
    is_multipart = False
    seen_param_keys: set[tuple[str, str]] = set()

    for raw_p in _split_top_level(params_raw, ","):
        p_text = raw_p.strip()
        if not p_text:
            continue
        # Extract leading attributes on parameter (e.g. [FromQuery(Name="x"), BindRequired])
        attr_blocks: list[str] = []
        rest = p_text
        while rest.startswith("["):
            depth = 0
            end_i = -1
            for idx, ch in enumerate(rest):
                if ch == "[":
                    depth += 1
                elif ch == "]":
                    depth -= 1
                    if depth == 0:
                        end_i = idx
                        break
            if end_i == -1:
                break
            inner = rest[1:end_i]
            for item in _split_top_level(inner, ","):
                if item.strip():
                    attr_blocks.append(item.strip())
            rest = rest[end_i + 1 :].strip()

        # Parse optional default value
        default_val = ""
        eq_parts = _split_top_level(rest, "=")
        decl_part = eq_parts[0].strip()
        if len(eq_parts) > 1:
            default_val = "=".join(eq_parts[1:]).strip()

        # Split type and parameter name (last token is param name)
        m_decl = re.match(r"^(?:params\s+|ref\s+|out\s+|in\s+)?(.+?)\s+@?(\w+)$", decl_part)
        if not m_decl:
            continue
        cs_type = _short_type_name(m_decl.group(1).strip())
        param_name = m_decl.group(2).strip()
        base_type, is_nullable, _ = _unwrap_type(cs_type)

        if base_type.lower() in _IGNORED_PARAM_TYPES:
            continue

        # Determine source attribute
        explicit_source = ""
        explicit_name = ""
        bind_required = False
        skip_param = False
        for a in attr_blocks:
            a_name, a_args = _parse_attr(a)
            if a_name == "FromServices":
                skip_param = True
                break
            elif a_name == "FromRoute":
                explicit_source = "route"
                explicit_name = _extract_named_string_arg(a_args, "Name") or _extract_first_string_literal(a_args)
            elif a_name == "FromQuery":
                explicit_source = "query"
                explicit_name = _extract_named_string_arg(a_args, "Name") or _extract_first_string_literal(a_args)
            elif a_name == "FromHeader":
                explicit_source = "header"
                explicit_name = _extract_named_string_arg(a_args, "Name") or _extract_first_string_literal(a_args)
            elif a_name == "FromBody":
                explicit_source = "body"
            elif a_name == "FromForm":
                explicit_source = "form"
                explicit_name = _extract_named_string_arg(a_args, "Name") or _extract_first_string_literal(a_args)
            elif a_name in ("Required", "BindRequired"):
                bind_required = True

        if skip_param:
            continue

        wire_name = explicit_name or param_name

        if _is_file_type(cs_type) or explicit_source == "form":
            is_multipart = True
            source = "form"
            if not _is_primitive_type(cs_type) and not _is_file_type(cs_type):
                # Form-bound DTO: expand fields as form fields
                expanded = _expand_model_fields(cs_type, model_index)
                if expanded:
                    for ef in expanded:
                        k = ("form", ef["name"].lower())
                        if k in seen_param_keys:
                            continue
                        seen_param_keys.add(k)
                        params.append(
                            {
                                "name": ef["name"],
                                "in": "form",
                                "type": ef["type"],
                                "required": bool(ef["required"]),
                                "default": ef.get("default", ""),
                                "description": ef.get("description") or f"Form field from `{base_type}`.",
                            }
                        )
                    continue
        elif explicit_source:
            source = explicit_source
        elif wire_name.lower() in route_param_map or param_name.lower() in route_param_map:
            source = "route"
        elif not _is_primitive_type(cs_type) and http_method in ("POST", "PUT", "PATCH", "DELETE"):
            source = "body"
        else:
            source = "query"

        if source == "body":
            body_schema_name = cs_type
            body_fields = _expand_model_fields(cs_type, model_index)
            k = ("body", wire_name.lower())
            if k not in seen_param_keys:
                seen_param_keys.add(k)
                params.append(
                    {
                        "name": wire_name,
                        "in": "body",
                        "type": cs_type,
                        "required": (not is_nullable and not default_val) or bind_required,
                        "default": default_val,
                        "description": (
                            f"JSON request body (`{cs_type}` with {len(body_fields)} field(s))."
                            if body_fields
                            else f"JSON request body (`{cs_type}`)."
                        ),
                    }
                )
            continue

        is_req = bind_required or (source == "route" and not route_param_map.get(wire_name.lower(), ("", False))[1])
        if source == "query" and not default_val and not is_nullable and base_type.lower() not in ("string", "object"):
            is_req = True

        # Add enum hint if parameter type is an enum
        desc = ""
        sub_model = model_index.get(base_type)
        if sub_model and sub_model.enum_values:
            desc = "Allowed values: " + ", ".join(sub_model.enum_values[:12])
        elif source == "route":
            desc = f"URL path parameter `{wire_name}`."
        elif source == "form" and _is_file_type(cs_type):
            desc = "Uploaded file payload (`multipart/form-data`)."
        else:
            desc = f"Query parameter `{wire_name}`." if source == "query" else f"Parameter `{wire_name}`."

        k = (source, wire_name.lower())
        if k not in seen_param_keys:
            seen_param_keys.add(k)
            params.append(
                {
                    "name": wire_name,
                    "in": source,
                    "type": cs_type,
                    "required": bool(is_req),
                    "default": default_val,
                    "description": _clean_text(desc),
                }
            )

    # Also detect route placeholders not bound to a C# method parameter
    for r_low, (r_constraint, r_opt) in route_param_map.items():
        if ("route", r_low) not in seen_param_keys:
            # Recover original casing from route
            m_orig = re.search(rf"\{{({r_low})(?::[^}}]+)?\}}", route, re.IGNORECASE)
            orig_name = m_orig.group(1) if m_orig else r_low
            params.insert(
                0,
                {
                    "name": orig_name,
                    "in": "route",
                    "type": r_constraint,
                    "required": not r_opt,
                    "default": "",
                    "description": f"URL path parameter `{orig_name}`.",
                },
            )
            seen_param_keys.add(("route", r_low))

    # Detect manual Request.Query["key"] reads in method body
    for qm in re.finditer(r'Request\.Query\s*\[\s*"([A-Za-z0-9_-]+)"\s*\]', method_body):
        q_name = qm.group(1)
        if ("query", q_name.lower()) not in seen_param_keys:
            seen_param_keys.add(("query", q_name.lower()))
            params.append(
                {
                    "name": q_name,
                    "in": "query",
                    "type": "string",
                    "required": False,
                    "default": "",
                    "description": f"Query parameter `{q_name}` read from Request.Query.",
                }
            )

    return params, body_schema_name, body_fields, is_multipart


def _scan_signalr_hubs(project_root: Path, model_index: dict[str, ModelDefinition]) -> list[dict[str, Any]]:
    """Inspect SignalR Hub classes (such as DataHub mapped to /sync)."""
    items: list[dict[str, Any]] = []
    hub_file = project_root / "Helpers" / "DataHub.cs"
    if not hub_file.is_file():
        return items

    raw = hub_file.read_text(encoding="utf-8", errors="replace")
    stripped = _strip_cs_comments(raw)
    rel = hub_file.relative_to(project_root).as_posix()

    # Document connection handshake endpoint
    connect_params = [
        {
            "name": "Authorization",
            "in": "header",
            "type": "string",
            "required": True,
            "default": "",
            "description": "JWT Bearer access token (`Bearer <token>`).",
        },
        {
            "name": "X-System-ID",
            "in": "header",
            "type": "string",
            "required": True,
            "default": "",
            "description": "Target myFLO tenant system ID. Connection is aborted if missing.",
        },
        {
            "name": "lastSync",
            "in": "query",
            "type": "string",
            "required": False,
            "default": "",
            "description": "Base64-encoded 10-byte SQL Server CDC LSN for catch-up sync on connect.",
        },
    ]
    items.append(
        {
            "slug": "signalr-sync-connect",
            "http_method": "SIGNALR",
            "route": "/sync",
            "title": "DataHub Real-Time Sync Connection",
            "category": "realtime-cdc-cache",
            "api_group": "signalr",
            "controller_name": "DataHub",
            "action_name": "OnConnectedAsync",
            "source_file": rel,
            "auth_mode": "jwt",
            "summary": "Establishes a SignalR WebSocket connection, joins user/department/job broadcast groups, and replays missed CDC changes when lastSync is provided.",
            "usage_notes": "Emits `Connected` event with `{ message, connectionId }` after joining tenant, department, user, and assigned-job SignalR groups.",
            "params": connect_params,
            "body_schema_name": "",
            "body_fields": [],
            "sample_request": "",
            "response_shape": "SignalR event stream (`Connected` + live CDC change broadcasts)",
            "status_codes": [101, 401],
            "curl_example": _build_curl_example("SIGNALR", "/sync", connect_params, ""),
            "tags": ["signalr", "websocket", "cdc", "realtime", "sync"],
            "is_deprecated": False,
        }
    )

    # Also capture public hub invoke methods on DataHub
    hub_cls = re.search(r"\bpublic\s+class\s+DataHub\s*:\s*Hub\s*\{", stripped)
    if hub_cls:
        open_idx = hub_cls.end() - 1
        close_idx = _find_matching_brace(stripped, open_idx)
        body = stripped[open_idx + 1 : close_idx]
        method_pat = re.compile(
            r"\bpublic\s+(?:async\s+)?(?:Task(?:<[^>]+>)?|void|[\w<>?]+)\s+(\w+)\s*\(([^)]*)\)\s*\{",
            re.S,
        )
        for mm in method_pat.finditer(body):
            m_name = mm.group(1)
            if m_name in ("DataHub", "OnConnectedAsync", "OnDisconnectedAsync"):
                continue
            m_params_raw = mm.group(2)
            m_open = mm.end() - 1
            m_close = _find_matching_brace(body, m_open)
            m_body = body[m_open + 1 : m_close]
            parsed_params: list[dict[str, Any]] = []
            for rp in _split_top_level(m_params_raw, ","):
                pm = re.match(r"^(?:\[[^\]]+\]\s*)*(.+?)\s+@?(\w+)(?:\s*=\s*(.+))?$", rp.strip())
                if pm:
                    t = _short_type_name(pm.group(1).strip())
                    n = pm.group(2).strip()
                    d = (pm.group(3) or "").strip()
                    parsed_params.append(
                        {
                            "name": n,
                            "in": "hub_arg",
                            "type": t,
                            "required": not d,
                            "default": d,
                            "description": f"SignalR hub method argument `{n}`.",
                        }
                    )
            slug = f"signalr-sync-{re.sub(r'[^a-z0-9]+', '-', m_name.lower()).strip('-')}"
            items.append(
                {
                    "slug": slug,
                    "http_method": "SIGNALR",
                    "route": f"/sync#{m_name}",
                    "title": f"DataHub: {_camel_to_words(m_name)}",
                    "category": "realtime-cdc-cache",
                    "api_group": "signalr",
                    "controller_name": "DataHub",
                    "action_name": m_name,
                    "source_file": rel,
                    "auth_mode": "jwt",
                    "summary": f"Invokes SignalR hub method `{m_name}` on `/sync`.",
                    "usage_notes": "Invoke over an authenticated SignalR `/sync` hub connection.",
                    "params": parsed_params,
                    "body_schema_name": "",
                    "body_fields": [],
                    "sample_request": "",
                    "response_shape": "SignalR hub invocation response",
                    "status_codes": [200],
                    "curl_example": f"// SignalR client call\nawait connection.invoke('{m_name}', ...);",
                    "tags": ["signalr", "hub", "realtime", m_name.lower()],
                    "is_deprecated": False,
                }
            )
    return items


def _make_unique_slug(http_method: str, route: str, action_name: str, used: set[str]) -> str:
    clean_route = re.sub(r"\{(\w+)(?::[^}]+)?\}", r"\1", route.lower())
    base = re.sub(r"[^a-z0-9]+", "-", f"{http_method.lower()}-{clean_route}").strip("-")
    base = base[:105] or f"{http_method.lower()}-{action_name.lower()}"
    if base not in used:
        used.add(base)
        return base
    alt = re.sub(r"[^a-z0-9]+", "-", f"{base}-{action_name.lower()}").strip("-")[:115]
    if alt not in used:
        used.add(alt)
        return alt
    idx = 2
    while f"{alt}-{idx}" in used:
        idx += 1
    final = f"{alt}-{idx}"
    used.add(final)
    return final


def scan_csharp_api_project(source_dir: str | Path) -> dict[str, Any]:
    """Scan an ASP.NET Core C# API project folder and return categorized endpoint specs."""
    root = Path(source_dir).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"API source directory does not exist: {root}")

    # Support pointing either at repo root (C:\myFloAPI) or project root (C:\myFloAPI\MyfloAPI)
    project_root = root
    if not (project_root / "Controllers").is_dir() and not (project_root / "V2Controller").is_dir():
        nested = root / "MyfloAPI"
        if (nested / "Controllers").is_dir() or (nested / "V2Controller").is_dir():
            project_root = nested
        else:
            raise ValueError(
                f"Could not find Controllers or V2Controller folder inside {root}."
            )

    model_index = _build_model_index(project_root)

    ctrl_files: list[Path] = []
    for sub in ("Controllers", "V2Controller"):
        d = project_root / sub
        if d.is_dir():
            ctrl_files.extend(sorted(d.rglob("*.cs")))

    # Pass 1: discover base controller classes and their class-level [Route] / [Authorize]
    class_route_map: dict[str, str] = {}
    class_auth_map: dict[str, str] = {}
    class_parent_map: dict[str, str] = {}

    cls_decl_pat = re.compile(
        r"\bpublic\s+(?:sealed\s+|abstract\s+|partial\s+)*class\s+(\w+)\s*(?::\s*([^{]+))?\s*\{",
        re.S,
    )

    parsed_files: list[tuple[Path, str, str, dict[int, str]]] = []
    for cf in ctrl_files:
        raw = cf.read_text(encoding="utf-8", errors="replace")
        stripped = _strip_cs_comments(raw)
        rel = cf.relative_to(project_root).as_posix()
        comment_map = _extract_leading_comment_map(raw)
        parsed_files.append((cf, rel, stripped, comment_map))

        for cm in cls_decl_pat.finditer(stripped):
            cls_name = cm.group(1)
            bases = [
                _short_type_name(b.strip()).split("<")[0]
                for b in _split_top_level(cm.group(2) or "", ",")
                if b.strip()
            ]
            parent = bases[0] if bases else ""
            attrs = _extract_attr_blocks_before(stripped, cm.start())
            c_route = ""
            c_auth = ""
            for a in attrs:
                a_name, a_args = _parse_attr(a)
                if a_name == "Route":
                    c_route = _extract_first_string_literal(a_args)
                elif a_name == "Authorize":
                    c_auth = "jwt"
                elif a_name == "AllowAnonymous":
                    c_auth = "anonymous"
            class_parent_map[cls_name] = parent
            if c_route:
                class_route_map[cls_name] = c_route
            if c_auth:
                class_auth_map[cls_name] = c_auth

    def _resolve_inherited_route(cls_name: str) -> str:
        cur = cls_name
        seen_c: set[str] = set()
        while cur and cur not in seen_c:
            seen_c.add(cur)
            if cur in class_route_map:
                return class_route_map[cur]
            cur = class_parent_map.get(cur, "")
        return ""

    def _resolve_inherited_auth(cls_name: str) -> str:
        cur = cls_name
        seen_c: set[str] = set()
        while cur and cur not in seen_c:
            seen_c.add(cur)
            if cur in class_auth_map:
                return class_auth_map[cur]
            cur = class_parent_map.get(cur, "")
        return "anonymous"

    def _inherits_from(cls_name: str, target_base: str) -> bool:
        cur = cls_name
        seen_c: set[str] = set()
        while cur and cur not in seen_c:
            seen_c.add(cur)
            if cur == target_base:
                return True
            cur = class_parent_map.get(cur, "")
        return False

    # Pass 2: extract every action endpoint from every concrete controller class
    endpoints: list[dict[str, Any]] = []
    used_slugs: set[str] = set()
    controllers_scanned = 0

    http_verb_map = {
        "HttpGet": "GET",
        "HttpPost": "POST",
        "HttpPut": "PUT",
        "HttpPatch": "PATCH",
        "HttpDelete": "DELETE",
        "HttpHead": "HEAD",
        "HttpOptions": "OPTIONS",
    }

    action_pat = re.compile(
        r"\bpublic\s+(?:async\s+)?(?:virtual\s+|override\s+|new\s+)*"
        r"([\w.<>?\[\],\s]+?)\s+(\w+)\s*\(([^)]*)\)\s*\{",
        re.S,
    )

    for cf, rel, stripped, comment_map in parsed_files:
        uses_custom_auth_ns = "using MyfloAPI.Authorization;" in stripped
        for cm in cls_decl_pat.finditer(stripped):
            cls_name = cm.group(1)
            cls_attrs = _extract_attr_blocks_before(stripped, cm.start())
            attr_names = {_parse_attr(a)[0] for a in cls_attrs}
            is_controller = (
                "ApiController" in attr_names
                or _inherits_from(cls_name, "ControllerBase")
                or _inherits_from(cls_name, "Controller")
                or _inherits_from(cls_name, "V2ControllerBase")
                or _inherits_from(cls_name, "JobControllerBase")
            )
            if not is_controller or cls_name in ("V2ControllerBase", "JobControllerBase"):
                continue

            controllers_scanned += 1
            open_idx = cm.end() - 1
            close_idx = _find_matching_brace(stripped, open_idx)
            cls_body = stripped[open_idx + 1 : close_idx]
            cls_body_line_offset = stripped[: open_idx + 1].count("\n")

            controller_token = re.sub(r"Controller$", "", cls_name)
            base_route = _resolve_inherited_route(cls_name)
            cls_auth = _resolve_inherited_auth(cls_name)
            inherits_v2 = _inherits_from(cls_name, "V2ControllerBase")
            cls_obsolete = "Obsolete" in attr_names

            for am in action_pat.finditer(cls_body):
                ret_type = am.group(1).strip()
                action_name = am.group(2).strip()
                params_raw = am.group(3)
                if action_name == cls_name or ret_type in ("class", "struct", "interface", "enum"):
                    continue

                m_attrs = _extract_attr_blocks_before(cls_body, am.start())
                if not m_attrs:
                    continue

                # Determine HTTP verbs + route templates on this method
                verb_templates: list[tuple[str, str]] = []
                explicit_routes: list[str] = []
                m_auth = cls_auth
                m_deprecated = cls_obsolete

                for a in m_attrs:
                    a_name, a_args = _parse_attr(a)
                    if a_name in http_verb_map:
                        tpl = _extract_first_string_literal(a_args) or _extract_named_string_arg(a_args, "Template")
                        verb_templates.append((http_verb_map[a_name], tpl))
                    elif a_name == "Route":
                        tpl = _extract_first_string_literal(a_args) or _extract_named_string_arg(a_args, "Template")
                        explicit_routes.append(tpl)
                    elif a_name == "Authorize":
                        if "MyfloAPI.Authorization" in a or (uses_custom_auth_ns and "Microsoft.AspNetCore.Authorization" not in stripped):
                            m_auth = "custom_auth"
                        else:
                            m_auth = "jwt"
                    elif a_name == "AllowAnonymous":
                        m_auth = "anonymous"
                    elif a_name == "Obsolete":
                        m_deprecated = True

                if not verb_templates:
                    continue

                m_open = am.end() - 1
                m_close = _find_matching_brace(cls_body, m_open)
                method_body = cls_body[m_open + 1 : m_close]

                # Locate leading comment from raw file (check method line and preceding attribute lines)
                method_line = cls_body_line_offset + cls_body[: am.start()].count("\n") + 1
                leading_comment = ""
                for probe in range(max(1, method_line - 6), method_line + 1):
                    if probe in comment_map:
                        leading_comment = comment_map[probe]
                        break

                # Combine verb templates with any separate [Route("...")] attributes
                resolved_pairs: list[tuple[str, str]] = []
                for verb, tpl in verb_templates:
                    if tpl:
                        resolved_pairs.append((verb, tpl))
                    elif explicit_routes:
                        for er in explicit_routes:
                            resolved_pairs.append((verb, er))
                    else:
                        resolved_pairs.append((verb, ""))

                for http_method, act_tpl in resolved_pairs:
                    route = _join_route(base_route, act_tpl, controller_token, action_name)
                    api_group = _infer_api_group(rel, route)
                    category = _infer_category(rel, controller_token, route)

                    params, body_schema_name, body_fields, is_multipart = _extract_method_parameters(
                        params_raw, route, method_body, http_method, model_index
                    )
                    existing_headers = {p["name"] for p in params if p.get("in") == "header"}
                    inferred_headers, extra_notes = _detect_headers_and_notes(
                        method_body, inherits_v2, m_auth, api_group, existing_headers
                    )
                    all_params = inferred_headers + params

                    response_shape, status_codes = _detect_response_info(method_body)
                    sample_body = _build_sample_body(body_fields, model_index)
                    curl_example = _build_curl_example(
                        http_method, route, all_params, sample_body, is_multipart=is_multipart
                    )
                    title, summary = _infer_summary(
                        http_method,
                        route,
                        action_name,
                        controller_token,
                        leading_comment,
                        api_group,
                        body_schema_name,
                    )

                    # Build useful tags
                    tags: list[str] = []
                    for candidate in (
                        api_group,
                        category,
                        controller_token.lower(),
                        http_method.lower(),
                        "auth" if m_auth != "anonymous" else "public",
                    ):
                        c = candidate.strip().lower()
                        if c and c not in tags:
                            tags.append(c)

                    usage_notes = " ".join(extra_notes)
                    if not usage_notes:
                        if m_auth == "jwt":
                            usage_notes = "Requires a valid JWT access token in the Authorization header."
                        elif m_auth == "custom_auth":
                            usage_notes = "Protected by the custom MyfloAPI authorization attribute."
                        else:
                            usage_notes = "No [Authorize] attribute on action; verify tenant or key validation inside the handler before calling."

                    slug = _make_unique_slug(http_method, route, action_name, used_slugs)
                    endpoints.append(
                        {
                            "slug": slug,
                            "http_method": http_method,
                            "route": route,
                            "title": title,
                            "category": category,
                            "api_group": api_group,
                            "controller_name": cls_name,
                            "action_name": action_name,
                            "source_file": rel,
                            "auth_mode": m_auth,
                            "summary": summary,
                            "usage_notes": _clean_text(usage_notes),
                            "params": all_params,
                            "body_schema_name": body_schema_name,
                            "body_fields": body_fields,
                            "sample_request": sample_body,
                            "response_shape": response_shape,
                            "status_codes": status_codes,
                            "curl_example": curl_example,
                            "tags": tags,
                            "is_deprecated": m_deprecated,
                        }
                    )

    # Append SignalR Hub endpoints
    endpoints.extend(_scan_signalr_hubs(project_root, model_index))

    # Deterministic sort by category order, api_group, route, http_method
    cat_order = {c["slug"]: c["sort_order"] for c in API_CATEGORIES}
    group_order = {"v2": 1, "v2-offline": 2, "v2-scheduler": 3, "v1": 4, "signalr": 5}
    endpoints.sort(
        key=lambda e: (
            cat_order.get(e["category"], 999),
            group_order.get(e["api_group"], 99),
            e["route"].lower(),
            e["http_method"],
        )
    )

    return {
        "version": 1,
        "source_name": project_root.name,
        "controllers_scanned": controllers_scanned,
        "models_indexed": len(model_index),
        "endpoints_count": len(endpoints),
        "categories": API_CATEGORIES,
        "items": endpoints,
    }
