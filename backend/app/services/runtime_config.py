# Gene - Dec 21, 2026: Super Admin environment & file location config catalog with DB-backed runtime overrides
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sqlite3
from typing import Any
from urllib.parse import urlsplit

from ..config import BASE_DIR, ENV_ONLY_SECRET_KEYS, Settings, get_settings
from ..database import utc_now_iso
from .email_service import is_valid_email


@dataclass(frozen=True)
class EnvConfigSpec:
    env_key: str
    category: str
    label: str
    description: str
    db_key: str | None = None
    value_type: str = "text"  # text | path | bool | select | int | url | email
    editable: bool = True
    is_secret: bool = False
    is_dir: bool = True
    options: tuple[str, ...] = ()
    min_val: int | None = None
    max_val: int | None = None
    restart_required: bool = False


ENV_CONFIG_SPECS: tuple[EnvConfigSpec, ...] = (
    # File Locations & Database Map
    EnvConfigSpec(
        env_key="MYFLO_UNIPAAS_SOURCE_DIR",
        db_key="schema_source_dir",
        category="File Locations & Database Map",
        label="Default uniPaaS Source Folder",
        description="Default folder containing DataSources.xml and Prg_*.xml for Database Map scans.",
        value_type="path",
        is_dir=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_SCHEMA_SCAN_ROOT",
        db_key="schema_scan_root",
        category="File Locations & Database Map",
        label="Allowed Database Map Scan Root",
        description="Allowlisted root folder for Database Map XML scanning (enables scanning in production).",
        value_type="path",
        is_dir=True,
    ),
    # EnvConfigSpec(
    #     env_key="MYFLO_SCHEMA_SCANNER_BIN",
    #     db_key="schema_scanner_bin",
    #     category="File Locations & Database Map",
    #     label="Rust Scanner Executable",
    #     description="Full path to unipaas-scanner.exe (leave blank to use bundled tools/unipaas-scanner/target/release binary).",
    #     value_type="path",
    #     is_dir=False,
    # ),
    # Gene - Dec, 25, 2026: keep scanner binary path read-only (.env only) so web sessions cannot change executables
    EnvConfigSpec(
        env_key="MYFLO_SCHEMA_SCANNER_BIN",
        category="File Locations & Database Map",
        label="Rust Scanner Executable",
        description="Full path to unipaas-scanner.exe (.env only; leave blank to use bundled binary; restart required).",
        value_type="path",
        editable=False,
        is_dir=False,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_SCHEMA_SQL_SERVER",
        db_key="schema_sql_server",
        category="File Locations & Database Map",
        label="Default SQL Server Host",
        description="Default SQL Server hostname or instance for Database Map metadata sync.",
        value_type="text",
    ),
    EnvConfigSpec(
        env_key="MYFLO_SCHEMA_SQL_DATABASE",
        db_key="schema_sql_database",
        category="File Locations & Database Map",
        label="Default SQL Database",
        description="Default SQL Server database name for Database Map metadata sync.",
        value_type="text",
    ),
    EnvConfigSpec(
        env_key="MYFLO_IMPORT_SCAN_ROOT",
        db_key="import_scan_root",
        category="File Locations & Database Map",
        label="Allowed Document Import Folder",
        description="Allowlisted root folder for Upload & Convert local folder scanning (enables folder scan in production).",
        value_type="path",
        is_dir=True,
    ),
    # Banner & App Runtime
    EnvConfigSpec(
        env_key="MYFLO_STAGING_BANNER",
        db_key="staging_banner",
        category="Banner & App Runtime",
        label="Staging Banner Enabled",
        description="Override whether the top staging/test notice banner is shown (blank = auto from MYFLO_APP_ENV).",
        value_type="select",
        options=("", "true", "false"),
    ),
    EnvConfigSpec(
        env_key="MYFLO_STAGING_BANNER_TEXT",
        db_key="staging_banner_text",
        category="Banner & App Runtime",
        label="Staging Banner Message",
        description="Custom text shown inside the staging/test notice banner.",
        value_type="text",
    ),
    EnvConfigSpec(
        env_key="MYFLO_SEED_DEMO_DATA",
        db_key="seed_demo_data",
        category="Banner & App Runtime",
        label="Seed Demo Data",
        description="Whether starter sample guides are seeded on an empty database (blank = auto).",
        value_type="select",
        options=("", "true", "false"),
    ),
    EnvConfigSpec(
        env_key="MYFLO_PUBLIC_BASE_URL",
        db_key="public_base_url",
        category="Banner & App Runtime",
        label="Public Site URL",
        description="Base URL used in emailed links (e.g. https://help.myflo.com.au).",
        value_type="url",
    ),
    # Gene - Dec 26, 2026: Allow Super Admin runtime override of upstream WebBrokerMonitorV2 URL
    EnvConfigSpec(
        env_key="MYFLO_BROKER_MONITOR_URL",
        db_key="broker_monitor_url",
        category="Banner & App Runtime",
        label="Broker Monitor Upstream URL",
        description="Base URL for the internal WebBrokerMonitorV2 service proxied by Broker Monitor (e.g. http://192.168.100.70:58801).",
        value_type="url",
    ),
    # Gene - Dec 30, 2026: Optional Super Admin toggle and target base URL for API Reference Try-It console
    EnvConfigSpec(
        env_key="MYFLO_API_TRY_IT_ENABLED",
        db_key="api_try_it_enabled",
        category="Banner & App Runtime",
        label="API Reference Try-It Enabled",
        description="Enable the origin-locked live Try-It test runner inside Studio API Reference.",
        value_type="bool",
    ),
    EnvConfigSpec(
        env_key="MYFLO_API_TRY_IT_BASE_URL",
        db_key="api_try_it_base_url",
        category="Banner & App Runtime",
        label="API Reference Try-It Base URL",
        description="Allowlisted MyFloAPI target origin for Studio API Reference Try-It calls (e.g. http://localhost:5000).",
        value_type="url",
    ),
    EnvConfigSpec(
        env_key="MYFLO_RESET_TOKEN_EXPIRE_HOURS",
        db_key="reset_token_expire_hours",
        category="Banner & App Runtime",
        label="Password Reset Link Expiry (Hours)",
        description="How long one-time password reset and invite links remain valid (1 to 168 hours).",
        value_type="int",
        min_val=1,
        max_val=168,
    ),
    # Email
    # Gene - Dec, 25, 2026: rename category from "AI & Email" to "Email" after removing AI features
    EnvConfigSpec(
        env_key="MYFLO_EMAIL_ENABLED",
        db_key="email_enabled",
        # category="AI & Email",
        category="Email",
        label="Email Sending Enabled",
        description="Master switch for outgoing emails.",
        value_type="bool",
    ),
    EnvConfigSpec(
        env_key="MYFLO_EMAIL_PROVIDER",
        db_key="email_provider",
        # category="AI & Email",
        category="Email",
        label="Active Email Provider",
        description="Provider preset used for outgoing emails (blank = auto-detect).",
        value_type="select",
        options=("", "gmail", "resend", "mandrill", "mailchannels", "smtp"),
    ),
    EnvConfigSpec(
        env_key="MYFLO_SMTP_HOST",
        db_key="smtp_host",
        # category="AI & Email",
        category="Email",
        label="SMTP Host",
        description="Outgoing SMTP server hostname.",
        value_type="text",
    ),
    EnvConfigSpec(
        env_key="MYFLO_SMTP_PORT",
        db_key="smtp_port",
        # category="AI & Email",
        category="Email",
        label="SMTP Port",
        description="Outgoing SMTP port (typically 587 for STARTTLS or 465 for SSL).",
        value_type="int",
        min_val=1,
        max_val=65535,
    ),
    EnvConfigSpec(
        env_key="MYFLO_SMTP_USE_TLS",
        db_key="smtp_use_tls",
        # category="AI & Email",
        category="Email",
        label="SMTP Use STARTTLS",
        description="Enable STARTTLS upgrade on SMTP connections.",
        value_type="bool",
    ),
    EnvConfigSpec(
        env_key="MYFLO_SMTP_USE_SSL",
        db_key="smtp_use_ssl",
        # category="AI & Email",
        category="Email",
        label="SMTP Use SSL/TLS",
        description="Enable implicit SSL/TLS on SMTP connections.",
        value_type="bool",
    ),
    EnvConfigSpec(
        env_key="MYFLO_SMTP_FROM_EMAIL",
        db_key="smtp_from_email",
        # category="AI & Email",
        category="Email",
        label="From Email",
        description="Default sender email address for outgoing emails.",
        value_type="email",
    ),
    EnvConfigSpec(
        env_key="MYFLO_SMTP_FROM_NAME",
        db_key="smtp_from_name",
        # category="AI & Email",
        category="Email",
        label="From Name",
        description="Display name for outgoing emails.",
        value_type="text",
    ),
    EnvConfigSpec(
        env_key="MYFLO_MANDRILL_TAGS",
        db_key="mandrill_tags",
        # category="AI & Email",
        category="Email",
        label="Mandrill Tags",
        description="Comma-separated tags attached to Mandrill emails.",
        value_type="text",
    ),
    EnvConfigSpec(
        env_key="MYFLO_MANDRILL_SUBACCOUNT",
        db_key="mandrill_subaccount",
        # category="AI & Email",
        category="Email",
        label="Mandrill Subaccount",
        description="Optional Mandrill subaccount identifier.",
        value_type="text",
    ),
    EnvConfigSpec(
        env_key="MYFLO_MANDRILL_TRACK_OPENS",
        db_key="mandrill_track_opens",
        # category="AI & Email",
        category="Email",
        label="Mandrill Track Opens",
        description="Track email opens for non-reset emails.",
        value_type="bool",
    ),
    EnvConfigSpec(
        env_key="MYFLO_MANDRILL_TRACK_CLICKS",
        db_key="mandrill_track_clicks",
        # category="AI & Email",
        category="Email",
        label="Mandrill Track Clicks",
        description="Track link clicks for non-reset emails.",
        value_type="bool",
    ),
    # Server & Bootstrap (read-only .env)
    EnvConfigSpec(
        env_key="MYFLO_HELP_HOST",
        category="Server & Bootstrap",
        label="Server Bind Host",
        description="Bind address read before SQLite opens (.env only; restart required).",
        value_type="text",
        editable=False,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_HELP_PORT",
        category="Server & Bootstrap",
        label="Server Port",
        description="HTTP port read before SQLite opens (.env only; restart required).",
        value_type="int",
        editable=False,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_HELP_DATA_DIR",
        category="Server & Bootstrap",
        label="Data Directory",
        description="SQLite database and media folder read before opening the DB (.env only; restart required).",
        value_type="path",
        is_dir=True,
        editable=False,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_APP_ENV",
        category="Server & Bootstrap",
        label="App Environment",
        description="Runtime environment (development, staging, preview, or production; .env only).",
        value_type="text",
        editable=False,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_ALLOWED_ORIGINS",
        category="Server & Bootstrap",
        label="Allowed CORS Origins",
        description="Comma-separated allowed CORS origins (.env only; restart required).",
        value_type="text",
        editable=False,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_TRUST_PROXY_HEADERS",
        category="Server & Bootstrap",
        label="Trust Proxy Headers",
        description="Trust X-Forwarded-* headers from IIS/ARR reverse proxy (.env only; restart required).",
        value_type="bool",
        editable=False,
        restart_required=True,
    ),
    # Secrets (.env only, masked)
    EnvConfigSpec(
        env_key="MYFLO_JWT_SECRET",
        category="Secrets (.env Only)",
        label="JWT Signing Secret",
        description="Auth token signing secret. Stored only in .env and never persisted in SQLite.",
        editable=False,
        is_secret=True,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_DEFAULT_ADMIN_EMAIL",
        category="Secrets (.env Only)",
        label="Bootstrap Admin Email",
        description="Initial admin email used only when the database has no users (.env only).",
        editable=False,
        is_secret=True,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_DEFAULT_ADMIN_PASSWORD",
        category="Secrets (.env Only)",
        label="Bootstrap Admin Password",
        description="Initial admin password used only when the database has no users (.env only).",
        editable=False,
        is_secret=True,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="RESEND_API_KEY",
        category="Secrets (.env Only)",
        label="Resend API Key",
        description="Resend HTTPS API key. Managed strictly in .env; never stored in SQLite.",
        editable=False,
        is_secret=True,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_SMTP_USERNAME",
        category="Secrets (.env Only)",
        label="SMTP Username",
        description="SMTP authentication username / Gmail address. Managed strictly in .env.",
        editable=False,
        is_secret=True,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_SMTP_PASSWORD",
        category="Secrets (.env Only)",
        label="SMTP Password",
        description="SMTP password / API key / Gmail App Password. Managed strictly in .env.",
        editable=False,
        is_secret=True,
        restart_required=True,
    ),
    EnvConfigSpec(
        env_key="MYFLO_RESEND_WEBHOOK_SECRET",
        category="Secrets (.env Only)",
        label="Resend Webhook Secret",
        description="Svix signing secret (whsec_...) for Resend webhooks. Managed strictly in .env.",
        editable=False,
        is_secret=True,
        restart_required=True,
    ),
)

