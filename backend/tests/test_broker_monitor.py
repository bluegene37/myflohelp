# Gene - Dec 26, 2026: Tests for Broker Monitor proxy normalization, caching, RBAC defaults, and engine details fallback
import json
import os
import secrets

import httpx
import pytest

from app.database import db_session
from app.init_db import initialize_database
from app.services import broker_monitor as bm_service


def _login(client, email: str, password: str):
    client.cookies.clear()
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def _login_super_admin(client):
    return _login(
        client,
        os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
        os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
    )


def _sample_requests_payload():
    return {
        "inUse": [
            {
                "rqsSubmitted": "2026-12-26T18:10:00",
                "rqsAppName": "ETS-WA",
                "rqsProgName": "AutoBatchRequester",
                "rqsServer": "myflobatch1.myflo.enets.local",
                "rqsStatus": "FAILED",
                "rqsElapsedTime": 0,
                "rqsResponseText": "INF-APP-IN-USE",
                "serverName": "myflobatch1",
            }
        ],
        "failed": [
            {
                "rqsSubmitted": "2026-12-26T18:15:10",
                "rqsAppName": "WaterBrothers",
                "rqsProgName": "GetFormSummary",
                "rqsServer": "myfloweb19.myflo.enets.local",
                "rqsStatus": "FAILED",
                "rqsElapsedTime": 3,
                "rqsResponseText": "INF-APP-NOT-FOUND",
                "serverName": "myfloweb19",
            }
        ],
        "inProgress": [
            {
                "rqsSubmitted": "2026-12-26T18:19:01",
                "rqsAppName": "HKI",
                "rqsProgName": "SYSWebListReportQuestions",
                "rqsServer": "myfloweb17.myflo.enets.local",
                "rqsStatus": "IN_PROGRESS",
                "rqsElapsedTime": 14,
                "rqsResponseText": "",
                "serverName": "myfloweb17",
            },
            {
                "rqsSubmitted": "2026-12-26T18:19:12",
                "rqsAppName": "AllState",
                "rqsProgName": "JobList",
                "rqsServer": "myfloweb19.myflo.enets.local",
                "rqsStatus": "IN_PROGRESS",
                "rqsElapsedTime": 2,
                "rqsResponseText": "",
                "serverName": "myfloweb19",
            },
        ],
        "long": [
            {
                "rqsSubmitted": "2026-12-26T18:18:40",
                "rqsAppName": "HKI",
                "rqsProgName": "SYSWebListReportQuestions",
                "rqsServer": "myfloweb17.myflo.enets.local",
                "rqsStatus": "IN_PROGRESS",
                "rqsElapsedTime": 24,
                "rqsResponseText": "",
                "serverName": "myfloweb17",
            }
        ],
        "autoBatch": [
            {
                "rqsSubmitted": "2026-12-26T18:19:14",
                "rqsAppName": "myFloDemo",
                "rqsProgName": "AutoBatchRequester",
                "rqsServer": "myflobatch3.myflo.enets.local   ",
                "rqsStatus": "DONE",
                "rqsElapsedTime": 1,
                "rqsResponseText": "-OK",
                "serverName": "myflobatch3",
            }
        ],
        "latest": [
            {
                "rqsSubmitted": "2026-12-26T18:19:15",
                "rqsAppName": "myFloDemo",
                "rqsProgName": "AutoBatchRequester",
                "rqsServer": "myflobatch3.myflo.enets.local",
                "rqsStatus": "DONE",
                "rqsElapsedTime": 1,
                "rqsResponseText": "-OK",
                "serverName": "myflobatch3",
            }
        ],
    }


def _sample_minutes_payload():
    return [
        {
            "rqsServer": "myfloweb19.myflo.enets.local                     ",
            "serverName": "myfloweb19",
            "rqsSubmittedMinute": "2026-12-26T18:18:00",
            "rqsRequestCount": 12,
        },
        {
            "rqsServer": "myflobatch3.myflo.enets.local                    ",
            "serverName": "myflobatch3",
            "rqsSubmittedMinute": "2026-12-26T18:18:00",
            "rqsRequestCount": 8,
        },
        {
            "rqsServer": "myfloweb19.myflo.enets.local                     ",
            "serverName": "myfloweb19",
            "rqsSubmittedMinute": "2026-12-26T18:19:00",
            "rqsRequestCount": 20,
        },
        {
            "rqsServer": "myflobatch3.myflo.enets.local                    ",
            "serverName": "myflobatch3",
            "rqsSubmittedMinute": "2026-12-26T18:19:00",
            "rqsRequestCount": 10,
        },
    ]


