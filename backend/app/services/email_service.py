# Gene - Dec, 17, 2026: SMTP configuration, email validation, link resolution, and message builders
from email.message import EmailMessage
from email.utils import formataddr
import html
import re
import smtplib
import sqlite3
import ssl
from typing import Any
from fastapi import Request
from ..auth import _is_https_request
from ..config import get_settings

MAX_RECIPIENTS = 20
_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$")
_HOST_RE = re.compile(r"^[A-Za-z0-9.\-:[\]]+$")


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


def get_smtp_config(conn: sqlite3.Connection) -> dict[str, Any]:
    """Load SMTP and site email settings from app_settings with .env fallback."""
    settings = get_settings()
    rows = conn.execute(
        """
        SELECT key, value FROM app_settings
        WHERE key IN (
            'site_name', 'support_email', 'public_base_url',
            'smtp_host', 'smtp_port', 'smtp_username', 'smtp_password',
            'smtp_use_tls', 'smtp_use_ssl', 'smtp_from_email', 'smtp_from_name'
        )
        """
    ).fetchall()
    kv = {r["key"]: r["value"] for r in rows}

    site_name = (kv.get("site_name") or "myFLO Help Center").strip() or "myFLO Help Center"
    support_email = (kv.get("support_email") or "support@myflo.com.au").strip()
    public_base_url = (kv.get("public_base_url") or settings.myflo_public_base_url or "").strip().rstrip("/")
    host = (kv.get("smtp_host") or settings.myflo_smtp_host or "").strip()

    raw_port = (kv.get("smtp_port") or "").strip()
    if raw_port.isdigit() and 1 <= int(raw_port) <= 65535:
        port = int(raw_port)
    elif 1 <= int(settings.myflo_smtp_port or 0) <= 65535:
        port = int(settings.myflo_smtp_port)
    else:
        port = 587

    username = (kv.get("smtp_username") or settings.myflo_smtp_username or "").strip()
    password = (kv.get("smtp_password") or settings.myflo_smtp_password or "").strip()
    use_ssl = _parse_bool(kv.get("smtp_use_ssl"), bool(settings.myflo_smtp_use_ssl))
    use_tls = False if use_ssl else _parse_bool(kv.get("smtp_use_tls"), bool(settings.myflo_smtp_use_tls))

    from_email = (kv.get("smtp_from_email") or settings.myflo_smtp_from_email or "").strip()
    if not from_email:
        if is_valid_email(username):
            from_email = username
        elif is_valid_email(support_email):
            from_email = support_email

    from_name = (kv.get("smtp_from_name") or settings.myflo_smtp_from_name or site_name).strip() or site_name
    configured = bool(host and from_email and is_valid_email(from_email))
    expire_hours = max(1, min(168, int(settings.myflo_reset_token_expire_hours or 24)))

    return {
        "site_name": site_name,
        "support_email": support_email,
        "public_base_url": public_base_url,
        "host": host,
        "port": port,
        "username": username,
        "password": password,
        "password_set": bool(password),
        "use_tls": use_tls,
        "use_ssl": use_ssl,
        "from_email": from_email,
        "from_name": from_name,
        "configured": configured,
        "reset_expire_hours": expire_hours,
    }


def is_email_configured(conn: sqlite3.Connection) -> bool:
    """Return True when minimum SMTP host and valid From address are set."""
    return bool(get_smtp_config(conn)["configured"])


def resolve_public_base_url(request: Request, cfg: dict[str, Any]) -> str:
    """Resolve the public site origin for email links from config or proxy headers."""
    configured_url = (cfg.get("public_base_url") or "").strip().rstrip("/")
    if configured_url:
        return configured_url

    scheme = "https" if _is_https_request(request) else "http"
    forwarded_host = (request.headers.get("x-forwarded-host") or "").split(",")[0].strip()
    host = forwarded_host or (request.headers.get("host") or "").strip() or (request.url.netloc or "").strip()
    host = re.sub(r"\s+", "", host)
    if not host or not _HOST_RE.match(host):
        host = (request.url.netloc or "localhost").strip()
    return f"{scheme}://{host}".rstrip("/")


def _sanitize_error(exc: Exception, password: str) -> str:
    msg = str(exc).strip() or exc.__class__.__name__
    if password:
        msg = msg.replace(password, "***")
    return msg[:300]