_SPEC_BY_ENV_KEY: dict[str, EnvConfigSpec] = {s.env_key: s for s in ENV_CONFIG_SPECS}


def _mask_secret(raw: str) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    if len(val) >= 4:
        return f"...{val[-4:]}"
    return "Configured"


def get_db_setting(conn: sqlite3.Connection | None, db_key: str) -> str | None:
    if conn is None or not db_key:
        return None
    row = conn.execute("SELECT value FROM app_settings WHERE key = ?", (db_key,)).fetchone()
    if not row:
        return None
    val = str(row["value"] if isinstance(row, sqlite3.Row) else row[0]).strip()
    return val if val != "" else None


def _raw_env_value(settings: Settings, env_key: str) -> str:
    if env_key == "MYFLO_APP_ENV":
        return settings.resolved_app_env
    if env_key == "MYFLO_HELP_DATA_DIR":
        return str(settings.data_dir)
    if env_key == "MYFLO_SCHEMA_SCANNER_BIN":
        return settings.myflo_schema_scanner_bin.strip()
    attr_name = env_key.lower()
    val = getattr(settings, attr_name, "")
    if isinstance(val, bool):
        return "true" if val else "false"
    if val is None:
        return ""
    return str(val).strip()


def resolve_import_scan_root(conn: sqlite3.Connection | None, settings: Settings) -> str:
    override = get_db_setting(conn, "import_scan_root")
    return override if override is not None else settings.myflo_import_scan_root.strip()


