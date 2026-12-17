# Gene - Dec 17, 2026: Fast SQLite WAL audit trail and outgoing email delivery log helpers
import json
import re
import sqlite3
from typing import Any
from fastapi import Request
from ..database import utc_now_iso
from ..rate_limit import get_client_ip

_SENSITIVE_PARAM_RE = re.compile(
    r"([?&#](?:token|access_token|password|key)=)([^&\s\"'<>]+)",
    re.IGNORECASE,
)


def redact_sensitive_text(text: str) -> str:
    """Redact sensitive token/password URL parameters before persisting previews or details."""
    return _SENSITIVE_PARAM_RE.sub(r"\1[REDACTED]", str(text or ""))


def sanitize_csv_cell(value: Any) -> str:
    """Neutralize spreadsheet formula-injection prefixes and NUL bytes in CSV exports."""
    if value is None:
        return ""
    text = str(value).replace("\x00", "")
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def log_audit(
    conn: sqlite3.Connection,
    action: str,
    entity_type: str,
    entity_id: Any = "",
    target_label: str = "",
    summary: str = "",
    user: dict[str, Any] | None = None,
    actor_email: str = "",
    actor_name: str = "",
    actor_role: str = "",
    status: str = "success",
    request: Request | None = None,
    details: dict[str, Any] | None = None,
    created_at: str | None = None,
    commit: bool = False,
) -> None:
    """Insert a denormalized audit record inside the active SQLite transaction."""
    actor_id = user.get("id") if user else None
    resolved_email = ((user.get("email") if user else None) or actor_email or "")[:200]
    resolved_name = ((user.get("full_name") if user else None) or actor_name or "")[:200]
    resolved_role = ((user.get("access_level_slug") or user.get("role")) if user else actor_role) or ""
    resolved_role = str(resolved_role)[:40]

    safe_status = "failed" if status == "failed" else "success"
    ip_address = get_client_ip(request)[:64] if request is not None else ""
    user_agent = ((request.headers.get("user-agent") or "")[:200]) if request is not None else ""
    clean_summary = redact_sensitive_text(summary)[:500]
    clean_target = str(target_label or "")[:200]
    clean_entity_id = str(entity_id if entity_id is not None else "")[:80]

    if details:
        raw_details = redact_sensitive_text(json.dumps(details, ensure_ascii=False, default=str))
        if len(raw_details) > 4000:
            details_json = json.dumps({"truncated": True, "preview": raw_details[:3800]}, ensure_ascii=False)
        else:
            details_json = raw_details
    else:
        details_json = "{}"

    conn.execute(
        """
        INSERT INTO audit_logs (
            actor_id, actor_email, actor_name, actor_role,
            action, entity_type, entity_id, target_label,
            summary, status, ip_address, user_agent, details_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            actor_id,
            resolved_email,
            resolved_name,
            resolved_role,
            str(action)[:80],
            str(entity_type)[:60],
            clean_entity_id,
            clean_target,
            clean_summary,
            safe_status,
            ip_address,
            user_agent,
            details_json,
            created_at or utc_now_iso(),
        ),
    )
    if commit:
        conn.commit()


def log_email_delivery(
    conn: sqlite3.Connection,
    template_key: str,
    recipient_email: str,
    subject: str,
    status: str,
    error_message: str = "",
    smtp_host: str = "",
    smtp_port: int = 0,
    from_email: str = "",
    user: dict[str, Any] | None = None,
    related_entity_type: str = "",
    related_entity_id: Any = "",
    related_label: str = "",
    body_preview: str = "",
    duration_ms: int = 0,
    request: Request | None = None,
    created_at: str | None = None,
    # Gene - Dec, 17, 2026: Store provider message ID for webhook delivery status matching
    provider_message_id: str = "",
) -> None:
    """Record one per-recipient outgoing email delivery outcome with token redaction."""
    actor_id = user.get("id") if user else None
    actor_email = (user.get("email") or "")[:200] if user else ""
    actor_name = (user.get("full_name") or "")[:200] if user else ""
    safe_status = "sent" if status == "sent" else "failed"
    ip_address = get_client_ip(request)[:64] if request is not None else ""
    clean_preview = redact_sensitive_text(body_preview)[:1000]

    # conn.execute(
    #     """
    #     INSERT INTO email_logs (
    #         template_key, recipient_email, subject, status, error_message,
    #         smtp_host, smtp_port, from_email,
    #         actor_id, actor_email, actor_name,
    #         related_entity_type, related_entity_id, related_label,
    #         body_preview, duration_ms, ip_address, created_at
    #     ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    #     """,
    #     ...
    # )
    conn.execute(
        """
        INSERT INTO email_logs (
            template_key, recipient_email, subject, status, error_message,
            smtp_host, smtp_port, from_email, provider_message_id,
            actor_id, actor_email, actor_name,
            related_entity_type, related_entity_id, related_label,
            body_preview, duration_ms, ip_address, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(template_key or "")[:80],
            str(recipient_email or "")[:254],
            str(subject or "")[:250],
            safe_status,
            str(error_message or "")[:500],
            str(smtp_host or "")[:200],
            int(smtp_port or 0),
            str(from_email or "")[:254],
            str(provider_message_id or "")[:120],
            actor_id,
            actor_email,
            actor_name,
            str(related_entity_type or "")[:60],
            str(related_entity_id if related_entity_id is not None else "")[:80],
            str(related_label or "")[:200],
            clean_preview,
            max(0, int(duration_ms or 0)),
            ip_address,
            created_at or utc_now_iso(),
        ),
    )
