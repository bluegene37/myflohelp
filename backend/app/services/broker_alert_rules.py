# Gene - Dec 27, 2026: Persistent SQLite-backed alert & warning rules store for Studio Broker Monitor
from __future__ import annotations

import copy
import json
import secrets
import sqlite3
from typing import Any

from ..database import utc_now_iso

BROKER_ALERT_RULES_KEY = "broker_monitor_alert_rules"
MAX_BROKER_ALERT_RULES = 100

ALLOWED_RULE_FIELDS: frozenset[str] = frozenset(
    {
        "table",
        "status",
        "elapse",
        "distinctPrograms",
        "appCount",
        "appName",
        "progName",
        "server",
        "response",
    }
)

_FIELD_ALIASES: dict[str, str] = {
    "table": "table",
    "bucket": "table",
    "status": "status",
    "elapse": "elapse",
    "elapsed": "elapse",
    "elapsed_sec": "elapse",
    "distinctprograms": "distinctPrograms",
    "distinct_programs": "distinctPrograms",
    "appcount": "appCount",
    "app_count": "appCount",
    "appname": "appName",
    "app_name": "appName",
    "app": "appName",
    "progname": "progName",
    "prog_name": "progName",
    "program": "progName",
    "server": "server",
    "servername": "server",
    "server_name": "server",
    "response": "response",
    "responsetext": "response",
    "response_text": "response",
}

ALLOWED_RULE_OPS: frozenset[str] = frozenset(
    {
        "contains",
        "notContains",
        "equals",
        "notEquals",
        "greater",
        "greaterOrEqual",
        "less",
        "lessOrEqual",
        "startsWith",
        "endsWith",
    }
)

_OP_ALIASES: dict[str, str] = {
    "contains": "contains",
    "notcontains": "notContains",
    "not_contains": "notContains",
    "equals": "equals",
    "eq": "equals",
    "==": "equals",
    "notequals": "notEquals",
    "not_equals": "notEquals",
    "neq": "notEquals",
    "!=": "notEquals",
    "greater": "greater",
    "gt": "greater",
    ">": "greater",
    "greaterorequal": "greaterOrEqual",
    "greater_or_equal": "greaterOrEqual",
    "gte": "greaterOrEqual",
    ">=": "greaterOrEqual",
    "less": "less",
    "lt": "less",
    "<": "less",
    "lessorequal": "lessOrEqual",
    "less_or_equal": "lessOrEqual",
    "lte": "lessOrEqual",
    "<=": "lessOrEqual",
    "startswith": "startsWith",
    "starts_with": "startsWith",
    "endswith": "endsWith",
    "ends_with": "endsWith",
}

ALLOWED_SEVERITIES: frozenset[str] = frozenset({"critical", "warning", "info"})
ALLOWED_KINDS: frozenset[str] = frozenset({"alert", "warning"})

