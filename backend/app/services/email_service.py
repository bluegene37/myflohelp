# Gene - Dec, 17, 2026: SMTP configuration, email validation, link resolution, and message builders
import base64
from email.message import EmailMessage
from email.utils import formataddr
import hashlib
import hmac
import html
import re
import smtplib
import sqlite3
import ssl
import time
from typing import Any
from fastapi import Request
import httpx
from ..auth import _is_https_request
from ..config import get_settings
from .audit_service import redact_sensitive_text

MAX_RECIPIENTS = 20
_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
_HOST_RE = re.compile(r"^[A-Za-z0-9.\-:[\]]+$")
# Gene - Dec 17, 2026: Regexes for email template hex accent colors and {{variable}} placeholders
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
PLACEHOLDER_RE = re.compile(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}")
# Gene - Dec 17, 2026: Supported email delivery providers and Mandrill SMTP metadata headers
# VALID_EMAIL_PROVIDERS = ("mandrill", "mailchannels", "smtp")
# Gene - Dec, 17, 2026: Add Resend REST API provider and endpoints
# Gene - Dec 18, 2026: Add gmail SMTP preset, default host, and display label
VALID_EMAIL_PROVIDERS = ("gmail", "resend", "mandrill", "mailchannels", "smtp")
RESEND_API_URL = "https://api.resend.com/emails"
RESEND_BATCH_URL = "https://api.resend.com/emails/batch"
EMAIL_PROVIDER_DEFAULT_HOSTS = {
    "gmail": "smtp.gmail.com",
    "mandrill": "smtp.mandrillapp.com",
    "mailchannels": "smtp.mailchannels.net",
}
_GMAIL_SMTP_HOSTS = ("smtp.gmail.com", "smtp-relay.gmail.com")
# Gene - Dec, 17, 2026: Display labels for supported email providers
EMAIL_PROVIDER_LABELS = {
    "gmail": "Gmail",
    "resend": "Resend",
    "mandrill": "Mandrill",
    "mailchannels": "MailChannels",
    "smtp": "SMTP",
}
# Gene - Dec, 17, 2026: Per-provider sender email/name keys in app_settings
PROVIDER_SENDER_KEYS = tuple(
    f"email_from_{field}_{p}" for p in VALID_EMAIL_PROVIDERS for field in ("email", "name")
)
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_MANDRILL_HEADERS = ("X-MC-Tags", "X-MC-Subaccount", "X-MC-PreserveRecipients", "X-MC-Track")

EMAIL_TEMPLATE_VARIABLES: dict[str, list[dict[str, str]]] = {
    "user_reset": [
        {"key": "site_name", "label": "Site Name", "example": "myFLO Help Center"},
        {"key": "recipient_name", "label": "Recipient Name", "example": "Alex Taylor"},
        {"key": "login_id", "label": "Username / Email", "example": "alex@myflo.com.au"},
        {"key": "sender_name", "label": "Sender Name", "example": "myFLO Administrator"},
        {"key": "reset_url", "label": "One-Time Reset URL", "example": "https://help.myflo.com.au/reset-password?token=sample"},
        {"key": "login_url", "label": "Sign-In Page URL", "example": "https://help.myflo.com.au/login"},
        {"key": "expire_hours", "label": "Link Expiry (Hours)", "example": "24"},
        {"key": "support_email", "label": "Support Email", "example": "support@myflo.com.au"},
    ],
    "document_share": [
        {"key": "site_name", "label": "Site Name", "example": "myFLO Help Center"},
        {"key": "sender_name", "label": "Sender Name", "example": "myFLO Staff"},
        {"key": "article_title", "label": "Guide Title", "example": "Job Scheduler Date Range User Guide"},
        {"key": "article_summary", "label": "Guide Summary", "example": "Step-by-step instructions for selecting date ranges."},
        {"key": "doc_url", "label": "Guide Link URL", "example": "https://help.myflo.com.au/docs/job-scheduler-date-range"},
        {"key": "note", "label": "Sender Note", "example": "Please review section 2 before tomorrow's rollout."},
        {"key": "restricted_notice", "label": "Access Notice", "example": "You will need to sign in with a staff account to open this guide."},
        {"key": "support_email", "label": "Support Email", "example": "support@myflo.com.au"},
    ],
    "test_email": [
        {"key": "site_name", "label": "Site Name", "example": "myFLO Help Center"},
        {"key": "sender_name", "label": "Sender Name", "example": "myFLO Administrator"},
        {"key": "support_email", "label": "Support Email", "example": "support@myflo.com.au"},
    ],
}

EMAIL_TEMPLATE_SAMPLE_CONTEXT: dict[str, dict[str, str]] = {
    cat: {item["key"]: item["example"] for item in items}
    for cat, items in EMAIL_TEMPLATE_VARIABLES.items()
}

DEFAULT_EMAIL_TEMPLATES: list[dict[str, Any]] = [
    {
        "template_key": "user_reset",
        "category": "user_reset",
        "name": "Staff Password & Sign-In Link",
        "description": "Sent to staff users when an administrator sends a one-time password setup or reset link.",
        "subject_template": "Set your password for {{site_name}}",
        "heading_template": "Set your password",
        "body_text": (
            "Hi {{recipient_name}},\n\n"
            "{{sender_name}} sent you a link to set your password and sign in to {{site_name}}.\n\n"
            "This link works once and expires in {{expire_hours}} hours."
        ),
        "cta_label": "Change Password & Sign In",
        "accent_color": "#0A8F5C",
        "footer_text": "",
        "is_builtin": 1,
        "is_default": 1,
        "is_active": 1,
    },
    {
        "template_key": "document_share",
        "category": "document_share",
        "name": "Document Share Notification",
        "description": "Default email sent when sharing a Help Center guide link with one or more recipients.",
        "subject_template": "{{article_title}} - {{site_name}}",
        "heading_template": "{{article_title}}",
        "body_text": "{{sender_name}} shared a guide with you from {{site_name}}.",
        "cta_label": "Open Guide",
        "accent_color": "#0A8F5C",
        "footer_text": "",
        "is_builtin": 1,
        "is_default": 1,
        "is_active": 1,
    },
    # Gene - Dec, 17, 2026: Use provider-neutral wording in default test_email template
    # {
    #     "template_key": "test_email",
    #     "category": "test_email",
    #     "name": "SMTP Configuration Test",
    #     "description": "Diagnostic message sent from Studio Settings or Email Templates to verify SMTP delivery.",
    #     "subject_template": "Test email from {{site_name}}",
    #     "heading_template": "SMTP Test Email",
    #     "body_text": (
    #         "This is a test email from {{site_name}}.\n\n"
    #         "Sent by {{sender_name}}. Your SMTP settings are working."
    #     ),
    #     "cta_label": "",
    #     "accent_color": "#0A8F5C",
    #     "footer_text": "",
    #     "is_builtin": 1,
    #     "is_default": 1,
    #     "is_active": 1,
    # },
    {
        "template_key": "test_email",
        "category": "test_email",
        "name": "Email Delivery Test",
        "description": "Diagnostic message sent from Studio Settings or Email Templates to verify email delivery.",
        "subject_template": "Test email from {{site_name}}",
        "heading_template": "Test Email",
        "body_text": (
            "This is a test email from {{site_name}}.\n\n"
            "Sent by {{sender_name}}. Your email settings are working."
        ),
        "cta_label": "",
        "accent_color": "#0A8F5C",
        "footer_text": "",
        "is_builtin": 1,
        "is_default": 1,
        "is_active": 1,
    },
]