def resolve_folder_scan_enabled(conn: sqlite3.Connection | None, settings: Settings) -> bool:
    # Gene - Dec, 22, 2026: Vercel check removed
    # if settings.is_vercel:
    #     return False
    if settings.is_production:
        return bool(resolve_import_scan_root(conn, settings))
    return True


def resolve_schema_source_dir(conn: sqlite3.Connection | None, settings: Settings) -> str:
    override = get_db_setting(conn, "schema_source_dir")
    return override if override is not None else settings.myflo_unipaas_source_dir.strip()


def resolve_schema_scan_root(conn: sqlite3.Connection | None, settings: Settings) -> str:
    override = get_db_setting(conn, "schema_scan_root")
    return override if override is not None else settings.myflo_schema_scan_root.strip()


def resolve_schema_scan_allowed_root(conn: sqlite3.Connection | None, settings: Settings) -> str:
    return (
        resolve_schema_scan_root(conn, settings)
        or resolve_schema_source_dir(conn, settings)
        or resolve_import_scan_root(conn, settings)
    )


def resolve_schema_scan_enabled(conn: sqlite3.Connection | None, settings: Settings) -> bool:
    # Gene - Dec, 22, 2026: Vercel check removed
    # if settings.is_vercel:
    #     return False
    if settings.is_production:
        return bool(resolve_schema_scan_allowed_root(conn, settings))
    return True


