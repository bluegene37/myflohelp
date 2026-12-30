# Gene - Dec 30, 2026: End-to-end backend tests for federated search, API OpenAPI/Audit/Try-It, Schema Index Advisor, cross-links, and Broker SQLite telemetry/incidents
from __future__ import annotations

import json
import os
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient


def _login_super_admin(client: TestClient) -> dict:
    client.cookies.clear()
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
            "password": os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def _seed_sample_schema_scan(conn) -> dict[str, int]:
    """Insert a compact Database Map scan with an unindexed join column, missing-PK table, and JOBSCHEDULER program."""
    from app.database import utc_now_iso

    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO schema_scans (
            source_dir, scanner_version, sql_server, sql_database, sql_synced_at,
            tables_count, columns_count, indexes_count, links_count, programs_scanned,
            sql_tasks_count, created_at
        ) VALUES ('C:\\src', '1.0', 'localhost', 'myFLODemo', ?, 2, 4, 1, 1, 1, 1, ?)
        """,
        (now, now),
    )
    scan_id = int(cur.lastrowid)

    t1 = int(
        conn.execute(
            """
            INSERT INTO schema_tables (
                scan_id, xml_id, name, physical_name, data_source, sql_schema,
                in_xml, in_sql, sql_row_count, column_count, index_count,
                pk_columns_json, outgoing_link_count, incoming_link_count, program_usage_count
            ) VALUES (?, 10, 'JobHeader', 'dJobHeader', 'MyFlo', 'dbo', 1, 1, 125000, 2, 1, '["JobID"]', 1, 0, 5)
            """,
            (scan_id,),
        ).lastrowid
    )
    t2 = int(
        conn.execute(
            """
            INSERT INTO schema_tables (
                scan_id, xml_id, name, physical_name, data_source, sql_schema,
                in_xml, in_sql, sql_row_count, column_count, index_count,
                pk_columns_json, outgoing_link_count, incoming_link_count, program_usage_count
            ) VALUES (?, 11, 'JobAuditStage', 'dJobAuditStage', 'MyFlo', 'dbo', 1, 1, 48000, 2, 0, '[]', 0, 1, 4)
            """,
            (scan_id,),
        ).lastrowid
    )

    conn.execute(
        """
        INSERT INTO schema_columns (scan_id, table_id, ordinal, name, db_column_name, data_type, sql_data_type, is_pk_xml, is_pk_sql, program_usage_count)
        VALUES (?, ?, 1, 'JobID', 'JobID', 'Numeric', 'int', 1, 1, 5),
               (?, ?, 2, 'CustomerCode', 'CustomerCode', 'Alpha', 'nvarchar(30)', 0, 0, 4),
               (?, ?, 1, 'ParentJobID', 'ParentJobID', 'Numeric', 'int', 0, 0, 4),
               (?, ?, 2, 'Notes', 'Notes', 'Alpha', 'nvarchar(200)', 0, 0, 2)
        """,
        (scan_id, t1, scan_id, t1, scan_id, t2, scan_id, t2),
    )

    conn.execute(
        """
        INSERT INTO schema_indexes (scan_id, table_id, name, source, is_primary, is_unique, columns_json)
        VALUES (?, ?, 'PK_dJobHeader', 'both', 1, 1, '["JobID"]'),
               (?, ?, 'IX_XML_Only_Customer', 'xml_only', 0, 0, '["CustomerCode"]')
        """,
        (scan_id, t1, scan_id, t1),
    )

    conn.execute(
        """
        INSERT INTO schema_links (
            scan_id, from_table_id, from_col_name, to_table_id, to_col_name,
            link_origin, exact_count, range_count, program_count, occurrence_count, confidence
        ) VALUES (?, ?, 'JobID', ?, 'ParentJobID', 'both', 6, 2, 5, 8, 'high')
        """,
        (scan_id, t1, t2),
    )

    conn.execute(
        """
        INSERT INTO schema_programs (
            scan_id, program_id, name, public_name, folder_name, filename,
            task_type, table_count, link_count, sql_task_count
        ) VALUES (?, 678, 'ViewJobSchedulerMain', 'JOBSCHEDULER', 'Scheduling', 'Prg_678.xml', 'W', 2, 1, 1)
        """,
        (scan_id,),
    )
    conn.execute(
        """
        INSERT INTO schema_table_usages (
            scan_id, table_id, program_id, program_name, program_file, program_folder,
            task_path, usage_kind, access_mode
        ) VALUES (?, ?, 678, 'ViewJobSchedulerMain', 'Prg_678.xml', 'Scheduling', '1', 'main', 'W'),
                 (?, ?, 678, 'ViewJobSchedulerMain', 'Prg_678.xml', 'Scheduling', '1.1', 'link_query', 'R')
        """,
        (scan_id, t1, scan_id, t2),
    )
    return {"scan_id": scan_id, "t1": t1, "t2": t2, "program_id": 678}


def test_federated_search_rbac_and_cross_module_hits(isolated_env):
    client, _ = isolated_env
    from app.database import db_session

    with db_session() as conn:
        _seed_sample_schema_scan(conn)

    # Gene - Dec 30, 2026: Public unauthenticated caller only sees Help articles scope
    pub_res = client.get("/api/v1/search/federated?q=JobHeader")
    assert pub_res.status_code == 200
    pub_data = pub_res.json()
    assert pub_data["available_scopes"] == ["articles"]
    assert "tables" not in pub_data["groups"]
    assert "apis" not in pub_data["groups"]

    # Gene - Dec 30, 2026: Super Admin receives federated hits across tables, programs, APIs, and playbook
    _login_super_admin(client)
    staff_res = client.get("/api/v1/search/federated?q=JobHeader")
    assert staff_res.status_code == 200
    staff_data = staff_res.json()
    assert {"articles", "apis", "tables", "programs", "playbook"} <= set(staff_data["available_scopes"])
    assert any(item["kind"] == "table" and "JobHeader" in item["title"] for item in staff_data["items"])

    prog_res = client.get("/api/v1/search/federated", params={"q": "#678", "scope": "programs"})
    assert prog_res.status_code == 200
    assert any(item["kind"] == "program" and item["id"] == 678 for item in prog_res.json()["items"])


def test_content_health_contract_mark_reviewed_body_and_engineering_context(isolated_env):
    client, _ = isolated_env
    from app.database import db_session

    with db_session() as conn:
        _seed_sample_schema_scan(conn)

    _login_super_admin(client)
    created = client.post(
        "/api/v1/articles",
        json={
            "title": "Job Scheduler Screen Guide",
            "summary": "",
            "audience": "public",
            "doc_type": "user_guide",
            "status": "published",
            "content_md": "Broken link to [missing](/docs/does-not-exist).",
            "review_due_at": "2020-01-01",
            "screen_keys": [{"screen_key": "JOBSCHEDULER", "legacy_doc_id": "46159", "is_primary": True}],
        },
    )
    assert created.status_code == 201, created.text
    art_id = created.json()["id"]

    health = client.get("/api/v1/studio/content-health?limit=5")
    assert health.status_code == 200
    h_json = health.json()
    assert h_json["overdue_review_count"] >= 1
    assert h_json["articles_with_issues"] >= 1
    flagged = next(i for i in h_json["items"] if i["id"] == art_id)
    assert flagged["article_id"] == art_id

    # Gene - Dec 30, 2026: Mark reviewed using JSON body payload { next_review_days: 90 }
    rev_res = client.post(f"/api/v1/articles/{art_id}/mark-reviewed", json={"next_review_days": 90})
    assert rev_res.status_code == 200
    assert rev_res.json()["review_overdue"] is False

    # Gene - Dec 30, 2026: Resolve staff engineering context for JOBSCHEDULER screen key
    eng_res = client.get("/api/v1/context/engineering?screens=JOBSCHEDULER")
    assert eng_res.status_code == 200
    eng = eng_res.json()
    assert any(p["program_id"] == 678 for p in eng["programs"])
    assert any(t["name"] == "JobHeader" for t in eng["tables"])


def test_api_catalog_openapi_audit_cross_links_and_try_it(isolated_env):
    client, _ = isolated_env
    from app.database import db_session

    with db_session() as conn:
        _seed_sample_schema_scan(conn)

    _login_super_admin(client)

    # Gene - Dec 30, 2026: Create a deprecated endpoint with an active verified uniPaaS usage & missing route param doc to trigger audit
    create_ep = client.post(
        "/api/v1/api-catalog",
        json={
            "http_method": "POST",
            "route": "/api/v2/scheduler/{jobId:int}/legacy-touch",
            "title": "Legacy Touch Job",
            "category": "job-scheduler",
            "api_group": "v2-scheduler",
            "controller_name": "JobSchedulerV2Controller",
            "auth_mode": "jwt",
            "summary": "Legacy endpoint kept for compatibility.",
            "params": [],
            "body_schema_name": "LegacyTouchDto",
            "body_fields": [{"name": "note", "type": "string", "required": True, "nullable": False}],
            "sample_request": '{"note":"ok"}',
            "is_deprecated": True,
            "usages": [
                {
                    "source_type": "unipaas",
                    "area": "Scheduling",
                    "target": "ViewJobSchedulerMain",
                    "program_id": 678,
                    "program_public": "JOBSCHEDULER",
                    "inferred": False,
                }
            ],
        },
    )
    assert create_ep.status_code == 201, create_ep.text
    ep_id = create_ep.json()["id"]

    # Gene - Dec 30, 2026: 1. OpenAPI 3.1 export
    oa_res = client.get("/api/v1/api-catalog/openapi.json?api_group=v2-scheduler")
    assert oa_res.status_code == 200
    spec = oa_res.json()
    assert spec["openapi"] == "3.1.0"
    assert "/api/v2/scheduler/{jobId}/legacy-touch" in spec["paths"]
    assert "LegacyTouchDto" in spec["components"]["schemas"]

    # Gene - Dec 30, 2026: 2. Contract & Catalog Audit
    audit_res = client.get("/api/v1/api-catalog/audit")
    assert audit_res.status_code == 200
    findings = audit_res.json()["findings"]
    ep_findings = [f for f in findings if f["endpoint_id"] == ep_id]
    assert any(f["kind"] == "deprecated_active_callers" for f in ep_findings)
    assert any(f["kind"] == "route_param_mismatch" for f in ep_findings)

    # Gene - Dec 30, 2026: 3. Cross-links to Database Map program & tables
    cl_res = client.get(f"/api/v1/api-catalog/{ep_id}/cross-links")
    assert cl_res.status_code == 200
    cl_data = cl_res.json()
    assert any(p["program_id"] == 678 for p in cl_data["programs"])
    assert any(t["name"] == "JobHeader" for t in cl_data["tables"])

    # Gene - Dec 30, 2026: 4. Try-It disabled by default -> 403
    disabled_try = client.post(
        f"/api/v1/api-catalog/{ep_id}/try",
        json={"path_params": {"jobId": "42"}, "body_text": '{"note":"hi"}'},
    )
    assert disabled_try.status_code == 403

    # Gene - Dec 30, 2026: Enable Try-It via Super Admin runtime settings (PATCH) and verify path-traversal guard + mocked upstream execution
    cfg_res = client.patch(
        "/api/v1/settings/env-config",
        json={
            "overrides": {
                "MYFLO_API_TRY_IT_ENABLED": True,
                "MYFLO_API_TRY_IT_BASE_URL": "http://localhost:5099",
            }
        },
    )
    assert cfg_res.status_code == 200, cfg_res.text

    bad_try = client.post(
        f"/api/v1/api-catalog/{ep_id}/try",
        json={"path_params": {"jobId": "../admin"}, "body_text": "{}"},
    )
    assert bad_try.status_code == 400

    real_async_client = httpx.AsyncClient

    def _mock_try_client(*args, **kwargs):
        transport = httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                headers={"Content-Type": "application/json"},
                json={"updated": True, "echoUrl": str(req.url)},
            )
        )
        return real_async_client(*args, transport=transport, **kwargs)

    with patch("app.services.api_catalog_intelligence.httpx.AsyncClient", side_effect=_mock_try_client):
        ok_try = client.post(
            f"/api/v1/api-catalog/{ep_id}/try",
            json={"path_params": {"jobId": "42"}, "query_params": {"dryRun": "1"}, "body_text": '{"note":"ok"}'},
        )
    assert ok_try.status_code == 200, ok_try.text
    try_data = ok_try.json()
    assert try_data["status_code"] == 200
    assert try_data["is_json"] is True
    assert try_data["target_url"] == "http://localhost:5099/api/v2/scheduler/42/legacy-touch?dryRun=1"
    assert '"updated": true' in try_data["body_text"]


def test_schema_map_index_advisor_and_cross_links(isolated_env):
    client, _ = isolated_env
    from app.database import db_session

    with db_session() as conn:
        ids = _seed_sample_schema_scan(conn)

    _login_super_admin(client)

    adv_res = client.get("/api/v1/schema-map/advisor")
    assert adv_res.status_code == 200
    adv = adv_res.json()
    assert adv["summary"]["missing_indexes_count"] >= 1
    rec = next(r for r in adv["missing_indexes"] if r["table_name"] == "JobAuditStage")
    assert rec["column_name"] == "ParentJobID"
    assert "CREATE NONCLUSTERED INDEX" in rec["ddl"]
    assert any(t["table_name"] == "JobAuditStage" for t in adv["missing_pk_tables"])
    assert any(x["index_name"] == "IX_XML_Only_Customer" for x in adv["xml_only_indexes"])
    assert any(w["table_name"] == "JobHeader" for w in adv["write_hotspots"])

    tbl_cl = client.get(f"/api/v1/schema-map/tables/{ids['t2']}/cross-links")
    assert tbl_cl.status_code == 200
    assert len(tbl_cl.json()["missing_indexes"]) >= 1

    prog_cl = client.get(f"/api/v1/schema-map/programs/{ids['program_id']}/cross-links")
    assert prog_cl.status_code == 200
    assert prog_cl.json()["broker_query"] == "JOBSCHEDULER"


def test_broker_telemetry_history_anomalies_incidents_hooks_and_program_resolver(isolated_env):
    client, _ = isolated_env
    from app.database import db_session

    with db_session() as conn:
        _seed_sample_schema_scan(conn)

    _login_super_admin(client)

    fake_snapshot = {
        "fetched_at": "2026-12-30T10:00:00Z",
        "source_url": "http://192.168.100.70:58801",
        "upstream_latency_ms": 24,
        "cached": False,
        "stale": False,
        "upstream_warning": "",
        "summary": {
            "failed_count": 2,
            "in_use_count": 0,
            "in_progress_count": 1,
            "long_count": 0,
            "auto_batch_count": 0,
            "latest_count": 1,
            "attention_count": 2,
            "longest_in_progress_sec": 4,
            "longest_request_sec": 4,
            "current_rpm": 120,
            "peak_rpm": 120,
            "avg_rpm": 30.0,
            "total_window_requests": 480,
            "server_count": 1,
            "unique_apps": ["HKI"],
            "health_state": "critical",
        },
        "servers": [
            {
                "server_name": "myfloweb19",
                "server_fqdn": "myfloweb19.local",
                "role": "web",
                "in_progress": 1,
                "failed": 2,
                "in_use": 0,
                "long": 0,
                "latest_rpm": 120,
                "peak_rpm": 120,
                "avg_rpm": 30.0,
                "total_window_requests": 480,
                "max_elapsed_sec": 4,
                "status": "critical",
            }
        ],
        "traffic": {
            "minutes": [f"2026-12-30T09:{m:02d}:00" for m in range(15)],
            "total_per_minute": [20] * 14 + [120],
            "series": [],
        },
        "buckets": {
            "failed": [
                {
                    "bucket": "failed",
                    "submitted_at": "2026-12-30T09:14:10",
                    "app_name": "HKI",
                    "prog_name": "JOBSCHEDULER",
                    "server_name": "myfloweb19",
                    "server_fqdn": "myfloweb19.local",
                    "status": "FAILED",
                    "elapsed_sec": 0,
                    "response_text": "INF-ERR",
                },
                {
                    "bucket": "failed",
                    "submitted_at": "2026-12-30T09:14:12",
                    "app_name": "HKI",
                    "prog_name": "AutoBatchRequester",
                    "server_name": "myfloweb19",
                    "server_fqdn": "myfloweb19.local",
                    "status": "FAILED",
                    "elapsed_sec": 0,
                    "response_text": "INF-ERR",
                },
            ],
            "inUse": [],
            "inProgress": [],
            "long": [],
            "autoBatch": [],
            "latest": [],
        },
    }

    with patch("app.routers.broker_monitor.fetch_broker_snapshot", new=AsyncMock(return_value=fake_snapshot)):
        snap_res = client.get("/api/v1/broker-monitor/snapshot")
        assert snap_res.status_code == 200
        snap_json = snap_res.json()
        assert any(a["kind"] == "traffic_spike" for a in snap_json["anomalies"])
        assert snap_json["open_incidents_count"] >= 1

    # Gene - Dec 30, 2026: Persisted SQLite history
    hist = client.get("/api/v1/broker-monitor/history?hours=24")
    assert hist.status_code == 200
    assert hist.json()["summary"]["sample_minutes"] >= 1
    assert hist.json()["summary"]["peak_rpm"] == 120

    # Gene - Dec 30, 2026: Durable incidents + acknowledgment
    inc_res = client.get("/api/v1/broker-monitor/incidents?status=open")
    assert inc_res.status_code == 200
    incidents = inc_res.json()["items"]
    assert len(incidents) >= 1
    first_id = incidents[0]["id"]

    ack_res = client.post(
        f"/api/v1/broker-monitor/incidents/{first_id}/ack",
        json={"note": "Investigating myfloweb19 worker recycle"},
    )
    assert ack_res.status_code == 200
    assert ack_res.json()["status"] == "acknowledged"

    # Gene - Dec 30, 2026: SSRF block on link-local metadata IP for webhook URL
    bad_hook = client.put(
        "/api/v1/broker-monitor/notifications",
        json={
            "enabled": True,
            "min_severity": "critical",
            "cooldown_minutes": 10,
            "webhook_url": "http://169.254.169.254/latest/meta-data",
            "email_recipients": "",
        },
    )
    assert bad_hook.status_code == 400

    ok_hook = client.put(
        "/api/v1/broker-monitor/notifications",
        json={
            "enabled": True,
            "min_severity": "warning",
            "cooldown_minutes": 15,
            "webhook_url": "https://hooks.example.com/services/T00/B00/KEY",
            "email_recipients": "ops@myflo.com.au",
        },
    )
    assert ok_hook.status_code == 200
    assert ok_hook.json()["enabled"] is True

    # Gene - Dec 30, 2026: Resolve live Broker prog_name -> Database Map program #678
    res_prog = client.get("/api/v1/broker-monitor/resolve-program?prog_name=JOBSCHEDULER")
    assert res_prog.status_code == 200
    assert res_prog.json()["found"] is True
    assert res_prog.json()["program"]["program_id"] == 678