# Gene - Dec 27, 2026: Default production Broker Monitor alert and warning ruleset (version 1)
DEFAULT_BROKER_ALERT_RULES: dict[str, Any] = {
    "version": 1,
    "rules": [
        {
            "id": "default-failed",
            "name": "Watch out (0 or 1 Elapse)",
            "enabled": True,
            "kind": "alert",
            "conditions": [
                {"field": "table", "op": "contains", "value": "failed"},
                {"field": "elapse", "op": "lessOrEqual", "value": "1"},
                {"field": "distinctPrograms", "op": "greaterOrEqual", "value": "1"},
            ],
            "severity": "warning",
            "desktop": True,
            "sound": True,
            "teams": True,
            "cooldownMinutes": None,
            "checkClientUrlDown": False,
            "clientUrlCheckCount": 6,
            "clientUrlCheckIntervalSeconds": 20,
            "teamsAlertDescriptionEnabled": True,
            "teamsAlertDescription": "watch out for this {appname}.",
        },
        {
            "id": "hoam00e75a8ozgxz",
            "name": "Review Critical (Multiple Programs fail \u2192 0 Elapse)",
            "enabled": True,
            "kind": "alert",
            "conditions": [
                {"field": "status", "op": "contains", "value": "fail"},
                {"field": "elapse", "op": "lessOrEqual", "value": "0"},
                {"field": "distinctPrograms", "op": "greaterOrEqual", "value": "2"},
                {"field": "table", "op": "contains", "value": "failed"},
            ],
            "severity": "critical",
            "desktop": True,
            "sound": True,
            "teams": True,
            "cooldownMinutes": None,
            "checkClientUrlDown": False,
            "clientUrlCheckCount": 6,
            "clientUrlCheckIntervalSeconds": 20,
            "teamsAlertDescriptionEnabled": True,
            "teamsAlertDescription": "Can anyone check {appname}?",
        },
        {
            "id": "hoarmi0oa3gtlexg",
            "name": "Review (Multiple Programs \u2192 Check with the Team)",
            "enabled": True,
            "kind": "alert",
            "conditions": [
                {"field": "status", "op": "contains", "value": "fail"},
                {"field": "elapse", "op": "greaterOrEqual", "value": "1"},
                {"field": "appCount", "op": "greaterOrEqual", "value": "10"},
                {"field": "distinctPrograms", "op": "greaterOrEqual", "value": "2"},
                {"field": "table", "op": "contains", "value": "failed"},
            ],
            "severity": "warning",
            "desktop": True,
            "sound": True,
            "teams": True,
            "cooldownMinutes": None,
            "checkClientUrlDown": False,
            "clientUrlCheckCount": 6,
            "clientUrlCheckIntervalSeconds": 20,
            "teamsAlertDescriptionEnabled": True,
            "teamsAlertDescription": "Review {appname}?",
        },
        {
            "id": "hohcsn1j1tf41k32",
            "name": "Review (Long Requests 1500+)",
            "enabled": True,
            "kind": "alert",
            "conditions": [
                {"field": "elapse", "op": "greater", "value": "1500"},
                {"field": "status", "op": "contains", "value": "IN_PROGRESS"},
                {"field": "table", "op": "contains", "value": "long"},
            ],
            "severity": "warning",
            "desktop": True,
            "sound": True,
            "teams": True,
            "cooldownMinutes": None,
            "checkClientUrlDown": False,
            "clientUrlCheckCount": 5,
            "clientUrlCheckIntervalSeconds": 60,
            "teamsAlertDescriptionEnabled": False,
            "teamsAlertDescription": None,
        },
        {
            "id": "hoifcnlzak91s0gk",
            "name": "Review (Long Requests 2000+)",
            "enabled": True,
            "kind": "alert",
            "conditions": [
                {"field": "elapse", "op": "greater", "value": "2000"},
                {"field": "status", "op": "contains", "value": "IN_PROGRESS"},
                {"field": "table", "op": "contains", "value": "long"},
            ],
            "severity": "warning",
            "desktop": True,
            "sound": True,
            "teams": True,
            "cooldownMinutes": None,
            "checkClientUrlDown": False,
            "clientUrlCheckCount": 5,
            "clientUrlCheckIntervalSeconds": 60,
            "teamsAlertDescriptionEnabled": False,
            "teamsAlertDescription": None,
        },
        {
            "id": "hoifdh9pu8fhrsyq",
            "name": "Review (Long Requests 3000+)",
            "enabled": True,
            "kind": "alert",
            "conditions": [
                {"field": "elapse", "op": "greater", "value": "3000"},
                {"field": "status", "op": "contains", "value": "IN_PROGRESS"},
                {"field": "table", "op": "contains", "value": "long"},
            ],
            "severity": "warning",
            "desktop": True,
            "sound": True,
            "teams": True,
            "cooldownMinutes": None,
            "checkClientUrlDown": False,
            "clientUrlCheckCount": 5,
            "clientUrlCheckIntervalSeconds": 60,
            "teamsAlertDescriptionEnabled": False,
            "teamsAlertDescription": None,
        },
        {
            "id": "honmf958by6dzlxd",
            "name": "Review (Multiple Long Requests 100+)",
            "enabled": True,
            "kind": "alert",
            "conditions": [
                {"field": "elapse", "op": "greater", "value": "100"},
                {"field": "status", "op": "contains", "value": "IN_PROGRESS"},
                {"field": "table", "op": "contains", "value": "long"},
                {"field": "appCount", "op": "greaterOrEqual", "value": "8"},
            ],
            "severity": "warning",
            "desktop": True,
            "sound": True,
            "teams": True,
            "cooldownMinutes": None,
            "checkClientUrlDown": False,
            "clientUrlCheckCount": 5,
            "clientUrlCheckIntervalSeconds": 60,
            "teamsAlertDescriptionEnabled": False,
            "teamsAlertDescription": None,
        },
        {
            "id": "hop24e3xzg2j7c41",
            "name": "Review (Multiple Long Requests 500+)",
            "enabled": True,
            "kind": "alert",
            "conditions": [
                {"field": "elapse", "op": "greater", "value": "500"},
                {"field": "status", "op": "contains", "value": "IN_PROGRESS"},
                {"field": "table", "op": "contains", "value": "long"},
                {"field": "appCount", "op": "greaterOrEqual", "value": "5"},
            ],
            "severity": "warning",
            "desktop": True,
            "sound": True,
            "teams": True,
            "cooldownMinutes": None,
            "checkClientUrlDown": False,
            "clientUrlCheckCount": 5,
            "clientUrlCheckIntervalSeconds": 60,
            "teamsAlertDescriptionEnabled": False,
            "teamsAlertDescription": None,
        },
        {
            "id": "houflyro5tcmig7j",
            "name": "Review (Multiple Long Requests 800+)",
            "enabled": True,
            "kind": "alert",
            "conditions": [
                {"field": "elapse", "op": "greater", "value": "800"},
                {"field": "status", "op": "contains", "value": "IN_PROGRESS"},
                {"field": "table", "op": "contains", "value": "long"},
                {"field": "appCount", "op": "greaterOrEqual", "value": "2"},
            ],
            "severity": "warning",
            "desktop": True,
            "sound": True,
            "teams": True,
            "cooldownMinutes": None,
            "checkClientUrlDown": False,
            "clientUrlCheckCount": 5,
            "clientUrlCheckIntervalSeconds": 60,
            "teamsAlertDescriptionEnabled": False,
            "teamsAlertDescription": None,
        },
    ],
}