def resolve_schema_scanner_path(conn: sqlite3.Connection | None, settings: Settings) -> Path:
    # override = get_db_setting(conn, "schema_scanner_bin")
    # if override:
    #     p = Path(override)
    #     return p if p.is_absolute() else (BASE_DIR / p).resolve()
    # Gene - Dec, 25, 2026: ignore DB overrides for executable binary path and read .env/default only
    return settings.schema_scanner_path


def resolve_staging_banner(conn: sqlite3.Connection | None, settings: Settings) -> tuple[bool, str]:
    enabled_raw = (get_db_setting(conn, "staging_banner") or "").lower()
    if enabled_raw in ("1", "true", "yes", "on"):
        enabled = True
    elif enabled_raw in ("0", "false", "no", "off"):
        enabled = False
    else:
        enabled = settings.staging_banner_enabled

    text_override = get_db_setting(conn, "staging_banner_text")
    message = text_override if text_override is not None else settings.staging_banner_message
    return enabled, message


def resolve_reset_token_expire_hours(conn: sqlite3.Connection | None, settings: Settings) -> int:
    override = get_db_setting(conn, "reset_token_expire_hours")
    if override is not None:
        try:
            return max(1, min(168, int(override)))
        except ValueError:
            pass
    return max(1, min(168, int(settings.myflo_reset_token_expire_hours or 24)))


