# Gene - Dec 26, 2026: Authenticated Studio proxy endpoints for live WebBrokerMonitorV2 data
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status
from starlette.concurrency import run_in_threadpool

from ..auth import has_menu, has_permission, require_menu, require_permission
from ..config import get_settings
from ..database import get_db, utc_now_iso
from ..services.audit_service import log_audit
from ..services.broker_alert_rules import (
    load_broker_alert_rules,
    reset_broker_alert_rules,
    save_broker_alert_rules,
)
from ..services.broker_monitor import (
    BrokerMonitorConfigError,
    BrokerMonitorUpstreamError,
    fetch_broker_details,
    fetch_broker_snapshot,
)
from ..services.broker_telemetry import (
    detect_snapshot_anomalies,
    dispatch_broker_alert_notifications,
    ingest_broker_telemetry,
    list_broker_incidents,
    load_broker_notification_settings,
    query_broker_telemetry_history,
    resolve_broker_program_in_schema,
    save_broker_notification_settings,
)
from ..services.runtime_config import resolve_broker_monitor_url

router = APIRouter(prefix="/api/v1/broker-monitor", tags=["broker-monitor"])


@router.get("/snapshot")
async def get_broker_snapshot(
    force: bool = Query(default=False),
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """Return normalized live BrokerRequests, per-minute traffic series, and server fleet health."""
    settings = get_settings()
    base_url = resolve_broker_monitor_url(conn, settings)
    try:
        snapshot = await fetch_broker_snapshot(
            base_url,
            timeout_sec=settings.myflo_broker_monitor_timeout_sec,
            cache_ttl_sec=settings.myflo_broker_monitor_cache_ttl_sec,
            force=force,
        )
    except BrokerMonitorConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except BrokerMonitorUpstreamError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Cannot reach upstream Broker Monitor ({base_url}): {exc}",
        ) from exc

    # Gene - Dec 30, 2026: Attach live anomaly flags, persist minute rollup & incidents, and trigger due alert hooks
    anomalies = detect_snapshot_anomalies(snapshot)
    open_incidents_count, due_alerts = ingest_broker_telemetry(conn, snapshot, anomalies)
    if due_alerts:
        try:
            await run_in_threadpool(dispatch_broker_alert_notifications, conn, due_alerts)
        except Exception:
            pass
    return {
        **snapshot,
        "anomalies": anomalies,
        "open_incidents_count": open_incidents_count,
    }