def _build_html_shell(site_name: str, heading: str, body_html: str, support_email: str) -> str:
    esc_site = html.escape(site_name)
    esc_heading = html.escape(heading)
    esc_support = html.escape(support_email)
    footer_contact = f"Need help? Contact {esc_support}." if esc_support else ""
    return (
        "<!doctype html><html><body style=\"margin:0;padding:24px;background:#F6FAF8;"
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:#10221B;\">"
        "<div style=\"max-width:600px;margin:0 auto;background:#FFFFFF;border:1px solid #E2EDE7;"
        "border-radius:14px;overflow:hidden;\">"
        "<div style=\"background:#0A8F5C;padding:18px 24px;color:#FFFFFF;\">"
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
) -> EmailMessage:
    """Build a staff password-change and sign-in link email."""
    site_name = cfg["site_name"]
    expire_hours = int(cfg["reset_expire_hours"])
    greet_name = full_name.strip() or login_id
    esc_name = html.escape(greet_name)
    esc_login = html.escape(login_id)
    esc_sender = html.escape(sender_name)
    esc_reset = html.escape(reset_url, quote=True)
    esc_login_url = html.escape(login_url, quote=True)

    plain = (
        f"Hi {greet_name},\n\n"
        f"{sender_name} sent you a link to set your password and sign in to {site_name}.\n\n"
        f"Username / Email: {login_id}\n"
        f"Set Password & Sign In: {reset_url}\n\n"
        f"This link works once and expires in {expire_hours} hours.\n"
        f"After you set your password, you can sign in anytime at: {login_url}\n\n"
        "If you did not expect this email, you can ignore it.\n"
    )

    body_html = (
        f"<p style=\"margin-top:0;\">Hi {esc_name},</p>"
        f"<p>{esc_sender} sent you a link to set your password and sign in to <strong>{html.escape(site_name)}</strong>.</p>"
        "<div style=\"margin:16px 0;padding:12px 14px;background:#F6FAF8;border:1px solid #DCEAE2;border-radius:10px;font-size:13px;\">"
        f"<strong>Username / Email:</strong> <span style=\"font-family:monospace;\">{esc_login}</span>"
        "</div>"
        "<p style=\"margin:20px 0;\">"
        f"<a href=\"{esc_reset}\" style=\"display:inline-block;background:#0A8F5C;color:#FFFFFF;"
        "text-decoration:none;font-weight:600;padding:11px 20px;border-radius:8px;\">Change Password &amp; Sign In</a>"
        "</p>"
        f"<p style=\"font-size:12px;color:#4B6359;\">This link works once and expires in {expire_hours} hours. "
        "If the button does not open, copy this link into your browser:<br>"
        f"<a href=\"{esc_reset}\" style=\"color:#0A8F5C;word-break:break-all;\">{esc_reset}</a></p>"
        f"<p style=\"font-size:12px;color:#4B6359;\">Sign-in page for later use: "
        f"<a href=\"{esc_login_url}\" style=\"color:#0A8F5C;\">{esc_login_url}</a></p>"
        "<p style=\"margin-bottom:0;font-size:12px;color:#4B6359;\">If you did not expect this email, you can ignore it.</p>"
    )

    msg = EmailMessage()
    msg["Subject"] = _clean_header(f"Set your password for {site_name}")
    msg["From"] = formataddr((_clean_header(cfg["from_name"]), cfg["from_email"]))
    msg["To"] = _clean_header(to_email)
    if is_valid_email(cfg["support_email"]):
        msg["Reply-To"] = _clean_header(cfg["support_email"])
    msg.set_content(plain)
    msg.add_alternative(_build_html_shell(site_name, "Set your password", body_html, cfg["support_email"]), subtype="html")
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
) -> EmailMessage:
    """Build an email sharing a Help Center document link with one recipient."""
    site_name = cfg["site_name"]
    clean_subject = _clean_header(subject or "")[:200]
    if not clean_subject:
        clean_subject = _clean_header(f"{article_title} - {site_name}")[:200]

    clean_note = note.strip()[:2000]
    plain_lines = [
        f"{sender_name} shared a guide with you from {site_name}.",
        "",
    ]
    if clean_note:
        plain_lines.extend([clean_note, ""])
    plain_lines.append(f"Title: {article_title}")
    if article_summary.strip():
        plain_lines.append(f"Summary: {article_summary.strip()}")
    if is_restricted:
        plain_lines.append("Note: You will need to sign in with a staff account to open this guide.")
    plain_lines.extend(["", f"Open Guide: {doc_url}", ""])

    esc_sender = html.escape(sender_name)
    esc_site = html.escape(site_name)
    esc_title = html.escape(article_title)
    esc_summary = html.escape(article_summary.strip())
    esc_url = html.escape(doc_url, quote=True)

    parts = [f"<p style=\"margin-top:0;\">{esc_sender} shared a guide with you from <strong>{esc_site}</strong>.</p>"]
    if clean_note:
        esc_note = html.escape(clean_note).replace("\n", "<br>")
        parts.append(
            "<div style=\"margin:14px 0;padding:12px 14px;background:#ECF7F1;border-left:4px solid #0A8F5C;"
            f"border-radius:0 8px 8px 0;\">{esc_note}</div>"
        )
    parts.append(
        "<div style=\"margin:16px 0;padding:14px 16px;background:#F6FAF8;border:1px solid #DCEAE2;border-radius:10px;\">"
        f"<div style=\"font-size:16px;font-weight:700;color:#10221B;\">{esc_title}</div>"
        + (f"<div style=\"margin-top:6px;font-size:13px;color:#4B6359;\">{esc_summary}</div>" if esc_summary else "")
        + (
            "<div style=\"margin-top:8px;font-size:12px;color:#92400E;\">You will need to sign in with a staff account to open this guide.</div>"
            if is_restricted
            else ""
        )
        + "</div>"
    )
    parts.append(
        "<p style=\"margin:20px 0;\">"
        f"<a href=\"{esc_url}\" style=\"display:inline-block;background:#0A8F5C;color:#FFFFFF;"
        "text-decoration:none;font-weight:600;padding:11px 20px;border-radius:8px;\">Open Guide</a>"
        "</p>"
        "<p style=\"margin-bottom:0;font-size:12px;color:#4B6359;\">Direct link: "
        f"<a href=\"{esc_url}\" style=\"color:#0A8F5C;word-break:break-all;\">{esc_url}</a></p>"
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
    msg.add_alternative(_build_html_shell(site_name, article_title, "".join(parts), cfg["support_email"]), subtype="html")
    return msg


def build_test_email(cfg: dict[str, Any], to_email: str, sender_name: str) -> EmailMessage:
    """Build a brief SMTP test message triggered from Studio Settings."""
    site_name = cfg["site_name"]
    esc_sender = html.escape(sender_name)
    esc_site = html.escape(site_name)

    plain = (
        f"This is a test email from {site_name}.\n\n"
        f"Sent by: {sender_name}\n"
        "Your SMTP settings are working.\n"
    )
    body_html = (
        f"<p style=\"margin-top:0;\">This is a test email from <strong>{esc_site}</strong>.</p>"
        f"<p>Sent by {esc_sender}. Your SMTP settings are working.</p>"
    )

    msg = EmailMessage()
    msg["Subject"] = _clean_header(f"Test email from {site_name}")
    msg["From"] = formataddr((_clean_header(cfg["from_name"]), cfg["from_email"]))
    msg["To"] = _clean_header(to_email)
    if is_valid_email(cfg["support_email"]):
        msg["Reply-To"] = _clean_header(cfg["support_email"])
    msg.set_content(plain)
    msg.add_alternative(_build_html_shell(site_name, "SMTP Test Email", body_html, cfg["support_email"]), subtype="html")
    return msg


def send_smtp_messages(cfg: dict[str, Any], messages: list[EmailMessage]) -> dict[str, Any]:
    """Send one or more messages over a single SMTP session and report per-recipient outcomes."""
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
            if username:
                server.login(username, password)

            sent_to: list[str] = []
            failed: list[dict[str, str]] = []
            for msg in messages:
                recipient = str(msg["To"] or "").strip()
                try:
                    server.send_message(msg)
                    sent_to.append(recipient)
                except smtplib.SMTPException as exc:
                    failed.append({"email": recipient, "error": _sanitize_error(exc, password)})
            return {"sent_to": sent_to, "failed": failed}
    except (smtplib.SMTPException, OSError, ssl.SSLError, TimeoutError) as exc:
        raise EmailDeliveryError(_sanitize_error(exc, password)) from exc
