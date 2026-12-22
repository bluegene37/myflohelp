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


# Gene - Dec 22, 2026: Structured field-level change diff helpers for per-record audit history
def _normalize_compare_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, bool):
        return value
    if isinstance(value, (list, tuple)):
        return [str(v).strip() for v in value]
    if isinstance(value, dict):
        return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    if isinstance(value, str):
        return value
    return value


def _format_audit_value(value: Any, *, max_len: int = 180, long_text: bool = False) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (list, tuple)):
        if not value:
            return ""
        items = [str(v).strip() for v in value[:15]]
        joined = ", ".join(items)
        if len(value) > 15:
            joined += f" (+{len(value) - 15} more)"
        redacted = redact_sensitive_text(joined)
        return redacted if len(redacted) <= max_len else redacted[: max_len - 3] + "..."
    if isinstance(value, dict):
        dumped = redact_sensitive_text(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str))
        return dumped if len(dumped) <= max_len else dumped[: max_len - 3] + "..."
    raw = str(value)
    if long_text:
        collapsed = re.sub(r"\s+", " ", redact_sensitive_text(raw)).strip()
        if not collapsed:
            return ""
        preview = collapsed if len(collapsed) <= max_len else collapsed[: max_len - 3] + "..."
        return f"{preview} ({len(raw)} chars)"
    redacted = redact_sensitive_text(raw)
    return redacted if len(redacted) <= max_len else redacted[: max_len - 3] + "..."


def _default_field_label(field_name: str) -> str:
    return field_name.replace("_", " ").strip().title()


def compute_field_changes(
    before: dict[str, Any] | None,
    after: dict[str, Any],
    fields: list[str] | tuple[str, ...] | None = None,
    *,
    labels: dict[str, str] | None = None,
    redacted_fields: set[str] | frozenset[str] = frozenset(),
    long_text_fields: set[str] | frozenset[str] = frozenset(),
    max_len: int = 180,
) -> list[dict[str, str]]:
    """Return structured Before/After diffs for changed fields without leaking secret values."""
    keys = list(fields) if fields is not None else list(after.keys())
    label_map = labels or {}
    changes: list[dict[str, str]] = []

    for key in keys:
        label = label_map.get(key) or _default_field_label(key)
        if key in redacted_fields:
            if after.get(key):
                changes.append(
                    {
                        "field": key,
                        "label": label,
                        "from": "[REDACTED]",
                        "to": "[UPDATED]",
                    }
                )
            continue

        new_raw = after.get(key)
        is_long = key in long_text_fields
        if before is None:
            formatted_new = _format_audit_value(new_raw, max_len=max_len, long_text=is_long)
            if formatted_new == "":
                continue
            if isinstance(new_raw, list) and not new_raw:
                continue
            changes.append(
                {
                    "field": key,
                    "label": label,
                    "from": "",
                    "to": formatted_new,
                }
            )
            continue

        old_raw = before.get(key)
        if _normalize_compare_value(old_raw) == _normalize_compare_value(new_raw):
            continue
        changes.append(
            {
                "field": key,
                "label": label,
                "from": _format_audit_value(old_raw, max_len=max_len, long_text=is_long),
                "to": _format_audit_value(new_raw, max_len=max_len, long_text=is_long),
            }
        )

    return changes


def compute_bool_map_diff(
    before_map: dict[str, Any] | None,
    after_map: dict[str, Any] | None,
) -> tuple[str, str] | None:
    """Return compact human-readable diff summary for boolean flag maps (menus/permissions)."""
    old_enabled = {str(k) for k, v in (before_map or {}).items() if v}
    new_enabled = {str(k) for k, v in (after_map or {}).items() if v}
    added = sorted(new_enabled - old_enabled)
    removed = sorted(old_enabled - new_enabled)
    if not added and not removed:
        return None

    def _cap(items: list[str], prefix: str) -> str:
        shown = [f"{prefix}{k}" for k in items[:10]]
        if len(items) > 10:
            shown.append(f"+{len(items) - 10} more")
        return ", ".join(shown)

    before_parts = [f"{len(old_enabled)} enabled"]
    if removed:
        before_parts.append(_cap(removed, "-"))
    after_parts = [f"{len(new_enabled)} enabled"]
    if added:
        after_parts.append(_cap(added, "+"))
    return (" | ".join(before_parts), " | ".join(after_parts))


def format_changes_summary(base_summary: str, changes: list[dict[str, Any]]) -> str:
    """Append changed field labels to an audit summary for scannable global logs."""
    if not changes:
        return base_summary
    labels = [str(c.get("label") or c.get("field") or "").strip() for c in changes if c.get("label") or c.get("field")]
    if not labels:
        return base_summary
    shown = ", ".join(labels[:4])
    if len(labels) > 4:
        shown += f" +{len(labels) - 4} more"
    return f"{base_summary} [Changed: {shown}]"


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
        # Gene - Dec 22, 2026: Raise cap so structured field-level change diffs serialize without truncation
        if len(raw_details) > 8000:
            details_json = json.dumps({"truncated": True, "preview": raw_details[:7800]}, ensure_ascii=False)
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