# Gene - Dec 26, 2026: Resolve effective WebBrokerMonitorV2 upstream base URL from DB override or .env default
def resolve_broker_monitor_url(conn: sqlite3.Connection | None, settings: Settings) -> str:
    override = get_db_setting(conn, "broker_monitor_url")
    raw = override if override is not None else settings.myflo_broker_monitor_url
    return (raw or "").strip().rstrip("/")


# Gene - Dec 30, 2026: Resolve effective API Reference Try-It enablement and allowlisted base URL
def resolve_api_try_it_config(conn: sqlite3.Connection | None, settings: Settings) -> tuple[bool, str]:
    enabled_raw = get_db_setting(conn, "api_try_it_enabled")
    if enabled_raw is not None:
        flag = enabled_raw.lower() in ("1", "true", "yes", "on")
    else:
        flag = bool(settings.myflo_api_try_it_enabled)
    url_override = get_db_setting(conn, "api_try_it_base_url")
    base_url = (url_override if url_override is not None else settings.myflo_api_try_it_base_url or "").strip().rstrip("/")
    return bool(flag and base_url), base_url


def _check_path_exists(spec: EnvConfigSpec, effective_value: str, settings: Settings) -> bool | None:
    if spec.value_type != "path":
        return None
    target_raw = effective_value
    if spec.env_key == "MYFLO_SCHEMA_SCANNER_BIN" and not target_raw:
        target = settings.schema_scanner_path
        return target.is_file()
    if not target_raw:
        return None
    try:
        p = Path(target_raw).expanduser().resolve()
        return p.is_dir() if spec.is_dir else p.is_file()
    except (OSError, ValueError):
        return False


def list_env_config_rows(conn: sqlite3.Connection, settings: Settings | None = None) -> list[dict[str, Any]]:
    cfg = settings or get_settings()
    rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    kv = {r["key"]: str(r["value"]) for r in rows}

    items: list[dict[str, Any]] = []
    for spec in ENV_CONFIG_SPECS:
        env_raw = _raw_env_value(cfg, spec.env_key)
        db_raw = ""
        if spec.db_key and spec.editable and spec.db_key not in ENV_ONLY_SECRET_KEYS:
            db_val = kv.get(spec.db_key, "").strip()
            db_raw = db_val

        if spec.is_secret:
            masked = _mask_secret(env_raw)
            items.append(
                {
                    "env_key": spec.env_key,
                    "category": spec.category,
                    "label": spec.label,
                    "description": spec.description,
                    "value_type": "secret",
                    "editable": False,
                    "is_secret": True,
                    "restart_required": spec.restart_required,
                    "value": "",
                    "env_value": masked,
                    "db_value": "",
                    "is_set": bool(env_raw),
                    "source": "env" if env_raw else "default",
                    "options": [],
                    "path_exists": None,
                }
            )
            continue

        if db_raw != "":
            source = "db"
            effective = db_raw
        elif env_raw != "":
            source = "env"
            effective = env_raw
        else:
            source = "default"
            effective = ""

        items.append(
            {
                "env_key": spec.env_key,
                "category": spec.category,
                "label": spec.label,
                "description": spec.description,
                "value_type": spec.value_type,
                "editable": spec.editable,
                "is_secret": False,
                "restart_required": spec.restart_required,
                "value": effective,
                "env_value": env_raw,
                "db_value": db_raw,
                "is_set": bool(effective),
                "source": source,
                "options": list(spec.options),
                "min_val": spec.min_val,
                "max_val": spec.max_val,
                "path_exists": _check_path_exists(spec, effective, cfg),
            }
        )
    return items


