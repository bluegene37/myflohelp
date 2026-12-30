# Gene - Dec 30, 2026: Persistent SQLite Broker Monitor telemetry, anomaly detection, durable incidents, and webhook/email alert hooks
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
import html
import ipaddress
import json
import logging
import re
import sqlite3
import statistics
import time
from typing import Any
from urllib.parse import urlsplit

import httpx

from ..config import Settings, get_settings
from ..database import try_best_effort_write, utc_now_iso
from .broker_alert_rules import load_broker_alert_rules
from .email_service import EmailDeliveryError, get_smtp_config, is_valid_email, sanitize_email_header_value, send_email_messages

logger = logging.getLogger(__name__)

BROKER_NOTIFICATION_SETTINGS_KEY = "broker_monitor_notification_settings"
TELEMETRY_RETENTION_DAYS = 14
_PRUNE_COUNTER = 0

DEFAULT_NOTIFICATION_SETTINGS: dict[str, Any] = {
    "enabled": False,
    "min_severity": "critical",
    "cooldown_minutes": 15,
    "webhook_url": "",
    "email_recipients": "",
}


def _parse_iso_dt(val: str | None) -> datetime | None:
    if not val:
        return None
    s = val.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _validate_webhook_url(raw_url: str, is_production: bool) -> str:
    cleaned = (raw_url or "").strip()
    if not cleaned:
        return ""
    parsed = urlsplit(cleaned)
    if parsed.scheme not in ("https", "http") or not parsed.netloc or not parsed.hostname:
        raise ValueError("Webhook URL must be a valid https:// (or internal http://) URL.")
    if is_production and parsed.scheme != "https":
        raise ValueError("Production Broker alert webhooks must use https://.")
    host = parsed.hostname.strip().lower()
    if host in ("metadata.google.internal", "metadata"):
        raise ValueError("Webhook host is not allowed.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_link_local or ip.is_multicast or ip.is_unspecified:
            raise ValueError("Link-local or unspecified webhook IP addresses are not allowed.")
        if is_production and ip.is_loopback:
            raise ValueError("Loopback webhook addresses are not allowed in production.")
    except ValueError as exc:
        if "not allowed" in str(exc):
            raise
    return cleaned


def load_broker_notification_settings(conn: sqlite3.Connection) -> dict[str, Any]:
    """Load persisted Broker Monitor outbound webhook/email notification settings."""
    row = conn.execute(
        "SELECT value FROM app_settings WHERE key = ?",
        (BROKER_NOTIFICATION_SETTINGS_KEY,),
    ).fetchone()
    if not row or not row["value"]:
        return dict(DEFAULT_NOTIFICATION_SETTINGS)
    try:
        parsed = json.loads(row["value"])
    except json.JSONDecodeError:
        return dict(DEFAULT_NOTIFICATION_SETTINGS)
    if not isinstance(parsed, dict):
        return dict(DEFAULT_NOTIFICATION_SETTINGS)
    min_sev = str(parsed.get("min_severity") or "critical").strip().lower()
    if min_sev not in ("critical", "warning"):
        min_sev = "critical"
    try:
        cooldown = max(1, min(1440, int(parsed.get("cooldown_minutes") or 15)))
    except (TypeError, ValueError):
        cooldown = 15
    return {
        "enabled": bool(parsed.get("enabled", False)),
        "min_severity": min_sev,
        "cooldown_minutes": cooldown,
        "webhook_url": str(parsed.get("webhook_url") or "").strip(),
        "email_recipients": str(parsed.get("email_recipients") or "").strip(),
    }


def save_broker_notification_settings(
    conn: sqlite3.Connection,
    payload: dict[str, Any],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Validate and persist Broker Monitor outbound webhook/email notification settings."""
    cfg = settings or get_settings()
    enabled = bool(payload.get("enabled", False))
    min_sev = str(payload.get("min_severity") or "critical").strip().lower()
    if min_sev not in ("critical", "warning"):
        raise ValueError("min_severity must be 'critical' or 'warning'.")
    try:
        cooldown = int(payload.get("cooldown_minutes", 15))
    except (TypeError, ValueError) as exc:
        raise ValueError("cooldown_minutes must be an integer between 1 and 1440.") from exc
    if cooldown < 1 or cooldown > 1440:
        raise ValueError("cooldown_minutes must be between 1 and 1440.")

    webhook_url = _validate_webhook_url(str(payload.get("webhook_url") or ""), cfg.is_production)
    raw_emails = str(payload.get("email_recipients") or "").strip()
    clean_emails: list[str] = []
    if raw_emails:
        for part in re.split(r"[,;\s]+", raw_emails):
            addr = part.strip()
            if not addr:
                continue
            if not is_valid_email(addr):
                raise ValueError(f"Invalid alert recipient email address: '{addr}'.")
            if addr.lower() not in {e.lower() for e in clean_emails}:
                clean_emails.append(addr)
        if len(clean_emails) > 15:
            raise ValueError("Maximum 15 alert email recipients allowed.")

    normalized = {
        "enabled": enabled,
        "min_severity": min_sev,
        "cooldown_minutes": cooldown,
        "webhook_url": webhook_url,
        "email_recipients": ", ".join(clean_emails),
    }
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
        """,
        (BROKER_NOTIFICATION_SETTINGS_KEY, json.dumps(normalized), now),
    )
    return normalized


def _match_op(actual: Any, op: str, expected_raw: str, is_numeric: bool) -> bool:
    if is_numeric:
        try:
            a_num = float(actual or 0)
            e_num = float(expected_raw)
        except (TypeError, ValueError):
            return False
        if op == "equals":
            return a_num == e_num
        if op == "notEquals":
            return a_num != e_num
        if op == "greater":
            return a_num > e_num
        if op == "greaterOrEqual":
            return a_num >= e_num
        if op == "less":
            return a_num < e_num
        if op == "lessOrEqual":
            return a_num <= e_num
        return False

    a_str = str(actual or "").lower()
    e_str = str(expected_raw or "").lower()
    if op == "contains":
        return e_str in a_str
    if op == "notContains":
        return e_str not in a_str
    if op == "equals":
        return a_str == e_str
    if op == "notEquals":
        return a_str != e_str
    if op == "startsWith":
        return a_str.startswith(e_str)
    if op == "endsWith":
        return a_str.endswith(e_str)
    return False


def evaluate_broker_rules_server(
    rules_payload: dict[str, Any],
    buckets: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Server-side mirror of evaluateBrokerRules producing active per-app rule alerts."""
    rules = rules_payload.get("rules") if isinstance(rules_payload, dict) else []
    if not isinstance(rules, list) or not rules:
        return []

    all_rows: list[dict[str, Any]] = []
    for b_key in ("failed", "inUse", "inProgress", "long", "autoBatch", "latest"):
        for r in buckets.get(b_key) or []:
            if isinstance(r, dict):
                all_rows.append({**r, "bucket": r.get("bucket") or b_key})

    if not all_rows:
        return []

    rows_by_app: dict[str, list[dict[str, Any]]] = {}
    for row in all_rows:
        app_key = str(row.get("app_name") or "Unknown").strip() or "Unknown"
        rows_by_app.setdefault(app_key, []).append(row)

    alerts: list[dict[str, Any]] = []
    row_level_fields = {"table", "status", "elapse", "appName", "progName", "server", "response"}
    agg_fields = {"distinctPrograms", "appCount"}

    for rule in rules:
        if not isinstance(rule, dict) or rule.get("enabled") is False:
            continue
        conds = rule.get("conditions")
        if not isinstance(conds, list) or not conds:
            continue
        row_conds = [c for c in conds if isinstance(c, dict) and c.get("field") in row_level_fields]
        agg_conds = [c for c in conds if isinstance(c, dict) and c.get("field") in agg_fields]

        for app_name, app_rows in rows_by_app.items():
            matched_rows: list[dict[str, Any]] = []
            for r in app_rows:
                ok = True
                for c in row_conds:
                    fld = c["field"]
                    val_map = {
                        "table": r.get("bucket", ""),
                        "status": r.get("status", ""),
                        "elapse": r.get("elapsed_sec", 0),
                        "appName": r.get("app_name", ""),
                        "progName": r.get("prog_name", ""),
                        "server": r.get("server_name", ""),
                        "response": r.get("response_text", ""),
                    }
                    if not _match_op(val_map[fld], c["op"], str(c["value"]), fld == "elapse"):
                        ok = False
                        break
                if ok:
                    matched_rows.append(r)

            if not matched_rows:
                continue

            app_count = len(matched_rows)
            distinct_progs = sorted({str(r.get("prog_name") or "").strip() for r in matched_rows if r.get("prog_name")})
            distinct_cnt = len(distinct_progs)

            agg_ok = True
            for c in agg_conds:
                actual_agg = distinct_cnt if c["field"] == "distinctPrograms" else app_count
                if not _match_op(actual_agg, c["op"], str(c["value"]), True):
                    agg_ok = False
                    break
            if not agg_ok:
                continue

            max_elapsed = max((float(r.get("elapsed_sec") or 0) for r in matched_rows), default=0.0)
            primary_table = str(matched_rows[0].get("bucket") or "failed")
            servers = sorted({str(r.get("server_name") or "").strip() for r in matched_rows if r.get("server_name")})
            tpl = (
                str(rule.get("teamsAlertDescription") or "").strip()
                if rule.get("teamsAlertDescriptionEnabled")
                else ""
            )
            if tpl:
                msg = (
                    tpl.replace("{appname}", app_name)
                    .replace("{count}", str(app_count))
                    .replace("{programs}", ", ".join(distinct_progs[:4]) or "N/A")
                    .replace("{maxElapsed}", f"{int(max_elapsed)}s")
                )
            else:
                msg = f"{rule.get('name', 'Rule')} matched {app_count} request(s) on {app_name} (max {int(max_elapsed)}s)."

            rule_id = str(rule.get("id") or "rule")
            alerts.append(
                {
                    "key": f"{rule_id}::{app_name}",
                    "rule_id": rule_id,
                    "rule_name": str(rule.get("name") or rule_id),
                    "severity": str(rule.get("severity") or "warning"),
                    "app_name": app_name,
                    "primary_table": primary_table,
                    "app_count": app_count,
                    "distinct_programs": distinct_cnt,
                    "max_elapsed": max_elapsed,
                    "programs": distinct_progs[:8],
                    "servers": servers[:8],
                    "message": msg,
                }
            )

    sev_rank = {"critical": 0, "warning": 1, "info": 2}
    alerts.sort(key=lambda a: (sev_rank.get(a["severity"], 9), -a["app_count"], a["app_name"].lower()))
    return alerts


def detect_snapshot_anomalies(snapshot: dict[str, Any]) -> list[dict[str, Any]]:
    """Detect fleet RPM spikes, sudden traffic drops, and failure/contention bursts from a live snapshot."""
    anomalies: list[dict[str, Any]] = []
    traffic = snapshot.get("traffic") or {}
    totals = [int(x) for x in (traffic.get("total_per_minute") or []) if isinstance(x, (int, float))]
    summary = snapshot.get("summary") or {}

    # Gene - Dec 30, 2026: Use completed minutes before the trailing partial minute when possible
    if len(totals) >= 12:
        # Gene - Dec 30, 2026: Compare latest completed minute (or max of last 2) against baseline median of prior window
        eval_series = totals[:-1] if len(totals) >= 16 and totals[-1] < totals[-2] * 0.4 else totals
        recent_rpm = eval_series[-1]
        baseline_window = eval_series[max(0, len(eval_series) - 45) : -2]
        if len(baseline_window) >= 8:
            base_median = float(statistics.median(baseline_window))
            base_mean = float(sum(baseline_window) / len(baseline_window))
            baseline = max(base_median, base_mean)
            if baseline >= 10.0 and recent_rpm >= baseline * 2.5 and (recent_rpm - baseline) >= 25:
                ratio = round(recent_rpm / baseline, 1)
                anomalies.append(
                    {
                        "kind": "traffic_spike",
                        "severity": "warning" if ratio < 4.0 else "critical",
                        "title": f"Traffic Spike ({ratio}x baseline)",
                        "message": f"Fleet throughput surged to {recent_rpm} req/min vs rolling baseline of {round(baseline, 1)} req/min.",
                        "observed": recent_rpm,
                        "baseline": round(baseline, 1),
                    }
                )
            elif base_mean >= 20.0 and len(totals) >= 4 and totals[-2] == 0 and totals[-1] == 0:
                anomalies.append(
                    {
                        "kind": "traffic_drop",
                        "severity": "critical",
                        "title": "Sudden Zero-Traffic Drop",
                        "message": f"Fleet throughput dropped to 0 req/min for 2+ consecutive minutes after averaging {round(base_mean, 1)} req/min.",
                        "observed": 0,
                        "baseline": round(base_mean, 1),
                    }
                )

    failed_cnt = int(summary.get("failed_count") or 0)
    in_use_cnt = int(summary.get("in_use_count") or 0)
    if failed_cnt + in_use_cnt >= 5:
        anomalies.append(
            {
                "kind": "failure_burst",
                "severity": "critical",
                "title": "Broker Failure / Contention Burst",
                "message": f"{failed_cnt} failed and {in_use_cnt} INF-APP-IN-USE requests active across the broker fleet.",
                "observed": failed_cnt + in_use_cnt,
                "baseline": 0,
            }
        )

    return anomalies


def ingest_broker_telemetry(
    conn: sqlite3.Connection,
    snapshot: dict[str, Any],
    anomalies: list[dict[str, Any]],
) -> tuple[int, list[dict[str, Any]]]:
    """Persist minute-bucketed telemetry rollup, update durable alert incidents, and return notifications due."""
    if snapshot.get("stale"):
        open_cnt = conn.execute(
            "SELECT COUNT(*) FROM broker_alert_incidents WHERE status IN ('open', 'acknowledged')"
        ).fetchone()[0]
        return int(open_cnt or 0), []

    rules_payload = load_broker_alert_rules(conn)
    notif_cfg = load_broker_notification_settings(conn)
    evaluated_alerts = evaluate_broker_rules_server(rules_payload, snapshot.get("buckets") or {})

    # Gene - Dec 30, 2026: Include critical/warning anomalies as synthetic incidents so outages are durably logged too
    for anom in anomalies:
        if anom["severity"] in ("critical", "warning"):
            evaluated_alerts.append(
                {
                    "key": f"anomaly::{anom['kind']}",
                    "rule_id": f"anomaly_{anom['kind']}",
                    "rule_name": anom["title"],
                    "severity": anom["severity"],
                    "app_name": "Fleet",
                    "primary_table": "traffic",
                    "app_count": int(anom.get("observed") or 1),
                    "distinct_programs": 0,
                    "max_elapsed": 0.0,
                    "programs": [],
                    "servers": [],
                    "message": anom["message"],
                }
            )

    now = utc_now_iso()
    now_dt = _parse_iso_dt(now) or datetime.now(timezone.utc)
    minute_utc = now[:16] + ":00Z"
    summary = snapshot.get("summary") or {}
    compact_servers = [
        {
            "name": s.get("server_name"),
            "rpm": s.get("latest_rpm", 0),
            "failed": s.get("failed", 0),
            "in_use": s.get("in_use", 0),
            "long": s.get("long", 0),
            "status": s.get("status", "healthy"),
        }
        for s in (snapshot.get("servers") or [])[:24]
    ]
    anomaly_flags = [a["kind"] for a in anomalies]
    due_notifications: list[dict[str, Any]] = []
    cooldown_delta = timedelta(minutes=int(notif_cfg.get("cooldown_minutes") or 15))
    allowed_sevs = {"critical"} if notif_cfg.get("min_severity") == "critical" else {"critical", "warning"}

    def _write_fn(c: sqlite3.Connection) -> None:
        global _PRUNE_COUNTER
        c.execute(
            """
            INSERT INTO broker_telemetry_points (
                minute_utc, captured_at, current_rpm, avg_rpm, peak_rpm,
                failed_count, in_use_count, in_progress_count, long_count, auto_batch_count,
                longest_elapsed_sec, server_count, health_state, anomaly_flags_json, servers_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(minute_utc) DO UPDATE SET
                captured_at = excluded.captured_at,
                current_rpm = MAX(broker_telemetry_points.current_rpm, excluded.current_rpm),
                avg_rpm = excluded.avg_rpm,
                peak_rpm = MAX(broker_telemetry_points.peak_rpm, excluded.peak_rpm),
                failed_count = MAX(broker_telemetry_points.failed_count, excluded.failed_count),
                in_use_count = MAX(broker_telemetry_points.in_use_count, excluded.in_use_count),
                in_progress_count = MAX(broker_telemetry_points.in_progress_count, excluded.in_progress_count),
                long_count = MAX(broker_telemetry_points.long_count, excluded.long_count),
                auto_batch_count = MAX(broker_telemetry_points.auto_batch_count, excluded.auto_batch_count),
                longest_elapsed_sec = MAX(broker_telemetry_points.longest_elapsed_sec, excluded.longest_elapsed_sec),
                server_count = excluded.server_count,
                health_state = CASE
                    WHEN broker_telemetry_points.health_state = 'critical' OR excluded.health_state = 'critical' THEN 'critical'
                    WHEN broker_telemetry_points.health_state = 'warning' OR excluded.health_state = 'warning' THEN 'warning'
                    ELSE excluded.health_state
                END,
                anomaly_flags_json = CASE
                    WHEN excluded.anomaly_flags_json != '[]' THEN excluded.anomaly_flags_json
                    ELSE broker_telemetry_points.anomaly_flags_json
                END,
                servers_json = excluded.servers_json
            """,
            (
                minute_utc,
                now,
                int(summary.get("current_rpm") or 0),
                float(summary.get("avg_rpm") or 0.0),
                int(summary.get("peak_rpm") or 0),
                int(summary.get("failed_count") or 0),
                int(summary.get("in_use_count") or 0),
                int(summary.get("in_progress_count") or 0),
                int(summary.get("long_count") or 0),
                int(summary.get("auto_batch_count") or 0),
                float(summary.get("longest_request_sec") or 0.0),
                int(summary.get("server_count") or 0),
                str(summary.get("health_state") or "healthy"),
                json.dumps(anomaly_flags),
                json.dumps(compact_servers),
            ),
        )

        active_rows = c.execute(
            "SELECT * FROM broker_alert_incidents WHERE status IN ('open', 'acknowledged')"
        ).fetchall()
        active_by_key = {str(r["incident_key"]): dict(r) for r in active_rows}
        current_keys = {a["key"] for a in evaluated_alerts}

        # Gene - Dec 30, 2026: Auto-resolve incidents that cleared
        for inc_key, prev_row in active_by_key.items():
            if inc_key not in current_keys:
                c.execute(
                    "UPDATE broker_alert_incidents SET status = 'resolved', resolved_at = ? WHERE id = ?",
                    (now, prev_row["id"]),
                )

        # Gene - Dec 30, 2026: Upsert currently active alerts
        for alert in evaluated_alerts:
            existing = active_by_key.get(alert["key"])
            should_notify = False
            if existing is None:
                should_notify = (
                    bool(notif_cfg.get("enabled"))
                    and alert["severity"] in allowed_sevs
                )
                c.execute(
                    """
                    INSERT INTO broker_alert_incidents (
                        incident_key, rule_id, rule_name, severity, app_name, primary_table,
                        status, message, sample_programs_json, sample_servers_json,
                        hit_count, peak_app_count, max_elapsed_sec, last_notified_at,
                        first_seen_at, last_seen_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, 1, ?, ?, ?, ?, ?)
                    """,
                    (
                        alert["key"],
                        alert["rule_id"],
                        alert["rule_name"],
                        alert["severity"],
                        alert["app_name"],
                        alert["primary_table"],
                        alert["message"],
                        json.dumps(alert["programs"]),
                        json.dumps(alert["servers"]),
                        int(alert["app_count"]),
                        float(alert["max_elapsed"]),
                        now if should_notify else None,
                        now,
                        now,
                    ),
                )
            else:
                last_notified_dt = _parse_iso_dt(existing.get("last_notified_at"))
                if (
                    bool(notif_cfg.get("enabled"))
                    and alert["severity"] in allowed_sevs
                    and existing["status"] != "acknowledged"
                    and (last_notified_dt is None or (now_dt - last_notified_dt) >= cooldown_delta)
                ):
                    should_notify = True
                c.execute(
                    """
                    UPDATE broker_alert_incidents
                    SET severity = ?,
                        message = ?,
                        sample_programs_json = ?,
                        sample_servers_json = ?,
                        hit_count = hit_count + 1,
                        peak_app_count = MAX(peak_app_count, ?),
                        max_elapsed_sec = MAX(max_elapsed_sec, ?),
                        last_notified_at = COALESCE(?, last_notified_at),
                        last_seen_at = ?
                    WHERE id = ?
                    """,
                    (
                        alert["severity"],
                        alert["message"],
                        json.dumps(alert["programs"]),
                        json.dumps(alert["servers"]),
                        int(alert["app_count"]),
                        float(alert["max_elapsed"]),
                        now if should_notify else None,
                        now,
                        existing["id"],
                    ),
                )

            if should_notify:
                due_notifications.append(alert)

        _PRUNE_COUNTER += 1
        if _PRUNE_COUNTER % 60 == 0:
            cutoff = (now_dt - timedelta(days=TELEMETRY_RETENTION_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
            c.execute("DELETE FROM broker_telemetry_points WHERE captured_at < ?", (cutoff,))
            inc_cutoff = (now_dt - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
            c.execute(
                "DELETE FROM broker_alert_incidents WHERE status = 'resolved' AND resolved_at < ?",
                (inc_cutoff,),
            )

    try_best_effort_write(conn, _write_fn)
    open_cnt = conn.execute(
        "SELECT COUNT(*) FROM broker_alert_incidents WHERE status IN ('open', 'acknowledged')"
    ).fetchone()[0]
    return int(open_cnt or 0), due_notifications


def dispatch_broker_alert_notifications(
    conn: sqlite3.Connection,
    alerts: list[dict[str, Any]],
    *,
    is_test: bool = False,
) -> dict[str, Any]:
    """Send outbound Teams/Slack/JSON webhook and email notifications for triggered Broker alerts."""
    notif_cfg = load_broker_notification_settings(conn)
    webhook_url = notif_cfg.get("webhook_url") or ""
    email_raw = notif_cfg.get("email_recipients") or ""
    recipients = [e.strip() for e in email_raw.split(",") if e.strip() and is_valid_email(e.strip())]

    outcome: dict[str, Any] = {
        "webhook_sent": False,
        "webhook_error": "",
        "emails_sent": [],
        "emails_failed": [],
    }
    if not alerts:
        return outcome

    top_sev = "critical" if any(a.get("severity") == "critical" for a in alerts) else "warning"
    prefix = "[TEST] " if is_test else ""
    headline = f"{prefix}myFLO Broker Monitor {top_sev.upper()}: {len(alerts)} alert(s)"
    lines = [
        f"- [{str(a.get('severity', 'warning')).upper()}] {a.get('app_name', 'App')}: {a.get('message', '')}"
        for a in alerts[:10]
    ]
    summary_text = f"{headline}\n" + "\n".join(lines)

    if webhook_url:
        payload = {
            "title": headline,
            "text": summary_text,
            "severity": top_sev,
            "is_test": is_test,
            "generated_at": utc_now_iso(),
            "alerts": alerts[:10],
        }
        try:
            with httpx.Client(timeout=8.0, follow_redirects=False) as client:
                resp = client.post(webhook_url, json=payload)
            if resp.status_code >= 400:
                outcome["webhook_error"] = f"Webhook returned HTTP {resp.status_code}"
            else:
                outcome["webhook_sent"] = True
        except Exception as exc:
            outcome["webhook_error"] = str(exc)[:200]
            logger.warning("Broker alert webhook failed: %s", outcome["webhook_error"])

    if recipients:
        smtp_cfg = get_smtp_config(conn)
        if not smtp_cfg.get("enabled") or not smtp_cfg.get("configured"):
            outcome["emails_failed"] = [
                {"email": r, "error": "Email sending is disabled or not configured in Studio Settings."}
                for r in recipients
            ]
        else:
            subject = sanitize_email_header_value(headline)[:190]
            html_items = "".join(
                f"<li style='margin-bottom:8px;'><strong>[{html.escape(str(a.get('severity', 'warning')).upper())}] "
                f"{html.escape(str(a.get('app_name', '')))}</strong>: {html.escape(str(a.get('message', '')))}</li>"
                for a in alerts[:10]
            )
            html_body = (
                "<div style='font-family:Segoe UI,Arial,sans-serif;max-width:580px;color:#10221B;'>"
                f"<h2 style='color:#008E58;margin-bottom:8px;'>{html.escape(headline)}</h2>"
                f"<ul style='padding-left:18px;font-size:13px;line-height:1.5;'>{html_items}</ul>"
                "<p style='font-size:12px;color:#4B6359;'>Sent by myFLO Help Center Broker Monitor.</p>"
                "</div>"
            )
            msgs: list[EmailMessage] = []
            for addr in recipients:
                msg = EmailMessage()
                msg["Subject"] = subject
                msg["From"] = formataddr((sanitize_email_header_value(smtp_cfg["from_name"]), smtp_cfg["from_email"]))
                msg["To"] = sanitize_email_header_value(addr)
                msg.set_content(summary_text + "\n")
                msg.add_alternative(html_body, subtype="html")
                msgs.append(msg)

            started = time.perf_counter()
            try:
                send_res = send_email_messages(smtp_cfg, msgs, template_category="broker_alert")
                outcome["emails_sent"] = send_res.get("sent_to") or []
                outcome["emails_failed"] = send_res.get("failed") or []
            except EmailDeliveryError as exc:
                outcome["emails_failed"] = [{"email": r, "error": str(exc)} for r in recipients]

            dur_ms = int((time.perf_counter() - started) * 1000)
            now = utc_now_iso()

            def _log_emails(c: sqlite3.Connection) -> None:
                for sent_addr in outcome["emails_sent"]:
                    c.execute(
                        """
                        INSERT INTO email_logs (
                            template_key, recipient_email, subject, status, smtp_host, smtp_port,
                            from_email, related_entity_type, related_label, body_preview, duration_ms, created_at
                        ) VALUES ('broker_alert', ?, ?, 'sent', ?, ?, ?, 'broker_monitor', 'Broker Alert', ?, ?, ?)
                        """,
                        (
                            sent_addr,
                            subject,
                            smtp_cfg.get("host") or smtp_cfg.get("provider", ""),
                            int(smtp_cfg.get("port") or 0),
                            smtp_cfg.get("from_email") or "",
                            summary_text[:280],
                            dur_ms,
                            now,
                        ),
                    )
                for fail_item in outcome["emails_failed"]:
                    c.execute(
                        """
                        INSERT INTO email_logs (
                            template_key, recipient_email, subject, status, error_message, smtp_host, smtp_port,
                            from_email, related_entity_type, related_label, body_preview, duration_ms, created_at
                        ) VALUES ('broker_alert', ?, ?, 'failed', ?, ?, ?, ?, 'broker_monitor', 'Broker Alert', ?, ?, ?)
                        """,
                        (
                            fail_item["email"],
                            subject,
                            str(fail_item.get("error") or "")[:300],
                            smtp_cfg.get("host") or smtp_cfg.get("provider", ""),
                            int(smtp_cfg.get("port") or 0),
                            smtp_cfg.get("from_email") or "",
                            summary_text[:280],
                            dur_ms,
                            now,
                        ),
                    )

            try_best_effort_write(conn, _log_emails)

    return outcome


def query_broker_telemetry_history(conn: sqlite3.Connection, hours: int = 24) -> dict[str, Any]:
    """Return persisted SQLite Broker Monitor telemetry series and summary KPIs over the requested hours."""
    clamped_hours = max(1, min(336, int(hours)))
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=clamped_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = conn.execute(
        """
        SELECT * FROM broker_telemetry_points
        WHERE captured_at >= ?
        ORDER BY minute_utc ASC
        """,
        (cutoff,),
    ).fetchall()

    points: list[dict[str, Any]] = []
    peak_rpm = 0
    rpm_sum = 0
    failed_minutes = 0
    anomaly_minutes = 0
    max_elapsed = 0.0

    for r in rows:
        try:
            anom_flags = json.loads(r["anomaly_flags_json"] or "[]")
        except json.JSONDecodeError:
            anom_flags = []
        rpm = int(r["current_rpm"] or 0)
        peak_rpm = max(peak_rpm, rpm, int(r["peak_rpm"] or 0))
        rpm_sum += rpm
        if int(r["failed_count"] or 0) > 0 or int(r["in_use_count"] or 0) > 0:
            failed_minutes += 1
        if anom_flags:
            anomaly_minutes += 1
        max_elapsed = max(max_elapsed, float(r["longest_elapsed_sec"] or 0.0))
        points.append(
            {
                "minute_utc": r["minute_utc"],
                "captured_at": r["captured_at"],
                "current_rpm": rpm,
                "avg_rpm": float(r["avg_rpm"] or 0.0),
                "failed_count": int(r["failed_count"] or 0),
                "in_use_count": int(r["in_use_count"] or 0),
                "in_progress_count": int(r["in_progress_count"] or 0),
                "long_count": int(r["long_count"] or 0),
                "longest_elapsed_sec": float(r["longest_elapsed_sec"] or 0.0),
                "server_count": int(r["server_count"] or 0),
                "health_state": r["health_state"],
                "anomaly_flags": anom_flags,
            }
        )

    sample_cnt = len(points)
    return {
        "hours": clamped_hours,
        "summary": {
            "sample_minutes": sample_cnt,
            "avg_rpm": round(rpm_sum / sample_cnt, 1) if sample_cnt else 0.0,
            "peak_rpm": peak_rpm,
            "failed_minutes": failed_minutes,
            "anomaly_minutes": anomaly_minutes,
            "max_elapsed_sec": round(max_elapsed, 1),
        },
        "points": points,
    }


def list_broker_incidents(
    conn: sqlite3.Connection,
    *,
    status_filter: str = "all",
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List durable Broker Monitor alert incidents ordered by active status first, then most recent."""
    clamped_limit = max(1, min(200, int(limit)))
    if status_filter in ("open", "acknowledged", "resolved"):
        rows = conn.execute(
            """
            SELECT * FROM broker_alert_incidents
            WHERE status = ?
            ORDER BY last_seen_at DESC, id DESC
            LIMIT ?
            """,
            (status_filter, clamped_limit),
        ).fetchall()
    elif status_filter == "active":
        rows = conn.execute(
            """
            SELECT * FROM broker_alert_incidents
            WHERE status IN ('open', 'acknowledged')
            ORDER BY CASE severity WHEN 'critical' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END, last_seen_at DESC
            LIMIT ?
            """,
            (clamped_limit,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT * FROM broker_alert_incidents
            ORDER BY CASE WHEN status = 'open' THEN 0 WHEN status = 'acknowledged' THEN 1 ELSE 2 END,
                     last_seen_at DESC, id DESC
            LIMIT ?
            """,
            (clamped_limit,),
        ).fetchall()

    items: list[dict[str, Any]] = []
    for r in rows:
        try:
            progs = json.loads(r["sample_programs_json"] or "[]")
        except json.JSONDecodeError:
            progs = []
        try:
            srvs = json.loads(r["sample_servers_json"] or "[]")
        except json.JSONDecodeError:
            srvs = []
        items.append(
            {
                "id": int(r["id"]),
                "incident_key": r["incident_key"],
                "rule_id": r["rule_id"],
                "rule_name": r["rule_name"],
                "severity": r["severity"],
                "app_name": r["app_name"],
                "primary_table": r["primary_table"],
                "status": r["status"],
                "message": r["message"],
                "sample_programs": progs,
                "sample_servers": srvs,
                "hit_count": int(r["hit_count"] or 1),
                "peak_app_count": int(r["peak_app_count"] or 1),
                "max_elapsed_sec": float(r["max_elapsed_sec"] or 0.0),
                "ack_by_name": r["ack_by_name"] or "",
                "ack_note": r["ack_note"] or "",
                "acked_at": r["acked_at"],
                "first_seen_at": r["first_seen_at"],
                "last_seen_at": r["last_seen_at"],
                "resolved_at": r["resolved_at"],
            }
        )
    return items


def resolve_broker_program_in_schema(
    conn: sqlite3.Connection,
    prog_name: str,
    *,
    can_schema: bool,
    can_apis: bool,
) -> dict[str, Any]:
    """Match a live Broker prog_name against Database Map uniPaaS programs, tables, and API endpoints."""
    cleaned = (prog_name or "").strip()
    if not cleaned or not can_schema:
        return {"found": False, "program": None, "tables": [], "api_endpoints": []}

    scan_row = conn.execute("SELECT id FROM schema_scans ORDER BY id DESC LIMIT 1").fetchone()
    if not scan_row:
        return {"found": False, "program": None, "tables": [], "api_endpoints": []}
    scan_id = int(scan_row["id"])

    upper = cleaned.upper()
    id_probe = cleaned[1:].strip() if cleaned.startswith("#") else cleaned
    prow = conn.execute(
        """
        SELECT program_id, name, public_name, folder_name, filename, task_type,
               table_count, sql_task_count, outgoing_call_count, incoming_call_count
        FROM schema_programs
        WHERE scan_id = ?
          AND (UPPER(public_name) = ? OR UPPER(name) = ? OR CAST(program_id AS TEXT) = ?)
        ORDER BY CASE WHEN UPPER(public_name) = ? THEN 0 WHEN UPPER(name) = ? THEN 1 ELSE 2 END,
                 table_count DESC
        LIMIT 1
        """,
        (scan_id, upper, upper, id_probe, upper, upper),
    ).fetchone()

    if not prow and len(cleaned) >= 4:
        prow = conn.execute(
            """
            SELECT program_id, name, public_name, folder_name, filename, task_type,
                   table_count, sql_task_count, outgoing_call_count, incoming_call_count
            FROM schema_programs
            WHERE scan_id = ? AND (public_name LIKE ? OR name LIKE ?)
            ORDER BY table_count DESC, program_id ASC
            LIMIT 1
            """,
            (scan_id, f"%{cleaned}%", f"%{cleaned}%"),
        ).fetchone()

    if not prow:
        return {"found": False, "program": None, "tables": [], "api_endpoints": []}

    pid = int(prow["program_id"])
    tables = [
        {
            "id": int(tr["id"]),
            "name": tr["name"],
            "has_write": bool(tr["has_write"]),
        }
        for tr in conn.execute(
            """
            SELECT t.id, t.name, MAX(CASE WHEN u.access_mode = 'W' THEN 1 ELSE 0 END) AS has_write
            FROM schema_table_usages u
            JOIN schema_tables t ON t.id = u.table_id
            WHERE u.scan_id = ? AND u.program_id = ?
            GROUP BY t.id
            ORDER BY has_write DESC, t.name ASC
            LIMIT 8
            """,
            (scan_id, pid),
        ).fetchall()
    ]

    api_endpoints: list[dict[str, Any]] = []
    if can_apis:
        pub_up = str(prow["public_name"] or "").strip().upper()
        for er in conn.execute(
            "SELECT id, http_method, route, title, usages_json FROM api_catalog_endpoints ORDER BY route ASC"
        ).fetchall():
            raw_u = str(er["usages_json"] or "")
            if not raw_u or raw_u == "[]":
                continue
            if f'"program_id": {pid}' in raw_u or f'"program_id":{pid}' in raw_u or (pub_up and pub_up in raw_u.upper()):
                api_endpoints.append(
                    {
                        "id": int(er["id"]),
                        "http_method": er["http_method"],
                        "route": er["route"],
                        "title": er["title"],
                    }
                )
                if len(api_endpoints) >= 4:
                    break

    return {
        "found": True,
        "program": dict(prow),
        "tables": tables,
        "api_endpoints": api_endpoints,
    }