def seed_default_email_templates(conn: sqlite3.Connection, now: str, updated_by: int | None = None) -> None:
    """Seed built-in email templates idempotently."""
    for tpl in DEFAULT_EMAIL_TEMPLATES:
        conn.execute(
            """
            INSERT OR IGNORE INTO email_templates (
                template_key, category, name, description,
                subject_template, heading_template, body_text,
                cta_label, accent_color, footer_text,
                is_builtin, is_default, is_active, updated_by, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tpl["template_key"],
                tpl["category"],
                tpl["name"],
                tpl["description"],
                tpl["subject_template"],
                tpl["heading_template"],
                tpl["body_text"],
                tpl["cta_label"],
                tpl["accent_color"],
                tpl["footer_text"],
                tpl["is_builtin"],
                tpl["is_default"],
                tpl["is_active"],
                updated_by,
                now,
                now,
            ),
        )
    # Gene - Dec, 17, 2026: Update unmodified legacy test_email template text on existing DBs
    test_def = get_default_email_template_def("test_email")
    if test_def:
        conn.execute(
            """
            UPDATE email_templates
            SET name = ?, description = ?, heading_template = ?, body_text = ?, updated_at = ?
            WHERE template_key = 'test_email' AND is_builtin = 1 AND name = 'SMTP Configuration Test'
            """,
            (
                test_def["name"],
                test_def["description"],
                test_def["heading_template"],
                test_def["body_text"],
                now,
            ),
        )


def get_default_email_template_def(template_key: str) -> dict[str, Any] | None:
    """Return the built-in default definition for a built-in email template key."""
    for tpl in DEFAULT_EMAIL_TEMPLATES:
        if tpl["template_key"] == template_key:
            return dict(tpl)
    return None


def get_email_template_for_send(
    conn: sqlite3.Connection,
    category: str,
    template_key: str | None = None,
) -> dict[str, Any] | None:
    """Load a requested active template or the active default template for a category."""
    if template_key and template_key.strip():
        row = conn.execute(
            """
            SELECT * FROM email_templates
            WHERE template_key = ? AND category = ? AND is_active = 1
            LIMIT 1
            """,
            (template_key.strip(), category),
        ).fetchone()
        return dict(row) if row else None

    row = conn.execute(
        """
        SELECT * FROM email_templates
        WHERE category = ? AND is_active = 1
        ORDER BY is_default DESC, is_builtin DESC, id ASC
        LIMIT 1
        """,
        (category,),
    ).fetchone()
    if row:
        return dict(row)
    return get_default_email_template_def(category)


def normalize_accent_color(raw: str | None, default: str = "#0A8F5C") -> str:
    """Return a validated #RRGGBB hex color or the default emerald brand color."""
    val = (raw or "").strip()
    if HEX_COLOR_RE.match(val):
        return val.upper()
    return default


def render_template_text(template_str: str, context: dict[str, Any]) -> str:
    """Safely interpolate {{variable}} placeholders without Python format/Jinja evaluation."""
    def _replace(match: re.Match) -> str:
        key = match.group(1)
        if key in context:
            return str(context[key] if context[key] is not None else "")
        return match.group(0)

    return PLACEHOLDER_RE.sub(_replace, str(template_str or ""))


def _body_text_to_html(body_text: str, context: dict[str, Any]) -> str:
    rendered = render_template_text(body_text, context).strip()
    if not rendered:
        return ""
    paragraphs = re.split(r"\r?\n\s*\r?\n", rendered)
    html_parts: list[str] = []
    for idx, para in enumerate(paragraphs):
        clean_para = para.strip()
        if not clean_para:
            continue
        esc_para = html.escape(clean_para).replace("\r\n", "\n").replace("\n", "<br>")
        margin = "margin-top:0;" if idx == 0 else "margin:12px 0;"
        html_parts.append(f'<p style="{margin}">{esc_para}</p>')
    return "".join(html_parts)


def extract_plain_preview(msg: EmailMessage, redact_tokens: bool = False) -> str:
    """Extract a concise plain-text preview from a built EmailMessage."""
    plain_part = msg.get_body(preferencelist=("plain",))
    if plain_part is None:
        return ""
    raw = str(plain_part.get_content() or "").strip()
    if redact_tokens:
        raw = redact_sensitive_text(raw)
    return raw[:1000]


class EmailDeliveryError(RuntimeError):
    """Raised when the SMTP connection or login fails before sending."""


def _clean_header(value: str) -> str:
    """Strip CR, LF, and null bytes from email header values."""
    return re.sub(r"[\r\n\x00]+", " ", str(value or "")).strip()


def is_valid_email(value: str) -> bool:
    """Validate a single email address without newlines or whitespace."""
    addr = str(value or "").strip()
    if not addr or len(addr) > 254:
        return False
    if any(ch in addr for ch in ("\r", "\n", "\x00", " ", "\t")):
        return False
    if ".." in addr:
        return False
    return bool(_EMAIL_RE.match(addr))


def parse_recipient_emails(raw: str) -> tuple[list[str], list[str]]:
    """Split comma/semicolon/newline-separated addresses into deduplicated valid and invalid lists."""
    tokens = [part.strip() for part in re.split(r"[,;\n\r]+", str(raw or "")) if part.strip()]
    valid: list[str] = []
    invalid: list[str] = []
    seen_valid: set[str] = set()
    seen_invalid: set[str] = set()
    for token in tokens:
        if is_valid_email(token):
            lowered = token.lower()
            if lowered not in seen_valid:
                seen_valid.add(lowered)
                valid.append(lowered)
        else:
            if token not in seen_invalid:
                seen_invalid.add(token)
                invalid.append(token)
    return valid, invalid


def _parse_bool(raw: str | None, default: bool) -> bool:
    val = str(raw or "").strip().lower()
    if val in ("1", "true", "yes", "on"):
        return True
    if val in ("0", "false", "no", "off"):
        return False
    return default


# Gene - Dec 17, 2026: Header sanitization, unavailability reasons, and Mandrill X-MC-* header helpers
def sanitize_email_header_value(raw: str | None, max_len: int = 200) -> str:
    """Strip CR/LF and control characters before writing SMTP header values."""
    return _CONTROL_CHARS_RE.sub("", str(raw or "")).strip()[:max_len]


# Gene - Dec 18, 2026: Strip all internal whitespace from Gmail App Passwords while leaving other SMTP passwords intact
def normalize_smtp_password(raw: str | None, provider: str = "", host: str = "") -> str:
    """Strip surrounding whitespace, plus internal whitespace for Gmail App Passwords."""
    val = str(raw or "").strip()
    if provider.strip().lower() == "gmail" or host.strip().lower() in _GMAIL_SMTP_HOSTS:
        return re.sub(r"\s+", "", val)
    return val


def get_email_unavailable_reason(cfg: dict[str, Any], admin_hint: str = "Set it up in Studio Settings.") -> str:
    """Return a user-facing 503 message explaining whether email is disabled or missing credentials."""
    if not cfg.get("enabled", True):
        return "Email sending is currently disabled in Studio Settings."
    hint = f" {admin_hint.strip()}" if admin_hint.strip() else ""
    # Gene - Dec 18, 2026: Point missing .env-only credentials directly to .env
    if cfg.get("provider") == "resend" and not cfg.get("resend_api_key"):
        return "Resend API key is not configured yet. Set RESEND_API_KEY in .env and restart the server."
    if cfg.get("provider") == "mandrill" and not cfg.get("password"):
        return "Mandrill API key is not configured yet. Set MYFLO_SMTP_PASSWORD in .env and restart the server."
    if cfg.get("provider") == "gmail":
        if not is_valid_email(cfg.get("username", "")):
            return "Gmail address is not configured yet. Set MYFLO_SMTP_USERNAME in .env and restart the server."
        if not cfg.get("password"):
            return "Gmail App Password is not configured yet. Set MYFLO_SMTP_PASSWORD in .env and restart the server."
    # return f"Email (SMTP) is not configured yet.{hint}"
    return f"Email is not configured yet.{hint}"


def _apply_mandrill_headers(msg: EmailMessage, cfg: dict[str, Any], template_category: str = "") -> None:
    """Attach Mandrill SMTP headers cleanly; force click/open tracking off on password resets."""
    for h in _MANDRILL_HEADERS:
        if h in msg:
            del msg[h]

    raw_tags = str(cfg.get("mandrill_tags") or "").split(",")
    tags: list[str] = []
    seen_tags: set[str] = set()
    for part in raw_tags:
        cleaned = sanitize_email_header_value(part, 50).replace(" ", "")
        if cleaned and cleaned.lower() not in seen_tags:
            seen_tags.add(cleaned.lower())
            tags.append(cleaned)
    cat_tag = sanitize_email_header_value(template_category, 50).replace(" ", "")
    if cat_tag and cat_tag.lower() not in seen_tags:
        seen_tags.add(cat_tag.lower())
        tags.append(cat_tag)
    if not tags:
        tags = ["myflohelp"]
    msg["X-MC-Tags"] = ",".join(tags)

    subaccount = sanitize_email_header_value(cfg.get("mandrill_subaccount"), 100)
    if subaccount:
        msg["X-MC-Subaccount"] = subaccount

    msg["X-MC-PreserveRecipients"] = "false"

    # Gene - Dec 17, 2026: Never wrap one-time password reset tokens in Mandrill click-tracking URLs
    if str(template_category or "").strip().lower() == "user_reset":
        msg["X-MC-Track"] = "none"
    else:
        track_parts: list[str] = []
        if cfg.get("mandrill_track_opens"):
            track_parts.append("opens")
        if cfg.get("mandrill_track_clicks"):
            track_parts.append("clicks_htmlonly")
        msg["X-MC-Track"] = ",".join(track_parts) if track_parts else "none"


# Gene - Dec, 17, 2026: Detect Resend's @resend.dev test sender so the UI can warn about sandbox limits
def is_resend_sandbox_sender(provider: str, from_email: str) -> bool:
    """Return True when Resend uses its built-in @resend.dev test sender."""
    return (provider or "").strip().lower() == "resend" and (from_email or "").strip().lower().endswith("@resend.dev")


def get_smtp_config(conn: sqlite3.Connection) -> dict[str, Any]:
    """Load SMTP and site email settings from app_settings with .env fallback."""
    settings = get_settings()
    # rows = conn.execute(
    #     """
    #     SELECT key, value FROM app_settings
    #     WHERE key IN (
    #         'site_name', 'support_email', 'public_base_url',
    #         'email_enabled', 'email_provider', 'resend_api_key',
    #         'smtp_host', 'smtp_port', 'smtp_username', 'smtp_password',
    #         'smtp_use_tls', 'smtp_use_ssl', 'smtp_from_email', 'smtp_from_name',
    #         'mandrill_tags', 'mandrill_subaccount', 'mandrill_track_opens', 'mandrill_track_clicks'
    #     )
    #     """
    # ).fetchall()
    # Gene - Dec, 17, 2026: Fetch shared email keys plus per-provider sender overrides
    # Gene - Dec 18, 2026: Exclude .env-only credential keys from SQLite app_settings queries
    setting_keys = (
        "site_name", "support_email", "public_base_url",
        "email_enabled", "email_provider",
        "smtp_host", "smtp_port",
        "smtp_use_tls", "smtp_use_ssl", "smtp_from_email", "smtp_from_name",
        "mandrill_tags", "mandrill_subaccount", "mandrill_track_opens", "mandrill_track_clicks",
        *PROVIDER_SENDER_KEYS,
    )
    placeholders = ",".join("?" for _ in setting_keys)
    rows = conn.execute(
        f"SELECT key, value FROM app_settings WHERE key IN ({placeholders})",
        setting_keys,
    ).fetchall()
    kv = {r["key"]: r["value"] for r in rows}

    site_name = (kv.get("site_name") or "myFLO Help Center").strip() or "myFLO Help Center"
    support_email = (kv.get("support_email") or "support@myflo.com.au").strip()
    public_base_url = (kv.get("public_base_url") or settings.myflo_public_base_url or "").strip().rstrip("/")
    enabled = _parse_bool(kv.get("email_enabled"), bool(settings.myflo_email_enabled))
    host = (kv.get("smtp_host") or settings.myflo_smtp_host or "").strip()

    # Gene - Dec, 17, 2026: Read Resend key from DB (keeping explicit empty clears) or env fallback
    # Gene - Dec 18, 2026: Read Resend API key strictly from .env/environment (never SQLite app_settings)
    resend_api_key = (settings.resend_api_key or "").strip()
    resend_api_key_masked = f"...{resend_api_key[-4:]}" if len(resend_api_key) >= 4 else ("set" if resend_api_key else "")

    raw_provider = (kv.get("email_provider") or settings.myflo_email_provider or "").strip().lower()
    if raw_provider in VALID_EMAIL_PROVIDERS:
        provider = raw_provider
    # else:
    #     lower_host = host.lower()
    #     if lower_host == "smtp.mandrillapp.com":
    #         provider = "mandrill"
    #     elif lower_host in ("smtp.mailchannels.net", "relay.mailchannels.net"):
    #         provider = "mailchannels"
    #     else:
    #         provider = "smtp"
    elif resend_api_key:
        provider = "resend"
    else:
        lower_host = host.lower()
        if lower_host == "smtp.mandrillapp.com":
            provider = "mandrill"
        elif lower_host in ("smtp.mailchannels.net", "relay.mailchannels.net"):
            provider = "mailchannels"
        elif lower_host in _GMAIL_SMTP_HOSTS:
            provider = "gmail"
        else:
            provider = "smtp"

    if not host and provider in EMAIL_PROVIDER_DEFAULT_HOSTS:
        host = EMAIL_PROVIDER_DEFAULT_HOSTS[provider]

    raw_port = (kv.get("smtp_port") or "").strip()
    if raw_port.isdigit() and 1 <= int(raw_port) <= 65535:
        port = int(raw_port)
    elif 1 <= int(settings.myflo_smtp_port or 0) <= 65535:
        port = int(settings.myflo_smtp_port)
    else:
        port = 587

    # Gene - Dec 18, 2026: Read SMTP credentials strictly from .env/environment (never SQLite app_settings)
    username = (settings.myflo_smtp_username or "").strip()
    password = normalize_smtp_password(settings.myflo_smtp_password, provider=provider, host=host)
    password_masked = f"...{password[-4:]}" if len(password) >= 4 else ("set" if password else "")
    use_ssl = _parse_bool(kv.get("smtp_use_ssl"), bool(settings.myflo_smtp_use_ssl))
    use_tls = False if use_ssl else _parse_bool(kv.get("smtp_use_tls"), bool(settings.myflo_smtp_use_tls))

    # from_email = (kv.get("smtp_from_email") or settings.myflo_smtp_from_email or "").strip()
    # if not from_email:
    #     # if is_valid_email(username):
    #     #     from_email = username
    #     # elif is_valid_email(support_email):
    #     #     from_email = support_email
    #     if provider != "resend" and is_valid_email(username):
    #         from_email = username
    #     elif is_valid_email(support_email):
    #         from_email = support_email
    #
    # from_name = (kv.get("smtp_from_name") or settings.myflo_smtp_from_name or site_name).strip() or site_name
    # Gene - Dec, 17, 2026: Prefer per-provider sender address/name and avoid leaking @resend.dev to SMTP
    provider_senders = {
        p: {
            "from_email": (kv.get(f"email_from_email_{p}") or "").strip(),
            "from_name": (kv.get(f"email_from_name_{p}") or "").strip(),
        }
        for p in VALID_EMAIL_PROVIDERS
    }
    provider_from = provider_senders.get(provider, {}).get("from_email") or ""
    shared_from = (kv.get("smtp_from_email") or settings.myflo_smtp_from_email or "").strip()
    if provider != "resend" and shared_from.lower().endswith("@resend.dev"):
        shared_from = ""
    from_email = provider_from or shared_from
    if not from_email:
        if provider != "resend" and is_valid_email(username):
            from_email = username
        elif is_valid_email(support_email):
            from_email = support_email

    from_name = (
        provider_senders.get(provider, {}).get("from_name")
        or kv.get("smtp_from_name")
        or settings.myflo_smtp_from_name
        or site_name
    ).strip() or site_name
    mandrill_tags = sanitize_email_header_value(kv.get("mandrill_tags") or settings.myflo_mandrill_tags or "myflohelp", 200) or "myflohelp"
    mandrill_subaccount = sanitize_email_header_value(kv.get("mandrill_subaccount") or settings.myflo_mandrill_subaccount or "", 100)
    mandrill_track_opens = _parse_bool(kv.get("mandrill_track_opens"), bool(settings.myflo_mandrill_track_opens))
    mandrill_track_clicks = _parse_bool(kv.get("mandrill_track_clicks"), bool(settings.myflo_mandrill_track_clicks))

    # if provider == "mandrill":
    #     configured = bool(host and from_email and is_valid_email(from_email) and password)
    # else:
    #     configured = bool(host and from_email and is_valid_email(from_email))
    if provider == "resend":
        configured = bool(resend_api_key and from_email and is_valid_email(from_email))
    elif provider == "mandrill":
        configured = bool(host and from_email and is_valid_email(from_email) and password)
    elif provider == "gmail":
        configured = bool(host and is_valid_email(username) and password and from_email and is_valid_email(from_email))
    else:
        configured = bool(host and from_email and is_valid_email(from_email))
    ready = bool(enabled and configured)
    # Gene - Dec 21, 2026: allow DB override of password reset token expiry hours via Super Admin env table
    from .runtime_config import resolve_reset_token_expire_hours
    expire_hours = resolve_reset_token_expire_hours(conn, settings)

    return {
        "site_name": site_name,
        "support_email": support_email,
        "public_base_url": public_base_url,
        "enabled": enabled,
        "provider": provider,
        # Gene - Dec, 17, 2026: Expose provider display label and Resend sandbox flag
        "provider_label": EMAIL_PROVIDER_LABELS.get(provider, "SMTP"),
        "resend_sandbox": is_resend_sandbox_sender(provider, from_email),
        "resend_api_key": resend_api_key,
        "resend_api_key_set": bool(resend_api_key),
        "resend_api_key_masked": resend_api_key_masked,
        "delivery_host": "api.resend.com" if provider == "resend" else host,
        "delivery_port": 443 if provider == "resend" else port,
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "password_set": bool(password),
        "password_masked": password_masked,
        "use_tls": use_tls,
        "use_ssl": use_ssl,
        "from_email": from_email,
        "from_name": from_name,
        # Gene - Dec, 17, 2026: Expose per-provider sender overrides for Studio Settings switching
        "provider_senders": provider_senders,
        "configured": configured,
        "ready": ready,
        "mandrill_tags": mandrill_tags,
        "mandrill_subaccount": mandrill_subaccount,
        "mandrill_track_opens": mandrill_track_opens,
        "mandrill_track_clicks": mandrill_track_clicks,
        "reset_expire_hours": expire_hours,
    }


def is_email_configured(conn: sqlite3.Connection) -> bool:
    """Return True when email delivery is both enabled and properly configured."""
    return bool(get_smtp_config(conn)["ready"])


def resolve_public_base_url(request: Request, cfg: dict[str, Any]) -> str:
    """Resolve the public site origin for email links from config or proxy headers."""
    configured_url = (cfg.get("public_base_url") or "").strip().rstrip("/")
    if configured_url:
        return configured_url

    # scheme = "https" if _is_https_request(request) else "http"
    # forwarded_host = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
    # host = forwarded_host or (request.headers.get("host") or "").strip() or (request.url.netloc or "").strip()
    # host = re.sub(r"\s+", "", host)
    # if not host or not _HOST_RE.match(host):
    #     host = (request.url.netloc or "localhost").strip()
    # return f"{scheme}://{host}".rstrip("/")
    # Gene - Dec, 25, 2026: check proxy trust, use rightmost forwarded host, and lock prod fallback to allowed origins
    settings = get_settings()
    scheme = "https" if _is_https_request(request) else "http"
    forwarded_host = ""
    if settings.myflo_trust_proxy_headers:
        xfh_parts = [p.strip() for p in (request.headers.get("x-forwarded-host") or "").split(",") if p.strip()]
        if xfh_parts:
            forwarded_host = xfh_parts[-1]
    host = forwarded_host or (request.headers.get("host") or "").strip() or (request.url.netloc or "").strip()
    host = re.sub(r"\s+", "", host)
    if not host or not _HOST_RE.match(host):
        host = (request.url.netloc or "localhost").strip()
    candidate = f"{scheme}://{host}".rstrip("/")

    if settings.is_production:
        explicit_origins = [
            o.rstrip("/")
            for o in settings.allowed_origins_list
            if o != "*" and (o.startswith("http://") or o.startswith("https://"))
        ]
        if explicit_origins:
            if candidate.lower() in {o.lower() for o in explicit_origins}:
                return candidate
            return explicit_origins[0]
        # Fall back to request socket host instead of untrusted proxy header if no origin allowlist exists
        req_netloc = re.sub(r"\s+", "", (request.url.netloc or "localhost").strip())
        if not req_netloc or not _HOST_RE.match(req_netloc):
            req_netloc = "localhost"
        return f"{scheme}://{req_netloc}".rstrip("/")

    return candidate


def _sanitize_error(exc: Exception, password: str) -> str:
    msg = str(exc).strip() or exc.__class__.__name__
    if password:
        msg = msg.replace(password, "***")
    return msg[:300]


def _build_html_shell(
    site_name: str,
    heading: str,
    body_html: str,
    support_email: str,
    accent_color: str = "#0A8F5C",
    footer_text: str = "",
) -> str:
    esc_site = html.escape(site_name)
    esc_heading = html.escape(heading)
    esc_support = html.escape(support_email)
    safe_accent = normalize_accent_color(accent_color)
    custom_footer = html.escape(footer_text.strip()) if footer_text and footer_text.strip() else ""
    footer_contact = custom_footer or (f"Need help? Contact {esc_support}." if esc_support else "")
    return (
        "<!doctype html><html><body style=\"margin:0;padding:24px;background:#F6FAF8;"
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#10221B;\">"
        "<div style=\"max-width:600px;margin:0 auto;background:#FFFFFF;border:1px solid #E2EDE7;"
        "border-radius:14px;overflow:hidden;\">"
        f"<div style=\"background:{safe_accent};padding:18px 24px;color:#FFFFFF;\">"
        f"<div style=\"font-size:12px;font-weight:600;letter-spacing:0.04em;text-transform:uppercase;opacity:0.9;\">{esc_site}</div>"
        f"<div style=\"font-size:20px;font-weight:700;margin-top:4px;\">{esc_heading}</div>"
        "</div>"
        f"<div style=\"padding:24px;font-size:14px;line-height:1.6;color:#10221B;\">{body_html}</div>"
        "<div style=\"padding:14px 24px;background:#F6FAF8;border-top:1px solid #E2EDE7;"
        f"font-size:12px;color:#4B6359;\">{esc_site}"
        + (f" | {footer_contact}" if footer_contact else "")
        + "</div></div></body></html>"
    )


def build_user_reset_email(
    cfg: dict[str, Any],
    to_email: str,
    full_name: str,
    login_id: str,
    sender_name: str,
    reset_url: str,
    login_url: str,
    template: dict[str, Any] | None = None,
) -> EmailMessage:
    """Build a staff password-change and sign-in link email using active template settings."""
    tpl = template or get_default_email_template_def("user_reset") or {}
    site_name = cfg["site_name"]
    expire_hours = int(cfg["reset_expire_hours"])
    greet_name = full_name.strip() or login_id
    accent = normalize_accent_color(tpl.get("accent_color"))
    ctx = {
        "site_name": site_name,
        "recipient_name": greet_name,
        "login_id": login_id,
        "sender_name": sender_name,
        "reset_url": reset_url,
        "login_url": login_url,
        "expire_hours": str(expire_hours),
        "support_email": cfg.get("support_email", ""),
    }

    subject = _clean_header(render_template_text(tpl.get("subject_template") or "Set your password for {{site_name}}", ctx))[:200]
    heading = render_template_text(tpl.get("heading_template") or "Set your password", ctx) or "Set your password"
    cta_label = (render_template_text(tpl.get("cta_label") or "Change Password & Sign In", ctx) or "Change Password & Sign In").strip()
    footer_text = render_template_text(tpl.get("footer_text") or "", ctx)

    rendered_intro = render_template_text(
        tpl.get("body_text")
        or "Hi {{recipient_name}},\n\n{{sender_name}} sent you a link to set your password and sign in to {{site_name}}.\n\nThis link works once and expires in {{expire_hours}} hours.",
        ctx,
    ).strip()

    esc_login = html.escape(login_id)
    esc_reset = html.escape(reset_url, quote=True)
    esc_login_url = html.escape(login_url, quote=True)
    esc_cta = html.escape(cta_label)

    plain_lines = [
        rendered_intro,
        "",
        f"Username / Email: {login_id}",
        f"{cta_label}: {reset_url}",
        "",
        f"After you set your password, you can sign in anytime at: {login_url}",
    ]
    if footer_text.strip():
        plain_lines.extend(["", footer_text.strip()])
    plain_lines.extend(["", "If you did not expect this email, you can ignore it."])
    plain = "\n".join(plain_lines) + "\n"

    intro_html = _body_text_to_html(
        tpl.get("body_text")
        or "Hi {{recipient_name}},\n\n{{sender_name}} sent you a link to set your password and sign in to {{site_name}}.",
        ctx,
    )
    body_html = (
        intro_html
        + "<div style=\"margin:16px 0;padding:12px 14px;background:#F6FAF8;border:1px solid #DCEAE2;border-radius:10px;font-size:13px;\">"
        f"<strong>Username / Email:</strong> <span style=\"font-family:monospace;\">{esc_login}</span>"
        "</div>"
        "<p style=\"margin:20px 0;\">"
        f"<a href=\"{esc_reset}\" style=\"display:inline-block;background:{accent};color:#FFFFFF;"
        f"text-decoration:none;font-weight:600;padding:11px 20px;border-radius:8px;\">{esc_cta}</a>"
        "</p>"
        f"<p style=\"font-size:12px;color:#4B6359;\">This link works once and expires in {expire_hours} hours. "
        "If the button does not open, copy this link into your browser:<br>"
        f"<a href=\"{esc_reset}\" style=\"color:{accent};word-break:break-all;\">{esc_reset}</a></p>"
        f"<p style=\"font-size:12px;color:#4B6359;\">Sign-in page for later use: "
        f"<a href=\"{esc_login_url}\" style=\"color:{accent};\">{esc_login_url}</a></p>"
        "<p style=\"margin-bottom:0;font-size:12px;color:#4B6359;\">If you did not expect this email, you can ignore it.</p>"
    )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((_clean_header(cfg["from_name"]), cfg["from_email"]))
    msg["To"] = _clean_header(to_email)
    if is_valid_email(cfg["support_email"]):
        msg["Reply-To"] = _clean_header(cfg["support_email"])
    msg.set_content(plain)
    msg.add_alternative(
        _build_html_shell(site_name, heading, body_html, cfg["support_email"], accent_color=accent, footer_text=footer_text),
        subtype="html",
    )
    return msg


def build_document_share_email(
    cfg: dict[str, Any],
    to_email: str,
    article_title: str,
    article_summary: str,
    doc_url: str,
    sender_name: str,
    reply_to_email: str,
    subject: str | None,
    note: str,
    is_restricted: bool,
    template: dict[str, Any] | None = None,
) -> EmailMessage:
    """Build an email sharing a Help Center document link using active template settings."""
    tpl = template or get_default_email_template_def("document_share") or {}
    site_name = cfg["site_name"]
    clean_note = note.strip()[:2000]
    restricted_notice = (
        "You will need to sign in with a staff account to open this guide."
        if is_restricted
        else ""
    )
    accent = normalize_accent_color(tpl.get("accent_color"))
    ctx = {
        "site_name": site_name,
        "sender_name": sender_name,
        "article_title": article_title,
        "article_summary": article_summary.strip(),
        "doc_url": doc_url,
        "note": clean_note,
        "restricted_notice": restricted_notice,
        "support_email": cfg.get("support_email", ""),
    }

    clean_subject = _clean_header(subject or "")[:200]
    if not clean_subject:
        clean_subject = _clean_header(
            render_template_text(tpl.get("subject_template") or "{{article_title}} - {{site_name}}", ctx)
        )[:200] or _clean_header(f"{article_title} - {site_name}")[:200]

    heading = render_template_text(tpl.get("heading_template") or "{{article_title}}", ctx) or article_title
    cta_label = (render_template_text(tpl.get("cta_label") or "Open Guide", ctx) or "Open Guide").strip()
    footer_text = render_template_text(tpl.get("footer_text") or "", ctx)

    raw_body_tpl = tpl.get("body_text") or "{{sender_name}} shared a guide with you from {{site_name}}."
    note_in_body = bool(re.search(r"\{\{\s*note\s*\}\}", raw_body_tpl))
    rendered_intro = render_template_text(raw_body_tpl, ctx).strip()

    plain_lines = [rendered_intro, ""]
    if clean_note and not note_in_body:
        plain_lines.extend([clean_note, ""])
    plain_lines.append(f"Title: {article_title}")
    if article_summary.strip():
        plain_lines.append(f"Summary: {article_summary.strip()}")
    if is_restricted:
        plain_lines.append(f"Note: {restricted_notice}")
    plain_lines.extend(["", f"{cta_label}: {doc_url}", ""])
    if footer_text.strip():
        plain_lines.extend([footer_text.strip(), ""])

    esc_title = html.escape(article_title)
    esc_summary = html.escape(article_summary.strip())
    esc_url = html.escape(doc_url, quote=True)
    esc_cta = html.escape(cta_label)

    parts = [_body_text_to_html(raw_body_tpl, ctx)]
    if clean_note and not note_in_body:
        esc_note = html.escape(clean_note).replace("\n", "<br>")
        parts.append(
            f"<div style=\"margin:14px 0;padding:12px 14px;background:#ECF7F1;border-left:4px solid {accent};"
            f"border-radius:0 8px 8px 0;\">{esc_note}</div>"
        )
    parts.append(
        "<div style=\"margin:16px 0;padding:14px 16px;background:#F6FAF8;border:1px solid #DCEAE2;border-radius:10px;\">"
        f"<div style=\"font-size:16px;font-weight:700;color:#10221B;\">{esc_title}</div>"
        + (f"<div style=\"margin-top:6px;font-size:13px;color:#4B6359;\">{esc_summary}</div>" if esc_summary else "")
        + (
            f"<div style=\"margin-top:8px;font-size:12px;color:#92400E;\">{html.escape(restricted_notice)}</div>"
            if is_restricted
            else ""
        )
        + "</div>"
    )
    parts.append(
        "<p style=\"margin:20px 0;\">"
        f"<a href=\"{esc_url}\" style=\"display:inline-block;background:{accent};color:#FFFFFF;"
        f"text-decoration:none;font-weight:600;padding:11px 20px;border-radius:8px;\">{esc_cta}</a>"
        "</p>"
        "<p style=\"margin-bottom:0;font-size:12px;color:#4B6359;\">Direct link: "
        f"<a href=\"{esc_url}\" style=\"color:{accent};word-break:break-all;\">{esc_url}</a></p>"
    )

    msg = EmailMessage()
    msg["Subject"] = clean_subject
    msg["From"] = formataddr((_clean_header(cfg["from_name"]), cfg["from_email"]))
    msg["To"] = _clean_header(to_email)
    if is_valid_email(reply_to_email):
        msg["Reply-To"] = _clean_header(reply_to_email)
    elif is_valid_email(cfg["support_email"]):
        msg["Reply-To"] = _clean_header(cfg["support_email"])
    msg.set_content("\n".join(plain_lines))
    msg.add_alternative(
        _build_html_shell(site_name, heading, "".join(parts), cfg["support_email"], accent_color=accent, footer_text=footer_text),
        subtype="html",
    )
    return msg


def build_test_email(
    cfg: dict[str, Any],
    to_email: str,
    sender_name: str,
    template: dict[str, Any] | None = None,
) -> EmailMessage:
    """Build a brief SMTP test message using active template settings."""
    tpl = template or get_default_email_template_def("test_email") or {}
    site_name = cfg["site_name"]
    accent = normalize_accent_color(tpl.get("accent_color"))
    ctx = {
        "site_name": site_name,
        "sender_name": sender_name,
        "support_email": cfg.get("support_email", ""),
    }

    subject = _clean_header(render_template_text(tpl.get("subject_template") or "Test email from {{site_name}}", ctx))[:200]
    heading = render_template_text(tpl.get("heading_template") or "SMTP Test Email", ctx) or "SMTP Test Email"
    footer_text = render_template_text(tpl.get("footer_text") or "", ctx)
    raw_body = tpl.get("body_text") or "This is a test email from {{site_name}}.\n\nSent by {{sender_name}}. Your SMTP settings are working."
    plain = render_template_text(raw_body, ctx).strip()
    if footer_text.strip():
        plain = f"{plain}\n\n{footer_text.strip()}"
    plain += "\n"
    body_html = _body_text_to_html(raw_body, ctx)

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((_clean_header(cfg["from_name"]), cfg["from_email"]))
    msg["To"] = _clean_header(to_email)
    if is_valid_email(cfg["support_email"]):
        msg["Reply-To"] = _clean_header(cfg["support_email"])
    msg.set_content(plain)
    msg.add_alternative(
        _build_html_shell(site_name, heading, body_html, cfg["support_email"], accent_color=accent, footer_text=footer_text),
        subtype="html",
    )
    return msg


# Gene - Dec, 17, 2026: Accept fallback request base_url for email template previews
# def render_email_template_preview(cfg: dict[str, Any], template: dict[str, Any]) -> dict[str, str]:
#     """Render live subject, HTML, and plain text previews for an email template using sample data."""
#     category = str(template.get("category") or "document_share")
#     sample = dict(EMAIL_TEMPLATE_SAMPLE_CONTEXT.get(category, EMAIL_TEMPLATE_SAMPLE_CONTEXT["document_share"]))
#     base_url = (cfg.get("public_base_url") or "https://help.myflo.com.au").strip().rstrip("/")
def render_email_template_preview(
    cfg: dict[str, Any],
    template: dict[str, Any],
    base_url: str | None = None,
) -> dict[str, str]:
    """Render live subject, HTML, and plain text previews for an email template using sample data."""
    category = str(template.get("category") or "document_share")
    sample = dict(EMAIL_TEMPLATE_SAMPLE_CONTEXT.get(category, EMAIL_TEMPLATE_SAMPLE_CONTEXT["document_share"]))
    resolved_base = (cfg.get("public_base_url") or base_url or "https://help.myflo.com.au").strip().rstrip("/")
    sample["site_name"] = cfg.get("site_name") or "myFLO Help Center"
    sample["support_email"] = cfg.get("support_email") or "support@myflo.com.au"

    if category == "user_reset":
        msg = build_user_reset_email(
            cfg=cfg,
            to_email="alex@myflo.com.au",
            full_name=sample["recipient_name"],
            login_id=sample["login_id"],
            sender_name=sample["sender_name"],
            # reset_url=f"{base_url}/reset-password?token=sample-preview-token",
            # login_url=f"{base_url}/login",
            reset_url=f"{resolved_base}/reset-password?token=sample-preview-token",
            login_url=f"{resolved_base}/login",
            template=template,
        )
    elif category == "test_email":
        msg = build_test_email(
            cfg=cfg,
            to_email="admin@myflo.com.au",
            sender_name=sample["sender_name"],
            template=template,
        )
    else:
        msg = build_document_share_email(
            cfg=cfg,
            to_email="reader@myflo.com.au",
            article_title=sample["article_title"],
            article_summary=sample["article_summary"],
            # doc_url=f"{base_url}/docs/job-scheduler-date-range",
            doc_url=f"{resolved_base}/docs/job-scheduler-date-range",
            sender_name=sample["sender_name"],
            reply_to_email=sample["support_email"],
            subject=None,
            note=sample["note"],
            is_restricted=False,
            template=template,
        )

    html_part = msg.get_body(preferencelist=("html",))
    plain_part = msg.get_body(preferencelist=("plain",))
    return {
        "subject": str(msg["Subject"] or ""),
        "html": str(html_part.get_content() if html_part else ""),
        "plain": str(plain_part.get_content() if plain_part else ""),
    }


def send_smtp_messages(
    cfg: dict[str, Any],
    messages: list[EmailMessage],
    template_category: str = "",
) -> dict[str, Any]:
    """Send one or more messages over a single SMTP session and report per-recipient outcomes."""
    if not cfg.get("enabled", True):
        raise EmailDeliveryError("Email sending is currently disabled.")
    if not cfg.get("configured"):
        raise EmailDeliveryError("Email (SMTP) is not configured.")
    if not messages:
        return {"sent_to": [], "failed": []}

    host = cfg["host"]
    port = int(cfg["port"])
    username = cfg["username"]
    password = cfg["password"]

    try:
        if cfg["use_ssl"]:
            server_cm = smtplib.SMTP_SSL(host, port, timeout=15, context=ssl.create_default_context())
        else:
            server_cm = smtplib.SMTP(host, port, timeout=15)

        with server_cm as server:
            server.ehlo()
            if cfg["use_tls"] and not cfg["use_ssl"]:
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
            # Gene - Dec 17, 2026: Mandrill requires SMTP AUTH and accepts any non-empty username with the API key
            login_user = username or ((cfg.get("from_email") or "myflohelp") if cfg.get("provider") == "mandrill" and password else "")
            if login_user:
                server.login(login_user, password)

            sent_to: list[str] = []
            failed: list[dict[str, str]] = []
            for msg in messages:
                recipient = str(msg["To"] or "").strip()
                try:
                    if cfg.get("provider") == "mandrill":
                        _apply_mandrill_headers(msg, cfg, template_category=template_category)
                    server.send_message(msg)
                    sent_to.append(recipient)
                except smtplib.SMTPException as exc:
                    failed.append({"email": recipient, "error": _sanitize_error(exc, password)})
            return {"sent_to": sent_to, "failed": failed}
    except (smtplib.SMTPException, OSError, ssl.SSLError, TimeoutError) as exc:
        raise EmailDeliveryError(_sanitize_error(exc, password)) from exc


# Gene - Dec, 17, 2026: Resend REST API sender with batch support and secret redaction
def _message_to_resend_payload(msg: EmailMessage) -> dict[str, Any]:
    """Convert an EmailMessage into a Resend REST API JSON payload."""
    html_part = msg.get_body(preferencelist=("html",))
    plain_part = msg.get_body(preferencelist=("plain",))
    payload: dict[str, Any] = {
        "from": str(msg["From"] or "").strip(),
        "to": [str(msg["To"] or "").strip()],
        "subject": str(msg["Subject"] or "").strip(),
    }
    if html_part is not None:
        payload["html"] = str(html_part.get_content() or "")
    if plain_part is not None:
        payload["text"] = str(plain_part.get_content() or "")
    reply_to = str(msg["Reply-To"] or "").strip()
    if reply_to:
        payload["reply_to"] = reply_to
    return payload


def send_resend_messages(
    cfg: dict[str, Any],
    messages: list[EmailMessage],
    template_category: str = "",
) -> dict[str, Any]:
    """Send one or more messages over HTTPS through the Resend API."""
    if not cfg.get("enabled", True):
        raise EmailDeliveryError("Email sending is currently disabled.")
    api_key = (cfg.get("resend_api_key") or "").strip()
    if not cfg.get("configured") or not api_key:
        raise EmailDeliveryError("Resend API key or From Email is not configured.")
    if not messages:
        return {"sent_to": [], "failed": []}

    payloads = [_message_to_resend_payload(m) for m in messages]
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=20.0) as client:
            if len(payloads) == 1:
                resp = client.post(RESEND_API_URL, headers=headers, json=payloads[0])
            else:
                resp = client.post(RESEND_BATCH_URL, headers=headers, json=payloads)
        if resp.status_code >= 400:
            detail = ""
            try:
                err_data = resp.json()
                if isinstance(err_data, dict):
                    detail = str(err_data.get("message") or err_data.get("name") or "").strip()
            except Exception:
                detail = ""
            # Gene - Dec, 17, 2026: Keep longer Resend error messages intact (up to 450 chars) for sandbox details
            # if not detail:
            #     detail = (resp.text or "").strip()[:250] or f"HTTP {resp.status_code}"
            # if api_key:
            #     detail = detail.replace(api_key, "***")
            # raise EmailDeliveryError(f"Resend error ({resp.status_code}): {detail}"[:300])
            if not detail:
                detail = (resp.text or "").strip()[:380] or f"HTTP {resp.status_code}"
            if api_key:
                detail = detail.replace(api_key, "***")
            raise EmailDeliveryError(f"Resend error ({resp.status_code}): {detail}"[:450])
        # return {"sent_to": [p["to"][0] for p in payloads], "failed": []}
        # Gene - Dec, 17, 2026: Capture returned Resend message IDs for webhook delivery tracking
        message_ids: dict[str, str] = {}
        try:
            ok_data = resp.json()
        except Exception:
            ok_data = None
        if len(payloads) == 1 and isinstance(ok_data, dict) and ok_data.get("id"):
            message_ids[payloads[0]["to"][0]] = str(ok_data["id"])[:120]
        elif len(payloads) > 1 and isinstance(ok_data, dict) and isinstance(ok_data.get("data"), list):
            for p, item in zip(payloads, ok_data["data"]):
                if isinstance(item, dict) and item.get("id"):
                    message_ids[p["to"][0]] = str(item["id"])[:120]
        return {"sent_to": [p["to"][0] for p in payloads], "failed": [], "message_ids": message_ids}
    except (httpx.HTTPError, OSError) as exc:
        raise EmailDeliveryError(_sanitize_error(exc, api_key)) from exc


