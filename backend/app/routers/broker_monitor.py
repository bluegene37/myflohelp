# Gene - Dec 26, 2026: Authenticated Studio proxy endpoints for live WebBrokerMonitorV2 data
from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..auth import require_menu
from ..config import get_settings
from ..database import get_db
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