def _optional_non_negative_int(val: Any, default: int | None = None) -> int | None:
    if val is None or val == "":
        return default
    try:
        parsed = int(float(val))
        return parsed if parsed >= 0 else default
    except (TypeError, ValueError):
        return default


def _normalize_condition(raw: Any, rule_idx: int, cond_idx: int) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise ValueError(f"Rule #{rule_idx + 1} condition #{cond_idx + 1} must be an object.")
    raw_field = str(raw.get("field") or "").strip()
    field = _FIELD_ALIASES.get(raw_field.lower(), raw_field)
    if field not in ALLOWED_RULE_FIELDS:
        raise ValueError(f"Rule #{rule_idx + 1} condition #{cond_idx + 1} has unsupported field '{raw_field}'.")

    raw_op = str(raw.get("op") or "").strip()
    op = _OP_ALIASES.get(raw_op.lower(), raw_op)
    if op not in ALLOWED_RULE_OPS:
        raise ValueError(f"Rule #{rule_idx + 1} condition #{cond_idx + 1} has unsupported operator '{raw_op}'.")

    raw_val = raw.get("value")
    if raw_val is None:
        raise ValueError(f"Rule #{rule_idx + 1} condition #{cond_idx + 1} requires a value.")
    value = str(raw_val).strip()
    if value == "":
        raise ValueError(f"Rule #{rule_idx + 1} condition #{cond_idx + 1} value cannot be empty.")
    if len(value) > 200:
        raise ValueError(f"Rule #{rule_idx + 1} condition #{cond_idx + 1} value exceeds 200 characters.")
    if field in ("elapse", "distinctPrograms", "appCount"):
        try:
            float(value)
        except ValueError as exc:
            raise ValueError(
                f"Rule #{rule_idx + 1} condition #{cond_idx + 1} requires a numeric value for '{field}'."
            ) from exc

    return {"field": field, "op": op, "value": value}