@router.get("/details")
async def get_broker_engine_details(
    app_name: str = Query(..., min_length=1, max_length=120),
    server: str = Query(..., min_length=1, max_length=120),
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """Return live engine PID and load details for an application/server pair with graceful error fallback."""
    settings = get_settings()
    base_url = resolve_broker_monitor_url(conn, settings)
    try:
        return await fetch_broker_details(
            base_url,
            app_name=app_name,
            server=server,
            timeout_sec=settings.myflo_broker_monitor_timeout_sec,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except BrokerMonitorConfigError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


# Gene - Dec 27, 2026: Shared SQLite-backed Broker Monitor alert & warning rules endpoints
@router.get("/rules")
def get_broker_alert_rules(
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """Return active Broker Monitor alert/warning rules (stored override or built-in defaults)."""
    return load_broker_alert_rules(conn)


@router.put("/rules")
def update_broker_alert_rules(
    request: Request,
    payload: dict[str, Any] = Body(...),
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """Validate and save Broker Monitor alert/warning rules to app_settings."""
    try:
        saved = save_broker_alert_rules(conn, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    enabled_count = sum(1 for r in saved["rules"] if r.get("enabled"))
    log_audit(
        conn,
        action="broker_monitor.rules_update",
        entity_type="broker_monitor_rules",
        entity_id="broker_monitor_alert_rules",
        target_label="Broker Monitor Alert Rules",
        summary=f"Saved {len(saved['rules'])} broker alert rules ({enabled_count} enabled).",
        user=user,
        request=request,
        details={"rule_count": len(saved["rules"]), "enabled_count": enabled_count},
    )
    return saved


@router.post("/rules/reset")
def reset_broker_rules_to_defaults(
    request: Request,
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """Restore Broker Monitor alert/warning rules to the built-in default ruleset."""
    restored = reset_broker_alert_rules(conn)
    log_audit(
        conn,
        action="broker_monitor.rules_reset",
        entity_type="broker_monitor_rules",
        entity_id="broker_monitor_alert_rules",
        target_label="Broker Monitor Alert Rules",
        summary=f"Reset broker alert rules to defaults ({len(restored['rules'])} rules).",
        user=user,
        request=request,
        details={"rule_count": len(restored["rules"])},
    )
    return restored


# Gene - Dec 30, 2026: Historical SQLite telemetry, durable incidents, webhook/email hooks, and Database Map program lookup
@router.get("/history")
def get_broker_telemetry_history(
    hours: int = Query(default=24, ge=1, le=336),
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """Return persisted SQLite Broker Monitor minute telemetry rollups and summary KPIs."""
    return query_broker_telemetry_history(conn, hours=hours)


@router.get("/incidents")
def get_broker_incidents(
    status_filter: str = Query(default="all", alias="status", pattern="^(all|active|open|acknowledged|resolved)$"),
    limit: int = Query(default=50, ge=1, le=200),
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """List durable Broker Monitor alert and traffic anomaly incidents."""
    items = list_broker_incidents(conn, status_filter=status_filter, limit=limit)
    return {"items": items, "total": len(items)}


@router.post("/incidents/{incident_id}/ack")
def acknowledge_broker_incident(
    incident_id: int,
    request: Request,
    payload: dict[str, Any] = Body(default={}),
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """Mark an open Broker Monitor incident as acknowledged with an optional team note."""
    row = conn.execute("SELECT * FROM broker_alert_incidents WHERE id = ?", (incident_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Incident not found")
    note = str((payload or {}).get("note") or "").strip()[:500]
    actor_name = str(user.get("full_name") or user.get("email") or "Staff").strip()
    now = utc_now_iso()
    next_status = "resolved" if row["status"] == "resolved" else "acknowledged"
    conn.execute(
        """
        UPDATE broker_alert_incidents
        SET status = ?, ack_by_name = ?, ack_note = ?, acked_at = ?
        WHERE id = ?
        """,
        (next_status, actor_name, note, now, incident_id),
    )
    log_audit(
        conn,
        action="broker_monitor.incident_ack",
        entity_type="broker_incident",
        entity_id=incident_id,
        target_label=f"{row['rule_name']} ({row['app_name']})",
        summary=f"Acknowledged broker incident '{row['rule_name']}' for {row['app_name']}",
        user=user,
        request=request,
        details={"note": note},
    )
    return {"ok": True, "id": incident_id, "status": next_status, "ack_by_name": actor_name, "acked_at": now}


@router.get("/notifications")
def get_broker_notification_hooks(
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """Return outbound webhook and email notification hook settings for Broker Monitor."""
    return {
        **load_broker_notification_settings(conn),
        "can_manage": has_permission(user, "settings.manage"),
    }


@router.put("/notifications")
def update_broker_notification_hooks(
    request: Request,
    payload: dict[str, Any] = Body(...),
    user=Depends(require_menu("broker_monitor")),
    _perm=Depends(require_permission("settings.manage")),
    conn=Depends(get_db),
):
    """Save outbound webhook and email notification hook settings for Broker Monitor."""
    try:
        saved = save_broker_notification_settings(conn, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    log_audit(
        conn,
        action="broker_monitor.notifications_update",
        entity_type="broker_monitor_notifications",
        entity_id="notifications",
        target_label="Broker Alert Hooks",
        summary=f"Updated Broker Monitor alert hooks (enabled={saved['enabled']}, min_severity={saved['min_severity']})",
        user=user,
        request=request,
        details={
            "enabled": saved["enabled"],
            "min_severity": saved["min_severity"],
            "cooldown_minutes": saved["cooldown_minutes"],
            "has_webhook": bool(saved["webhook_url"]),
            "has_emails": bool(saved["email_recipients"]),
        },
    )
    return {**saved, "can_manage": True}


@router.post("/notifications/test")
async def test_broker_notification_hooks(
    request: Request,
    user=Depends(require_menu("broker_monitor")),
    _perm=Depends(require_permission("settings.manage")),
    conn=Depends(get_db),
):
    """Dispatch a test alert message to configured Broker Monitor webhook and/or email recipients."""
    cfg = load_broker_notification_settings(conn)
    if not cfg.get("webhook_url") and not cfg.get("email_recipients"):
        raise HTTPException(
            status_code=400,
            detail="Configure a webhook URL or at least one email recipient and save before sending a test alert.",
        )
    actor_name = str(user.get("full_name") or user.get("email") or "Admin").strip()
    sample_alert = {
        "key": "test::myFloDemo",
        "rule_id": "test",
        "rule_name": "Test Alert Delivery",
        "severity": cfg.get("min_severity") or "critical",
        "app_name": "myFloDemo",
        "primary_table": "failed",
        "app_count": 1,
        "distinct_programs": 1,
        "max_elapsed": 12.0,
        "programs": ["AutoBatchRequester"],
        "servers": ["web20"],
        "message": f"Diagnostic test alert triggered by {actor_name}.",
    }
    outcome = await run_in_threadpool(
        lambda: dispatch_broker_alert_notifications(conn, [sample_alert], is_test=True)
    )
    log_audit(
        conn,
        action="broker_monitor.notifications_test",
        entity_type="broker_monitor_notifications",
        entity_id="test",
        target_label="Broker Alert Hooks Test",
        summary="Sent Broker Monitor test alert notification",
        user=user,
        request=request,
        details=outcome,
    )
    return outcome


@router.get("/resolve-program")
def resolve_broker_program(
    prog_name: str = Query(..., min_length=1, max_length=160),
    user=Depends(require_menu("broker_monitor")),
    conn=Depends(get_db),
):
    """Resolve a live Broker request prog_name to its Database Map uniPaaS program, tables, and APIs."""
    return resolve_broker_program_in_schema(
        conn,
        prog_name,
        can_schema=has_menu(user, "schema_map"),
        can_apis=has_menu(user, "api_catalog"),
    )