def apply_env_config_overrides(
    conn: sqlite3.Connection,
    overrides: dict[str, str | int | bool | None],
    now: str,
) -> list[str]:
    updated_keys: list[str] = []
    for raw_key, raw_val in overrides.items():
        env_key = str(raw_key or "").strip()
        spec = _SPEC_BY_ENV_KEY.get(env_key)
        if not spec:
            raise ValueError(f"Unknown configuration key: {env_key}")
        if not spec.editable or not spec.db_key or spec.is_secret or spec.db_key in ENV_ONLY_SECRET_KEYS:
            raise ValueError(
                f"{env_key} is managed strictly in .env and cannot be edited or stored in SQLite."
            )

        if raw_val is None or str(raw_val).strip() == "":
            conn.execute("DELETE FROM app_settings WHERE key = ?", (spec.db_key,))
            updated_keys.append(env_key)
            continue

        if spec.value_type == "bool":
            if isinstance(raw_val, bool):
                normalized = "true" if raw_val else "false"
            else:
                low = str(raw_val).strip().lower()
                if low in ("true", "1", "yes", "on"):
                    normalized = "true"
                elif low in ("false", "0", "no", "off"):
                    normalized = "false"
                else:
                    raise ValueError(f"{env_key} must be true or false.")
        elif spec.value_type == "select":
            candidate = str(raw_val).strip().lower()
            if candidate not in spec.options:
                raise ValueError(f"{env_key} must be one of: {', '.join(o or '(blank)' for o in spec.options)}.")
            normalized = candidate
        elif spec.value_type == "int":
            try:
                num = int(str(raw_val).strip())
            except ValueError as exc:
                raise ValueError(f"{env_key} must be an integer.") from exc
            if spec.min_val is not None and num < spec.min_val:
                raise ValueError(f"{env_key} must be at least {spec.min_val}.")
            if spec.max_val is not None and num > spec.max_val:
                raise ValueError(f"{env_key} must be at most {spec.max_val}.")
            normalized = str(num)
        elif spec.value_type == "url":
            candidate = str(raw_val).strip().rstrip("/")
            if any(ch.isspace() for ch in candidate):
                raise ValueError(f"{env_key} cannot contain spaces.")
            parsed = urlsplit(candidate)
            if parsed.scheme not in ("http", "https") or not parsed.netloc:
                raise ValueError(f"{env_key} must start with http:// or https://.")
            normalized = candidate
        elif spec.value_type == "email":
            candidate = str(raw_val).strip()
            if not is_valid_email(candidate):
                raise ValueError(f"{env_key} must be a valid email address.")
            normalized = candidate
        else:
            normalized = str(raw_val).strip()

        conn.execute(
            """
            INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (spec.db_key, normalized, now),
        )
        updated_keys.append(env_key)

    return sorted(updated_keys)


# Gene - Dec 21, 2026: Idempotently seed default uniPaaS source path and saved scan folder during server deploy
def ensure_default_schema_scan_config(
    conn: sqlite3.Connection,
    source_dir: str,
    folder_name: str = "MyFlo Source XML",
    sync_sql: bool = False,
    settings: Settings | None = None,
) -> dict[str, bool]:
    cleaned = str(source_dir or "").strip()
    if not cleaned:
        return {
            "updated_scan_root": False,
            "updated_source_dir": False,
            "created_folder": False,
        }

    cfg = settings or get_settings()
    now = utc_now_iso()
    updated_scan_root = False
    updated_source_dir = False
    created_folder = False

    if not resolve_schema_scan_root(conn, cfg):
        conn.execute(
            """
            INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            ("schema_scan_root", cleaned, now),
        )
        updated_scan_root = True

    if not resolve_schema_source_dir(conn, cfg):
        conn.execute(
            """
            INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            ("schema_source_dir", cleaned, now),
        )
        updated_source_dir = True

    existing_folders = conn.execute("SELECT COUNT(*) FROM schema_scan_folders").fetchone()[0]
    if existing_folders == 0:
        conn.execute(
            """
            INSERT INTO schema_scan_folders (
                name, source_dir, include_unused, include_orphans, sync_sql,
                sql_server, sql_database, sql_auth_mode, sql_user, is_default,
                created_by, created_at, updated_at
            ) VALUES (?, ?, 0, 0, ?, ?, ?, 'windows', '', 1, NULL, ?, ?)
            """,
            (
                folder_name.strip() or "MyFlo Source XML",
                cleaned,
                1 if sync_sql else 0,
                cfg.myflo_schema_sql_server.strip() or "localhost",
                cfg.myflo_schema_sql_database.strip() or "myFLODemo",
                now,
                now,
            ),
        )
        created_folder = True

    return {
        "updated_scan_root": updated_scan_root,
        "updated_source_dir": updated_source_dir,
        "created_folder": created_folder,
    }
