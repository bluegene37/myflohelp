# Gene - Dec 26, 2026: Authenticated Studio proxy endpoints for live WebBrokerMonitorV2 data
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status

from ..auth import require_menu
from ..config import get_settings
from ..database import get_db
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
        return await fetch_broker_snapshot(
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