def _patch_async_client(monkeypatch: pytest.MonkeyPatch, handler):
    real_async_client = httpx.AsyncClient
    transport = httpx.MockTransport(handler)

    def _factory(*args, **kwargs):
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(bm_service.httpx, "AsyncClient", _factory)


def test_broker_monitor_rbac_all_default_levels_and_non_destructive_backfill(isolated_env):
    client, _ = isolated_env
    bm_service.clear_broker_cache()

    # Unauthenticated access is blocked
    assert client.get("/api/v1/broker-monitor/snapshot").status_code == 401
    assert client.get("/api/v1/broker-monitor/details?app_name=HKI&server=myfloweb17").status_code == 401

    _login_super_admin(client)
    levels = {lvl["slug"]: lvl for lvl in client.get("/api/v1/access-levels").json()["items"]}
    for slug in ("super_admin", "admin", "editor", "developer", "support"):
        assert levels[slug]["menus"].get("broker_monitor") is True, f"{slug} should have broker_monitor enabled"

    # Simulate legacy DB missing broker_monitor on support, and explicit opt-out on editor
    with db_session() as conn:
        sup_row = conn.execute("SELECT id, menus_json FROM access_levels WHERE slug = 'support'").fetchone()
        sup_m = json.loads(sup_row["menus_json"] or "{}")
        sup_m.pop("broker_monitor", None)
        conn.execute("UPDATE access_levels SET menus_json = ? WHERE id = ?", (json.dumps(sup_m), sup_row["id"]))

        ed_row = conn.execute("SELECT id, menus_json FROM access_levels WHERE slug = 'editor'").fetchone()
        ed_m = json.loads(ed_row["menus_json"] or "{}")
        ed_m["broker_monitor"] = False
        conn.execute("UPDATE access_levels SET menus_json = ? WHERE id = ?", (json.dumps(ed_m), ed_row["id"]))

    initialize_database(seed_welcome=False)

    refreshed = {lvl["slug"]: lvl for lvl in client.get("/api/v1/access-levels").json()["items"]}
    assert refreshed["support"]["menus"].get("broker_monitor") is True
    assert refreshed["editor"]["menus"].get("broker_monitor") is False

    # User on editor level (now explicitly disabled) gets 403
    ed_pw = f"Ed_{secrets.token_urlsafe(8)}!1"
    created = client.post(
        "/api/v1/users",
        json={
            "email": "editor_no_broker@example.invalid",
            "full_name": "Editor No Broker",
            "password": ed_pw,
            "role": "editor",
            "access_level_id": refreshed["editor"]["id"],
        },
    )
    assert created.status_code in (200, 201), created.text

    _login(client, "editor_no_broker@example.invalid", ed_pw)
    assert client.get("/api/v1/broker-monitor/snapshot").status_code == 403
    assert client.get("/api/v1/broker-monitor/details?app_name=HKI&server=myfloweb17").status_code == 403