# Gene - Dec, 17, 2026: Verify Svix HMAC-SHA256 signature headers on incoming Resend webhooks
def verify_resend_webhook_signature(
    raw_body: bytes,
    svix_id: str,
    svix_timestamp: str,
    svix_signature: str,
    secret: str,
    tolerance_seconds: int = 300,
) -> bool:
    """Verify Resend/Svix webhook HMAC signature and timestamp window."""
    if not raw_body or not svix_id or not svix_timestamp or not svix_signature or not secret:
        return False
    try:
        ts = int(svix_timestamp.strip())
    except ValueError:
        return False
    if abs(time.time() - ts) > tolerance_seconds:
        return False
    secret_raw = secret.strip()
    if secret_raw.startswith("whsec_"):
        secret_raw = secret_raw[6:]
    try:
        key = base64.b64decode(secret_raw)
        body_text = raw_body.decode("utf-8")
    except Exception:
        return False
    if not key:
        return False
    signed = f"{svix_id.strip()}.{svix_timestamp.strip()}.{body_text}".encode("utf-8")
    expected = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode("ascii")
    for token in svix_signature.split():
        if token.startswith("v1,") and hmac.compare_digest(token[3:], expected):
            return True
    return False


def send_email_messages(
    cfg: dict[str, Any],
    messages: list[EmailMessage],
    template_category: str = "",
) -> dict[str, Any]:
    """Dispatch outgoing messages through Resend API or SMTP based on active provider."""
    if cfg.get("provider") == "resend":
        return send_resend_messages(cfg, messages, template_category=template_category)
    return send_smtp_messages(cfg, messages, template_category=template_category)
