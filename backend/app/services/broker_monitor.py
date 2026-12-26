# Gene - Dec 26, 2026: Async proxy and normalization service for upstream WebBrokerMonitorV2 on web20
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
import re
import time
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

logger = logging.getLogger(__name__)

BUCKET_KEYS: tuple[str, ...] = (
    "inUse",
    "failed",
    "inProgress",
    "long",
    "autoBatch",
    "latest",
)

# Gene - Dec 26, 2026: Allow brief stale fallback during IIS recycle while preventing unbounded memory growth
STALE_FALLBACK_MAX_AGE_SEC = 300.0
_SNAPSHOT_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9._\-\s:@()]+$")


class BrokerMonitorConfigError(Exception):
    """Raised when the upstream Broker Monitor URL is missing or invalid."""


class BrokerMonitorUpstreamError(Exception):
    """Raised when the upstream Broker Monitor cannot be reached and no fresh fallback exists."""


def clear_broker_cache() -> None:
    """Clear in-memory snapshot cache (primarily used by tests)."""
    _SNAPSHOT_CACHE.clear()


def _validate_base_url(base_url: str) -> str:
    cleaned = str(base_url or "").strip().rstrip("/")
    if not cleaned:
        raise BrokerMonitorConfigError("Broker Monitor URL is not configured (MYFLO_BROKER_MONITOR_URL).")
    parsed = urlsplit(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise BrokerMonitorConfigError("Broker Monitor URL must be a valid http:// or https:// URL.")
    return cleaned


def _validate_path_segment(value: str, field_name: str) -> str:
    cleaned = str(value or "").strip()
    if not cleaned or len(cleaned) > 120:
        raise ValueError(f"{field_name} must be between 1 and 120 characters.")
    if "/" in cleaned or "\\" in cleaned or ".." in cleaned or not _SAFE_TOKEN_RE.match(cleaned):
        raise ValueError(f"{field_name} contains unsupported characters.")
    return cleaned


def _safe_float(val: Any, default: float = 0.0) -> float:
    try:
        num = float(val)
        return num if num >= 0 else default
    except (TypeError, ValueError):
        return default


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


def _derive_server_name(raw_short: Any, raw_fqdn: Any) -> tuple[str, str]:
    fqdn = str(raw_fqdn or "").strip()
    short = str(raw_short or "").strip()
    if not short and fqdn:
        short = fqdn.split(".")[0].strip()
    if not fqdn and short:
        fqdn = short
    return short or "unknown", fqdn or short or "unknown"


def _normalize_request_item(raw: dict[str, Any], bucket: str) -> dict[str, Any]:
    server_name, server_fqdn = _derive_server_name(raw.get("serverName"), raw.get("rqsServer"))
    elapsed_raw = _safe_float(raw.get("rqsElapsedTime"), 0.0)
    elapsed_clean = int(elapsed_raw) if elapsed_raw.is_integer() else round(elapsed_raw, 1)
    submitted = str(raw.get("rqsSubmitted") or "").strip()
    app_name = str(raw.get("rqsAppName") or "").strip()
    prog_name = str(raw.get("rqsProgName") or "").strip()
    status_val = str(raw.get("rqsStatus") or "").strip().upper()
    response_text = str(raw.get("rqsResponseText") or "").strip()

    return {
        "bucket": bucket,
        "submitted_at": submitted,
        "app_name": app_name,
        "prog_name": prog_name,
        "server_name": server_name,
        "server_fqdn": server_fqdn,
        "status": status_val,
        "elapsed_sec": elapsed_clean,
        "response_text": response_text,
    }


def _normalize_buckets(raw_payload: Any) -> dict[str, list[dict[str, Any]]]:
    source = raw_payload if isinstance(raw_payload, dict) else {}
    normalized: dict[str, list[dict[str, Any]]] = {}
    for bucket in BUCKET_KEYS:
        raw_items = source.get(bucket)
        items_list = raw_items if isinstance(raw_items, list) else []
        cleaned = [_normalize_request_item(item, bucket) for item in items_list if isinstance(item, dict)]
        if bucket in ("inProgress", "long"):
            cleaned.sort(key=lambda r: (float(r["elapsed_sec"]), r["submitted_at"]), reverse=True)
        else:
            cleaned.sort(key=lambda r: (r["submitted_at"], float(r["elapsed_sec"])), reverse=True)
        normalized[bucket] = cleaned
    return normalized


def _normalize_traffic(raw_rows: Any) -> dict[str, Any]:
    rows = raw_rows if isinstance(raw_rows, list) else []
    minute_set: set[str] = set()
    server_fqdn_map: dict[str, str] = {}
    counts_by_server: dict[str, dict[str, int]] = {}

    for row in rows:
        if not isinstance(row, dict):
            continue
        minute_val = str(row.get("rqsSubmittedMinute") or "").strip()
        if not minute_val:
            continue
        server_name, server_fqdn = _derive_server_name(row.get("serverName"), row.get("rqsServer"))
        req_count = max(0, _safe_int(row.get("rqsRequestCount"), 0))
        minute_set.add(minute_val)
        server_fqdn_map.setdefault(server_name, server_fqdn)
        bucket = counts_by_server.setdefault(server_name, {})
        bucket[minute_val] = bucket.get(minute_val, 0) + req_count

    minutes = sorted(minute_set)
    series: list[dict[str, Any]] = []
    total_per_minute = [0] * len(minutes)

    for server_name in sorted(counts_by_server.keys(), key=lambda s: s.lower()):
        per_min = counts_by_server[server_name]
        counts = [per_min.get(m, 0) for m in minutes]
        for idx, c in enumerate(counts):
            total_per_minute[idx] += c
        total_req = sum(counts)
        peak_rpm = max(counts) if counts else 0
        latest_rpm = counts[-1] if counts else 0
        avg_rpm = round(total_req / len(counts), 1) if counts else 0.0
        series.append(
            {
                "server_name": server_name,
                "server_fqdn": server_fqdn_map.get(server_name, server_name),
                "counts": counts,
                "total_requests": total_req,
                "latest_rpm": latest_rpm,
                "peak_rpm": peak_rpm,
                "avg_rpm": avg_rpm,
            }
        )

    return {
        "minutes": minutes,
        "total_per_minute": total_per_minute,
        "series": series,
    }


def _build_server_rollups(
    buckets: dict[str, list[dict[str, Any]]],
    traffic: dict[str, Any],
) -> list[dict[str, Any]]:
    stats: dict[str, dict[str, Any]] = {}

    def ensure_server(short: str, fqdn: str) -> dict[str, Any]:
        entry = stats.get(short)
        if entry is None:
            entry = {
                "server_name": short,
                "server_fqdn": fqdn or short,
                "role": "batch" if "batch" in short.lower() else "web",
                "in_progress": 0,
                "failed": 0,
                "in_use": 0,
                "long": 0,
                "auto_batch": 0,
                "latest_count": 0,
                "latest_rpm": 0,
                "peak_rpm": 0,
                "avg_rpm": 0.0,
                "total_window_requests": 0,
                "max_elapsed_sec": 0,
                # Gene - Dec 26, 2026: Uptime, trailing silence, and short-term trend metrics for up/down charts
                "active_minutes": 0,
                "total_minutes": 0,
                "uptime_pct": 0.0,
                "last_active_minute": "",
                "silent_minutes_trailing": 0,
                "delta_rpm": 0,
                "trend_pct": 0.0,
                "status": "healthy",
            }
            stats[short] = entry
        elif fqdn and "." in fqdn and "." not in entry["server_fqdn"]:
            entry["server_fqdn"] = fqdn
        return entry

    minutes = traffic.get("minutes") or []
    for s in traffic.get("series") or []:
        entry = ensure_server(s["server_name"], s["server_fqdn"])
        entry["latest_rpm"] = int(s["latest_rpm"])
        entry["peak_rpm"] = int(s["peak_rpm"])
        entry["avg_rpm"] = float(s["avg_rpm"])
        entry["total_window_requests"] = int(s["total_requests"])
        # Gene - Dec 26, 2026: Compute per-server active minutes, trailing silence, delta RPM, and 15m trend
        counts = [int(c) for c in (s.get("counts") or [])]
        total_min = len(counts)
        active_min = sum(1 for c in counts if c > 0)
        entry["total_minutes"] = total_min
        entry["active_minutes"] = active_min
        entry["uptime_pct"] = round((active_min / total_min) * 100.0, 1) if total_min else 0.0
        entry["delta_rpm"] = (counts[-1] - counts[-2]) if total_min >= 2 else 0

        last_active_idx = -1
        for idx in range(total_min - 1, -1, -1):
            if counts[idx] > 0:
                last_active_idx = idx
                break
        if last_active_idx >= 0:
            entry["silent_minutes_trailing"] = (total_min - 1) - last_active_idx
            entry["last_active_minute"] = minutes[last_active_idx] if last_active_idx < len(minutes) else ""
        else:
            entry["silent_minutes_trailing"] = total_min
            entry["last_active_minute"] = ""

        span = min(15, total_min // 2)
        if span > 0:
            recent_sum = sum(counts[-span:])
            prev_sum = sum(counts[-2 * span : -span])
            if prev_sum > 0:
                entry["trend_pct"] = round(((recent_sum - prev_sum) / prev_sum) * 100.0, 1)
            elif recent_sum > 0:
                entry["trend_pct"] = 100.0
            else:
                entry["trend_pct"] = 0.0
        else:
            entry["trend_pct"] = 0.0

    bucket_to_field = {
        "inProgress": "in_progress",
        "failed": "failed",
        "inUse": "in_use",
        "long": "long",
        "autoBatch": "auto_batch",
        "latest": "latest_count",
    }
    for bucket_key, field_name in bucket_to_field.items():
        for item in buckets.get(bucket_key) or []:
            entry = ensure_server(item["server_name"], item["server_fqdn"])
            entry[field_name] += 1
            if bucket_key in ("inProgress", "long"):
                if float(item["elapsed_sec"]) > float(entry["max_elapsed_sec"]):
                    entry["max_elapsed_sec"] = item["elapsed_sec"]

    result: list[dict[str, Any]] = []
    for entry in stats.values():
        if entry["failed"] > 0 or entry["in_use"] > 0 or float(entry["max_elapsed_sec"]) >= 60:
            entry["status"] = "critical"
        elif entry["long"] > 0 or float(entry["max_elapsed_sec"]) > 10:
            entry["status"] = "warning"
        elif entry["latest_rpm"] == 0 and entry["in_progress"] == 0 and entry["total_window_requests"] == 0:
            entry["status"] = "idle"
        else:
            entry["status"] = "healthy"
        result.append(entry)

    # Gene - Dec 26, 2026: Order web servers before batch servers, alphabetically inside each group
    result.sort(key=lambda r: (0 if r["role"] == "web" else 1, r["server_name"].lower()))
    return result


def _build_summary(
    buckets: dict[str, list[dict[str, Any]]],
    traffic: dict[str, Any],
    servers: list[dict[str, Any]],
) -> dict[str, Any]:
    failed_count = len(buckets["failed"])
    in_use_count = len(buckets["inUse"])
    in_progress_count = len(buckets["inProgress"])
    long_count = len(buckets["long"])
    auto_batch_count = len(buckets["autoBatch"])
    latest_count = len(buckets["latest"])

    longest_in_progress = max((float(r["elapsed_sec"]) for r in buckets["inProgress"]), default=0.0)
    longest_request = max(
        (float(r["elapsed_sec"]) for r in (*buckets["inProgress"], *buckets["long"])),
        default=0.0,
    )
    totals = traffic.get("total_per_minute") or []
    current_rpm = totals[-1] if totals else 0
    peak_rpm = max(totals) if totals else 0
    total_window_requests = sum(totals)
    avg_rpm = round(total_window_requests / len(totals), 1) if totals else 0.0

    app_set: set[str] = set()
    for items in buckets.values():
        for item in items:
            if item["app_name"]:
                app_set.add(item["app_name"])

    if failed_count > 0 or in_use_count > 0 or longest_in_progress >= 60:
        health_state = "critical"
    elif long_count > 0 or longest_in_progress > 10:
        health_state = "warning"
    else:
        health_state = "healthy"

    return {
        "failed_count": failed_count,
        "in_use_count": in_use_count,
        "in_progress_count": in_progress_count,
        "long_count": long_count,
        "auto_batch_count": auto_batch_count,
        "latest_count": latest_count,
        "attention_count": failed_count + in_use_count + long_count,
        "longest_in_progress_sec": int(longest_in_progress) if longest_in_progress.is_integer() else round(longest_in_progress, 1),
        "longest_request_sec": int(longest_request) if longest_request.is_integer() else round(longest_request, 1),
        "current_rpm": current_rpm,
        "peak_rpm": peak_rpm,
        "avg_rpm": avg_rpm,
        "total_window_requests": total_window_requests,
        "server_count": len(servers),
        "unique_apps": sorted(app_set, key=lambda s: s.lower()),
        "health_state": health_state,
    }


async def fetch_broker_snapshot(
    base_url: str,
    *,
    timeout_sec: int = 8,
    cache_ttl_sec: int = 5,
    force: bool = False,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Fetch and normalize live BrokerRequests and RequestsByMinutes from WebBrokerMonitorV2."""
    clean_url = _validate_base_url(base_url)
    now_mono = time.monotonic()

    cached_entry = _SNAPSHOT_CACHE.get(clean_url)
    if not force and cache_ttl_sec > 0 and cached_entry is not None:
        cached_at, cached_payload = cached_entry
        if (now_mono - cached_at) < cache_ttl_sec:
            return {**cached_payload, "cached": True, "stale": False, "upstream_warning": ""}

    started = time.perf_counter()
    requests_url = f"{clean_url}/api/values/BrokerRequests/"
    minutes_url = f"{clean_url}/api/values/RequestsByMinutes/"

    async def _do_fetch(http: httpx.AsyncClient):
        return await asyncio.gather(
            http.get(requests_url, headers={"Accept": "application/json"}),
            http.get(minutes_url, headers={"Accept": "application/json"}),
            return_exceptions=True,
        )

    if client is not None:
        req_res, min_res = await _do_fetch(client)
    else:
        timeout = httpx.Timeout(max(2.0, float(timeout_sec)))
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as http:
            req_res, min_res = await _do_fetch(http)

    latency_ms = int((time.perf_counter() - started) * 1000)
    warnings: list[str] = []
    raw_requests: Any = None
    raw_minutes: Any = None

    if isinstance(req_res, Exception):
        warnings.append(f"BrokerRequests unavailable: {req_res}")
    elif req_res.status_code != 200:
        warnings.append(f"BrokerRequests returned HTTP {req_res.status_code}")
    else:
        try:
            raw_requests = req_res.json()
        except ValueError:
            warnings.append("BrokerRequests returned non-JSON response")

    if isinstance(min_res, Exception):
        warnings.append(f"RequestsByMinutes unavailable: {min_res}")
    elif min_res.status_code != 200:
        warnings.append(f"RequestsByMinutes returned HTTP {min_res.status_code}")
    else:
        try:
            raw_minutes = min_res.json()
        except ValueError:
            warnings.append("RequestsByMinutes returned non-JSON response")

    if raw_requests is None and raw_minutes is None:
        err_msg = "; ".join(warnings) or "Unable to reach upstream Broker Monitor."
        logger.warning("Broker Monitor upstream fetch failed (%s): %s", clean_url, err_msg)
        if cached_entry is not None and (now_mono - cached_entry[0]) <= STALE_FALLBACK_MAX_AGE_SEC:
            return {
                **cached_entry[1],
                "cached": True,
                "stale": True,
                "upstream_warning": err_msg,
            }
        raise BrokerMonitorUpstreamError(err_msg)

    # Gene - Dec 26, 2026: Preserve previous buckets or traffic if only one of the two upstream endpoints blipped
    prev_payload = cached_entry[1] if cached_entry is not None else None
    if raw_requests is not None:
        buckets = _normalize_buckets(raw_requests)
    elif prev_payload is not None:
        buckets = prev_payload["buckets"]
    else:
        buckets = _normalize_buckets({})

    if raw_minutes is not None:
        traffic = _normalize_traffic(raw_minutes)
    elif prev_payload is not None:
        traffic = prev_payload["traffic"]
    else:
        traffic = _normalize_traffic([])

    servers = _build_server_rollups(buckets, traffic)
    summary = _build_summary(buckets, traffic, servers)

    payload: dict[str, Any] = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source_url": clean_url,
        "upstream_latency_ms": latency_ms,
        "cached": False,
        "stale": False,
        "upstream_warning": "; ".join(warnings),
        "summary": summary,
        "servers": servers,
        "traffic": traffic,
        "buckets": buckets,
    }
    _SNAPSHOT_CACHE[clean_url] = (now_mono, payload)
    return payload


def _normalize_engine_detail_row(raw: dict[str, Any]) -> dict[str, Any]:
    def pick(*keys: str, default: Any = ""):
        for k in keys:
            if k in raw and raw[k] is not None:
                return raw[k]
        return default

    return {
        "app_name": str(pick("appName", "AppName", "app_name", default="")).strip(),
        "server": str(pick("server", "Server", default="")).strip(),
        "pid": _safe_int(pick("pid", "PID", "Pid", default=0)),
        "current": _safe_int(pick("totalCurrent", "TotalCurrent", "current", default=0)),
        "peak": _safe_int(pick("totalPeak", "TotalPeak", "peak", default=0)),
        "max": _safe_int(pick("totalMax", "TotalMax", "max", default=0)),
        "last_24h": _safe_int(pick("total24Hours", "Total24Hours", "last_24h", default=0)),
        "failed": _safe_int(pick("totalFailed", "TotalFailed", "failed", default=0)),
        "total": _safe_int(pick("total", "Total", default=0)),
    }


async def fetch_broker_details(
    base_url: str,
    app_name: str,
    server: str,
    *,
    timeout_sec: int = 8,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Fetch per-engine PID and capacity details while handling upstream 500 errors gracefully."""
    clean_url = _validate_base_url(base_url)
    clean_app = _validate_path_segment(app_name, "app_name")
    clean_server = _validate_path_segment(server, "server")
    endpoint = f"{clean_url}/api/Wrapper/GetBrokerDetails/{quote(clean_app, safe='')}/{quote(clean_server, safe='')}"

    try:
        if client is not None:
            resp = await client.get(endpoint, headers={"Accept": "application/json"})
        else:
            timeout = httpx.Timeout(max(2.0, float(timeout_sec)))
            async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as http:
                resp = await http.get(endpoint, headers={"Accept": "application/json"})
    except Exception as exc:
        logger.warning("Broker engine details request failed (%s/%s): %s", clean_app, clean_server, exc)
        return {
            "app_name": clean_app,
            "server": clean_server,
            "available": False,
            "upstream_status": 0,
            "message": f"Could not reach upstream broker engine details endpoint ({exc}).",
            "items": [],
        }

    if resp.status_code != 200:
        return {
            "app_name": clean_app,
            "server": clean_server,
            "available": False,
            "upstream_status": resp.status_code,
            "message": (
                f"Upstream /api/Wrapper/GetBrokerDetails returned HTTP {resp.status_code}. "
                "Engine PID stats will populate automatically once the upstream broker wrapper is available."
            ),
            "items": [],
        }

    try:
        raw_data = resp.json()
    except ValueError:
        return {
            "app_name": clean_app,
            "server": clean_server,
            "available": False,
            "upstream_status": resp.status_code,
            "message": "Upstream broker engine details endpoint returned non-JSON content.",
            "items": [],
        }

    rows = raw_data if isinstance(raw_data, list) else []
    items = [_normalize_engine_detail_row(r) for r in rows if isinstance(r, dict)]
    return {
        "app_name": clean_app,
        "server": clean_server,
        "available": True,
        "upstream_status": 200,
        "message": "",
        "items": items,
    }