def validate_and_normalize_rules_payload(raw_payload: Any) -> dict[str, Any]:
    """Validate and normalize a versioned Broker Monitor alert rules payload while preserving rule metadata."""
    if not isinstance(raw_payload, dict):
        raise ValueError("Alert rules payload must be a JSON object with a 'rules' list.")

    raw_rules = raw_payload.get("rules")
    if not isinstance(raw_rules, list):
        raise ValueError("Alert rules payload must include a 'rules' array.")
    if len(raw_rules) > MAX_BROKER_ALERT_RULES:
        raise ValueError(f"At most {MAX_BROKER_ALERT_RULES} alert rules are allowed.")

    version = _optional_non_negative_int(raw_payload.get("version"), 1) or 1
    normalized_rules: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for idx, item in enumerate(raw_rules):
        if not isinstance(item, dict):
            raise ValueError(f"Rule #{idx + 1} must be an object.")
        name = str(item.get("name") or "").strip()
        if not name:
            raise ValueError(f"Rule #{idx + 1} must have a non-empty name.")
        if len(name) > 160:
            raise ValueError(f"Rule #{idx + 1} name exceeds 160 characters.")

        raw_id = str(item.get("id") or "").strip()[:64]
        rule_id = raw_id or f"rule-{secrets.token_hex(6)}"
        while rule_id in seen_ids:
            rule_id = f"rule-{secrets.token_hex(6)}"
        seen_ids.add(rule_id)

        raw_conditions = item.get("conditions")
        if not isinstance(raw_conditions, list) or len(raw_conditions) == 0:
            raise ValueError(f"Rule '{name}' must have at least one condition.")
        if len(raw_conditions) > 20:
            raise ValueError(f"Rule '{name}' cannot have more than 20 conditions.")
        conditions = [_normalize_condition(c, idx, c_idx) for c_idx, c in enumerate(raw_conditions)]

        severity = str(item.get("severity") or "warning").strip().lower()
        if severity not in ALLOWED_SEVERITIES:
            raise ValueError(f"Rule '{name}' has invalid severity '{severity}'.")

        kind = str(item.get("kind") or "alert").strip().lower()
        if kind not in ALLOWED_KINDS:
            kind = "alert"

        desc_raw = item.get("teamsAlertDescription")
        desc_text = str(desc_raw).strip()[:400] if desc_raw is not None and str(desc_raw).strip() else None

        normalized_rules.append(
            {
                "id": rule_id,
                "name": name,
                "enabled": bool(item.get("enabled", True)),
                "kind": kind,
                "conditions": conditions,
                "severity": severity,
                "desktop": bool(item.get("desktop", True)),
                "sound": bool(item.get("sound", True)),
                "teams": bool(item.get("teams", True)),
                "cooldownMinutes": _optional_non_negative_int(item.get("cooldownMinutes"), None),
                "checkClientUrlDown": bool(item.get("checkClientUrlDown", False)),
                "clientUrlCheckCount": _optional_non_negative_int(item.get("clientUrlCheckCount"), 5) or 5,
                "clientUrlCheckIntervalSeconds": _optional_non_negative_int(
                    item.get("clientUrlCheckIntervalSeconds"), 60
                )
                or 60,
                "teamsAlertDescriptionEnabled": bool(item.get("teamsAlertDescriptionEnabled", False)),
                "teamsAlertDescription": desc_text,
            }
        )

    return {"version": version, "rules": normalized_rules}


def get_default_broker_alert_rules() -> dict[str, Any]:
    """Return a deep copy of the built-in default Broker Monitor alert ruleset."""
    return copy.deepcopy(DEFAULT_BROKER_ALERT_RULES)


def load_broker_alert_rules(conn: sqlite3.Connection) -> dict[str, Any]:
    """Load persisted Broker Monitor alert rules from app_settings or return defaults."""
    row = conn.execute(
        "SELECT value, updated_at FROM app_settings WHERE key = ?",
        (BROKER_ALERT_RULES_KEY,),
    ).fetchone()
    if row and row["value"]:
        try:
            parsed = json.loads(row["value"])
            normalized = validate_and_normalize_rules_payload(parsed)
            return {
                **normalized,
                "is_default": False,
                "updated_at": str(row["updated_at"] or ""),
            }
        except (ValueError, json.JSONDecodeError):
            pass

    defaults = get_default_broker_alert_rules()
    return {
        **defaults,
        "is_default": True,
        "updated_at": "",
    }


def save_broker_alert_rules(conn: sqlite3.Connection, raw_payload: Any) -> dict[str, Any]:
    """Validate and persist Broker Monitor alert rules into app_settings."""
    normalized = validate_and_normalize_rules_payload(raw_payload)
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (BROKER_ALERT_RULES_KEY, json.dumps(normalized, ensure_ascii=False), now),
    )
    return {
        **normalized,
        "is_default": False,
        "updated_at": now,
    }


def reset_broker_alert_rules(conn: sqlite3.Connection) -> dict[str, Any]:
    """Clear custom rules override so Broker Monitor returns to the default ruleset."""
    conn.execute("DELETE FROM app_settings WHERE key = ?", (BROKER_ALERT_RULES_KEY,))
    defaults = get_default_broker_alert_rules()
    return {
        **defaults,
        "is_default": True,
        "updated_at": "",
    }