def test_broker_monitor_snapshot_normalization_cache_and_stale_fallback(isolated_env, monkeypatch):
    client, _ = isolated_env
    bm_service.clear_broker_cache()
    _login_super_admin(client)

    state = {"fail_upstream": False, "calls": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        state["calls"] += 1
        if state["fail_upstream"]:
            raise httpx.ConnectError("connection refused", request=request)
        if request.url.path.endswith("/api/values/BrokerRequests/"):
            return httpx.Response(200, json=_sample_requests_payload())
        if request.url.path.endswith("/api/values/RequestsByMinutes/"):
            return httpx.Response(200, json=_sample_minutes_payload())
        return httpx.Response(404)

    _patch_async_client(monkeypatch, handler)

    # First call hits upstream
    res1 = client.get("/api/v1/broker-monitor/snapshot")
    assert res1.status_code == 200, res1.text
    body1 = res1.json()
    assert body1["cached"] is False
    assert body1["stale"] is False
    assert state["calls"] == 2

    # Summary & normalized fields
    summary = body1["summary"]
    assert summary["failed_count"] == 1
    assert summary["in_use_count"] == 1
    assert summary["in_progress_count"] == 2
    assert summary["long_count"] == 1
    assert summary["auto_batch_count"] == 1
    assert summary["latest_count"] == 1
    assert summary["longest_in_progress_sec"] == 14
    assert summary["current_rpm"] == 30
    assert summary["peak_rpm"] == 30
    assert summary["health_state"] == "critical"

    # Space-padded FQDNs are trimmed cleanly and uptime/delta metrics computed
    servers_by_name = {s["server_name"]: s for s in body1["servers"]}
    assert servers_by_name["myfloweb19"]["server_fqdn"] == "myfloweb19.myflo.enets.local"
    assert servers_by_name["myflobatch3"]["server_fqdn"] == "myflobatch3.myflo.enets.local"
    assert servers_by_name["myflobatch3"]["role"] == "batch"
    assert servers_by_name["myfloweb19"]["role"] == "web"
    assert servers_by_name["myfloweb19"]["failed"] == 1
    assert servers_by_name["myfloweb19"]["active_minutes"] == 2
    assert servers_by_name["myfloweb19"]["total_minutes"] == 2
    assert servers_by_name["myfloweb19"]["uptime_pct"] == 100.0
    assert servers_by_name["myfloweb19"]["delta_rpm"] == 8
    assert servers_by_name["myfloweb19"]["silent_minutes_trailing"] == 0
    assert servers_by_name["myfloweb19"]["trend_pct"] == 66.7

    # InProgress sorted longest elapsed first
    in_prog = body1["buckets"]["inProgress"]
    assert [r["app_name"] for r in in_prog] == ["HKI", "AllState"]

    # Second call within TTL uses cache
    res2 = client.get("/api/v1/broker-monitor/snapshot")
    assert res2.status_code == 200
    assert res2.json()["cached"] is True
    assert state["calls"] == 2

    # Force refresh bypasses cache
    res3 = client.get("/api/v1/broker-monitor/snapshot?force=true")
    assert res3.status_code == 200
    assert res3.json()["cached"] is False
    assert state["calls"] == 4

    # Transient upstream failure falls back to stale cache cleanly
    state["fail_upstream"] = True
    res4 = client.get("/api/v1/broker-monitor/snapshot?force=true")
    assert res4.status_code == 200
    body4 = res4.json()
    assert body4["stale"] is True
    assert body4["upstream_warning"] != ""

    # With cold cache and upstream down, returns 502
    bm_service.clear_broker_cache()
    res5 = client.get("/api/v1/broker-monitor/snapshot")
    assert res5.status_code == 502


def test_broker_monitor_details_success_graceful_500_and_validation(isolated_env, monkeypatch):
    client, _ = isolated_env
    bm_service.clear_broker_cache()
    _login_super_admin(client)

    mode = {"status": 200}

    def handler(request: httpx.Request) -> httpx.Response:
        if mode["status"] == 500:
            return httpx.Response(500, text="<html><title>Error - WebBrokerMonitorV2</title></html>")
        return httpx.Response(
            200,
            json=[
                {
                    "appName": "HKI",
                    "server": "myfloweb17",
                    "pid": 8420,
                    "totalCurrent": 2,
                    "totalPeak": 6,
                    "totalMax": 10,
                    "total24Hours": 412,
                    "totalFailed": 1,
                    "total": 9821,
                }
            ],
        )

    _patch_async_client(monkeypatch, handler)

    # Normal 200 engine details
    ok_res = client.get("/api/v1/broker-monitor/details?app_name=HKI&server=myfloweb17")
    assert ok_res.status_code == 200, ok_res.text
    ok_body = ok_res.json()
    assert ok_body["available"] is True
    assert ok_body["upstream_status"] == 200
    assert len(ok_body["items"]) == 1
    assert ok_body["items"][0]["pid"] == 8420
    assert ok_body["items"][0]["last_24h"] == 412
    assert ok_body["items"][0]["failed"] == 1

    # Upstream HTTP 500 HTML error is surfaced gracefully without throwing 500 to UI
    mode["status"] = 500
    err_res = client.get("/api/v1/broker-monitor/details?app_name=HKI&server=myfloweb17")
    assert err_res.status_code == 200
    err_body = err_res.json()
    assert err_body["available"] is False
    assert err_body["upstream_status"] == 500
    assert err_body["items"] == []
    assert "500" in err_body["message"]

    # Path traversal / invalid path characters rejected with 400
    assert client.get("/api/v1/broker-monitor/details?app_name=../etc&server=myfloweb17").status_code == 400
    assert client.get("/api/v1/broker-monitor/details?app_name=HKI&server=host/evil").status_code == 400


def test_broker_monitor_url_runtime_override(isolated_env, monkeypatch):
    client, _ = isolated_env
    bm_service.clear_broker_cache()
    _login_super_admin(client)

    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(str(request.url))
        if request.url.path.endswith("/api/values/BrokerRequests/"):
            return httpx.Response(200, json=_sample_requests_payload())
        return httpx.Response(200, json=_sample_minutes_payload())

    _patch_async_client(monkeypatch, handler)

    override_res = client.patch(
        "/api/v1/settings/env-config",
        json={"overrides": {"MYFLO_BROKER_MONITOR_URL": "http://127.0.0.1:58801"}},
    )
    assert override_res.status_code == 200, override_res.text

    snap = client.get("/api/v1/broker-monitor/snapshot")
    assert snap.status_code == 200, snap.text
    assert snap.json()["source_url"] == "http://127.0.0.1:58801"
    assert all(u.startswith("http://127.0.0.1:58801/api/values/") for u in seen_urls)


# Gene - Dec 27, 2026: Verify persistent Broker Monitor alert rules CRUD, validation, reset, and RBAC
def test_broker_monitor_alert_rules_defaults_save_validation_and_reset(isolated_env):
    client, _ = isolated_env

    # Gene - Dec 27, 2026: Unauthenticated access to alert rules is blocked
    assert client.get("/api/v1/broker-monitor/rules").status_code == 401
    assert client.put("/api/v1/broker-monitor/rules", json={"version": 1, "rules": []}).status_code == 401
    assert client.post("/api/v1/broker-monitor/rules/reset").status_code == 401

    _login_super_admin(client)

    # Gene - Dec 27, 2026: Defaults include all 9 built-in production rules with metadata intact
    res_default = client.get("/api/v1/broker-monitor/rules")
    assert res_default.status_code == 200, res_default.text
    body = res_default.json()
    assert body["version"] == 1
    assert body["is_default"] is True
    assert len(body["rules"]) == 9
    rule_ids = [r["id"] for r in body["rules"]]
    assert "default-failed" in rule_ids
    assert "hoam00e75a8ozgxz" in rule_ids
    assert "houflyro5tcmig7j" in rule_ids

    crit_rule = next(r for r in body["rules"] if r["id"] == "hoam00e75a8ozgxz")
    assert crit_rule["severity"] == "critical"
    assert crit_rule["teamsAlertDescriptionEnabled"] is True
    assert crit_rule["teamsAlertDescription"] == "Can anyone check {appname}?"

    # Gene - Dec 27, 2026: Add a new custom rule and persist via PUT
    updated_rules = list(body["rules"])
    updated_rules.append(
        {
            "id": "custom-inuse-alert",
            "name": "Critical (App In Use Spike)",
            "enabled": True,
            "kind": "alert",
            "severity": "critical",
            "conditions": [
                {"field": "table", "op": "contains", "value": "inUse"},
                {"field": "appCount", "op": "greaterOrEqual", "value": "2"},
            ],
            "teamsAlertDescriptionEnabled": True,
            "teamsAlertDescription": "Check App In Use for {appname}",
        }
    )
    res_save = client.put("/api/v1/broker-monitor/rules", json={"version": 1, "rules": updated_rules})
    assert res_save.status_code == 200, res_save.text
    saved = res_save.json()
    assert saved["is_default"] is False
    assert len(saved["rules"]) == 10
    assert saved["updated_at"] != ""

    res_reloaded = client.get("/api/v1/broker-monitor/rules")
    assert res_reloaded.status_code == 200
    assert res_reloaded.json()["is_default"] is False
    assert len(res_reloaded.json()["rules"]) == 10
    assert any(r["id"] == "custom-inuse-alert" for r in res_reloaded.json()["rules"])

    # Gene - Dec 27, 2026: Invalid field or non-numeric elapse is rejected with HTTP 400
    bad_field = client.put(
        "/api/v1/broker-monitor/rules",
        json={
            "version": 1,
            "rules": [
                {
                    "name": "Bad Field",
                    "conditions": [{"field": "unknownField", "op": "contains", "value": "x"}],
                }
            ],
        },
    )
    assert bad_field.status_code == 400

    bad_num = client.put(
        "/api/v1/broker-monitor/rules",
        json={
            "version": 1,
            "rules": [
                {
                    "name": "Bad Elapse",
                    "conditions": [{"field": "elapse", "op": "greater", "value": "not-a-number"}],
                }
            ],
        },
    )
    assert bad_num.status_code == 400

    # Gene - Dec 27, 2026: Reset restores the 9 default rules
    res_reset = client.post("/api/v1/broker-monitor/rules/reset")
    assert res_reset.status_code == 200, res_reset.text
    assert res_reset.json()["is_default"] is True
    assert len(res_reset.json()["rules"]) == 9
