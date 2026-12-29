# Gene - Dec 19, 2026: Backend tests for Database Map RBAC, XML+SQL ingestion, endpoints, and serverless guards
import io
import json
import os
import sqlite3

from fastapi.testclient import TestClient


def _login(client: TestClient, email: str, password: str) -> dict:
    client.cookies.clear()
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def _login_super_admin(client: TestClient) -> dict:
    return _login(
        client,
        os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
        os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
    )


def _sample_snapshot() -> dict:
    return {
        "scanner_version": "0.1.0",
        "source_dir": r"C:\Fake\source",
        "include_unused": False,
        "include_orphans": False,
        "duration_ms": 120,
        "stats": {
            "tables_total": 2,
            "columns_total": 4,
            "xml_indexes_total": 2,
            "programs_listed": 3,
            "programs_scanned": 2,
            "programs_skipped_unused": 1,
            "subtasks_skipped_unused": 2,
            "links_total": 1,
            "link_usages_total": 1,
            "table_usages_total": 2,
            "program_calls_total": 1,
        },
        "warnings": [],
        "tables": [
            {
                "xml_id": 131,
                "name": "dJobs",
                "physical_name": "dJobs",
                "data_source": "MyFlo",
                "folder_name": "Core",
                "object_type": "T",
                "comment": "",
                "position_index": 1,
                "columns": [
                    {
                        "xml_col_id": 1,
                        "ordinal": 1,
                        "name": "jobID",
                        "db_column_name": "jobID",
                        "data_type": "NUMERIC",
                        "picture": "8",
                        "size_len": 4,
                        "decimals": 0,
                        "nullable": False,
                        "default_value": "0",
                    },
                    {
                        "xml_col_id": 22,
                        "ordinal": 2,
                        "name": "jobCustomerID",
                        "db_column_name": "jobCustomerID",
                        "data_type": "NUMERIC",
                        "picture": "8",
                        "size_len": 4,
                        "decimals": 0,
                        "nullable": False,
                        "default_value": "0",
                    },
                ],
                "indexes": [
                    {
                        "xml_index_id": 1,
                        "name": "dJobsidx",
                        "physical_name": "dJobsidx",
                        "is_primary": True,
                        "is_position_index": True,
                        "is_unique": True,
                        "is_clustered": True,
                        "columns": [{"name": "jobID", "db_column_name": "jobID", "xml_col_id": 1, "ordinal": 1, "order": "ASC"}],
                    }
                ],
            },
            {
                "xml_id": 66,
                "name": "mCustomers",
                "physical_name": "mCustomers",
                "data_source": "MyFlo",
                "folder_name": "Core",
                "object_type": "T",
                "comment": "",
                "position_index": 1,
                "columns": [
                    {
                        "xml_col_id": 1,
                        "ordinal": 1,
                        "name": "cusID",
                        "db_column_name": "cusID",
                        "data_type": "NUMERIC",
                        "picture": "8",
                        "size_len": 4,
                        "decimals": 0,
                        "nullable": False,
                        "default_value": "0",
                    },
                    {
                        "xml_col_id": 2,
                        "ordinal": 2,
                        "name": "cusName",
                        "db_column_name": "cusName",
                        "data_type": "ALPHA",
                        "picture": "60",
                        "size_len": 60,
                        "decimals": 0,
                        "nullable": True,
                        "default_value": "",
                    },
                ],
                "indexes": [
                    {
                        "xml_index_id": 1,
                        "name": "mCustomers_xml_only",
                        "physical_name": "mCustomers_xml_only",
                        "is_primary": True,
                        "is_position_index": True,
                        "is_unique": True,
                        "is_clustered": True,
                        "columns": [{"name": "cusID", "db_column_name": "cusID", "xml_col_id": 1, "ordinal": 1, "order": "ASC"}],
                    }
                ],
            },
        ],
        "programs": [
            {
                "program_id": 3380,
                "name": "InvoiceReports",
                "public_name": "InvoiceReports",
                "folder_name": "Billing",
                "filename": "Prg_3380.xml",
                "task_type": "B",
                "last_modified": "01/05/2026 10:00:00",
                "is_unused": False,
                "is_orphan": False,
            },
            {
                "program_id": 100,
                "name": "Job Details",
                "public_name": "",
                "folder_name": "Core",
                "filename": "Prg_100.xml",
                "task_type": "O",
                "last_modified": "02/05/2026 09:00:00",
                "is_unused": False,
                "is_orphan": False,
            },
        ],
        "links": [
            {
                "from_table_xml_id": 131,
                "from_table": "dJobs",
                "from_col_xml_id": 22,
                "from_column": "jobCustomerID",
                "to_table_xml_id": 66,
                "to_table": "mCustomers",
                "to_col_xml_id": 1,
                "to_column": "cusID",
                "via_kinds": ["locate"],
                "link_modes": ["R"],
                "exact_count": 1,
                "range_count": 0,
                "program_count": 1,
                "occurrence_count": 1,
                "is_target_pk": True,
                "confidence": "high",
                "usages": [
                    {
                        "program_id": 3380,
                        "program_name": "InvoiceReports",
                        "program_file": "Prg_3380.xml",
                        "program_folder": "Billing",
                        "task_path": "InvoiceReports > Print Header",
                        "via": "locate",
                        "link_mode": "R",
                        "match_kind": "exact",
                        "resolution": "direct",
                        "expression_snippet": "{0,22}",
                        "is_unused": False,
                    }
                ],
            }
        ],
        "table_usages": [
            {
                "table_xml_id": 131,
                "table_name": "dJobs",
                "program_id": 3380,
                "program_name": "InvoiceReports",
                "program_file": "Prg_3380.xml",
                "program_folder": "Billing",
                "task_path": "InvoiceReports > Print Header",
                "usage_kind": "main",
                "access_mode": "R",
                "initial_mode": "E",
                "is_unused": False,
            },
            {
                "table_xml_id": 66,
                "table_name": "mCustomers",
                "program_id": 3380,
                "program_name": "InvoiceReports",
                "program_file": "Prg_3380.xml",
                "program_folder": "Billing",
                "task_path": "InvoiceReports > Print Header",
                "usage_kind": "link_query",
                "access_mode": "R",
                "initial_mode": "E",
                "is_unused": False,
            },
        ],
        # Gene - Dec 19, 2026: Sample program-to-program call link
        "program_calls": [
            {
                "from_program_id": 100,
                "from_program_name": "Job Details",
                "from_program_file": "Prg_100.xml",
                "from_program_folder": "Core",
                "to_program_id": 3380,
                "to_program_name": "InvoiceReports",
                "to_program_file": "Prg_3380.xml",
                "to_program_folder": "Billing",
                "task_path": "Job Details > Print Invoice",
                "call_kind": "call_prog",
                "arg_count": 2,
                "is_unused": False,
            }
        ],
    }


def test_schema_map_rbac_defaults_and_non_destructive_backfill(isolated_env):
    from app.init_db import initialize_database

    client, data_dir = isolated_env
    _login_super_admin(client)

    levels = {lvl["slug"]: lvl for lvl in client.get("/api/v1/access-levels").json()["items"]}
    for slug in ("super_admin", "admin", "developer"):
        assert levels[slug]["menus"].get("schema_map") is True
        assert levels[slug]["permissions"].get("schema_map.scan") is True
    for slug in ("editor", "support"):
        assert levels[slug]["menus"].get("schema_map") is False
        assert levels[slug]["permissions"].get("schema_map.scan") is False

    # Missing key is backfilled onto developer
    with sqlite3.connect(data_dir / "myflo_help.db") as conn:
        menus = json.loads(conn.execute("SELECT menus_json FROM access_levels WHERE slug = 'developer'").fetchone()[0])
        perms = json.loads(conn.execute("SELECT permissions_json FROM access_levels WHERE slug = 'developer'").fetchone()[0])
        menus.pop("schema_map", None)
        perms.pop("schema_map.scan", None)
        conn.execute(
            "UPDATE access_levels SET menus_json = ?, permissions_json = ? WHERE slug = 'developer'",
            (json.dumps(menus), json.dumps(perms)),
        )
        conn.commit()
    initialize_database(seed_welcome=False)
    refreshed = {lvl["slug"]: lvl for lvl in client.get("/api/v1/access-levels").json()["items"]}
    assert refreshed["developer"]["menus"].get("schema_map") is True
    assert refreshed["developer"]["permissions"].get("schema_map.scan") is True

    # Explicit False override is preserved
    with sqlite3.connect(data_dir / "myflo_help.db") as conn:
        menus = json.loads(conn.execute("SELECT menus_json FROM access_levels WHERE slug = 'developer'").fetchone()[0])
        menus["schema_map"] = False
        conn.execute("UPDATE access_levels SET menus_json = ? WHERE slug = 'developer'", (json.dumps(menus),))
        conn.commit()
    initialize_database(seed_welcome=False)
    preserved = {lvl["slug"]: lvl for lvl in client.get("/api/v1/access-levels").json()["items"]}
    assert preserved["developer"]["menus"].get("schema_map") is False


def test_schema_map_import_sql_merge_and_query_endpoints(isolated_env):
    from app.database import db_session
    from app.services.schema_sql_sync import merge_sql_metadata_into_scan

    client, _ = isolated_env
    _login_super_admin(client)

    raw = json.dumps(_sample_snapshot()).encode("utf-8")
    imp = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("snap.json", io.BytesIO(raw), "application/json")},
    )
    assert imp.status_code == 200, imp.text
    scan_id = imp.json()["scan"]["id"]

    # Merge synthetic SQL Server metadata (matched idx, sql_only idx, xml_only idx, sql FK)
    sql_meta = {
        "server": "localhost",
        "database": "myFLODemo",
        "synced_at": "2026-12-19T06:00:00Z",
        "tables": [
            {"schema": "dbo", "name": "dJobs", "row_count": 1234},
            {"schema": "dbo", "name": "mCustomers", "row_count": 50},
            {"schema": "dbo", "name": "dSqlExtra", "row_count": 5},
        ],
        "columns": [
            {"schema": "dbo", "table": "dJobs", "ordinal": 1, "name": "jobID", "sql_data_type": "int", "nullable": False},
            {"schema": "dbo", "table": "dJobs", "ordinal": 2, "name": "jobCustomerID", "sql_data_type": "int", "nullable": False},
            {"schema": "dbo", "table": "dSqlExtra", "ordinal": 1, "name": "extraID", "sql_data_type": "int", "nullable": False},
        ],
        "indexes": [
            {
                "schema": "dbo",
                "table": "dJobs",
                "name": "dJobsidx",
                "index_type": "CLUSTERED",
                "is_primary": True,
                "is_unique": True,
                "is_unique_constraint": False,
                "is_clustered": True,
                "columns": [{"name": "jobID", "db_column_name": "jobID", "ordinal": 1, "order": "ASC"}],
                "included_columns": [],
                "filter_definition": "",
            },
            {
                "schema": "dbo",
                "table": "dJobs",
                "name": "IX_dJobs_Customer",
                "index_type": "NONCLUSTERED",
                "is_primary": False,
                "is_unique": False,
                "is_unique_constraint": False,
                "is_clustered": False,
                "columns": [{"name": "jobCustomerID", "db_column_name": "jobCustomerID", "ordinal": 1, "order": "ASC"}],
                "included_columns": ["jobID"],
                "filter_definition": "",
            },
        ],
        "foreign_keys": [
            {
                "name": "FK_dJobs_mCustomers",
                "from_schema": "dbo",
                "from_table": "dJobs",
                "from_column": "jobCustomerID",
                "to_schema": "dbo",
                "to_table": "mCustomers",
                "to_column": "cusID",
            }
        ],
    }
    with db_session() as conn:
        merge_sql_metadata_into_scan(conn, scan_id, sql_meta)

    summary = client.get("/api/v1/schema-map/summary").json()
    assert summary["scan"]["tables_count"] == 3
    assert summary["scan"]["sql_fk_count"] == 1
    assert summary["scan"]["sql_indexes_count"] == 2
    assert summary["scan"]["program_calls_count"] == 1
    assert len(summary["facets"]["program_folders"]) >= 1

    # Column-name search finds dJobs
    tbls = client.get("/api/v1/schema-map/tables?q=jobCustomerID").json()
    assert tbls["total"] == 1
    djobs_id = tbls["items"][0]["id"]
    assert tbls["items"][0]["in_sql"] is True
    # Gene - Dec 19, 2026: Verify connected_tables and top_programs preview pills on /tables
    peers = tbls["items"][0]["connected_tables"]
    assert len(peers) == 1
    assert peers[0]["table_name"] == "mCustomers"
    assert peers[0]["direction"] == "out"
    assert len(tbls["items"][0]["top_programs"]) == 1
    assert tbls["items"][0]["top_programs"][0]["program_id"] == 3380

    detail = client.get(f"/api/v1/schema-map/tables/{djobs_id}").json()
    idx_sources = {i["name"]: i["source"] for i in detail["indexes"]}
    assert idx_sources["dJobsidx"] == "both"
    assert idx_sources["IX_dJobs_Customer"] == "sql_only"
    assert detail["outgoing_links"][0]["link_origin"] == "both"
    assert detail["outgoing_links"][0]["fk_name"] == "FK_dJobs_mCustomers"

    graph = client.get(f"/api/v1/schema-map/tables/{djobs_id}/graph").json()
    assert len(graph["nodes"]) == 2
    assert "erDiagram" in graph["mermaid"]
    assert len(graph["linked_programs"]) == 1
    assert graph["linked_programs"][0]["program_id"] == 3380

    links = client.get("/api/v1/schema-map/links?program=InvoiceReports").json()
    assert links["total"] == 1
    link_id = links["items"][0]["id"]
    usages = client.get(f"/api/v1/schema-map/links/{link_id}/usages").json()
    assert usages["total"] == 1
    assert usages["items"][0]["program_file"] == "Prg_3380.xml"

    # Programs filtering by table name, folder, calls, write_only, and sort
    # Gene - Dec 21, 2026: verify default sort is ascending program_id and sort=tables still ranks by table_count
    default_progs = client.get("/api/v1/schema-map/programs").json()
    assert [p["program_id"] for p in default_progs["items"]] == [100, 3380]
    tables_sorted_progs = client.get("/api/v1/schema-map/programs?sort=tables").json()
    assert [p["program_id"] for p in tables_sorted_progs["items"]] == [3380, 100]

    progs = client.get("/api/v1/schema-map/programs?q=Invoice").json()
    assert progs["total"] == 1
    assert progs["items"][0]["incoming_call_count"] == 1
    assert progs["items"][0]["connected_tables"][0]["table_name"] == "dJobs"
    assert progs["items"][0]["connected_programs"][0]["direction"] == "in"
    assert progs["items"][0]["connected_programs"][0]["program_id"] == 100

    progs_by_tbl = client.get("/api/v1/schema-map/programs?q=mCustomers").json()
    assert progs_by_tbl["total"] == 1
    assert progs_by_tbl["items"][0]["program_id"] == 3380
    assert client.get("/api/v1/schema-map/programs?folder=Billing&has_calls=yes&sort=calls").json()["total"] == 1
    assert client.get("/api/v1/schema-map/programs?write_only=yes").json()["total"] == 0

    pdetail = client.get("/api/v1/schema-map/programs/3380").json()
    assert len(pdetail["tables"]) == 2
    assert len(pdetail["table_summary"]) == 2
    assert len(pdetail["links"]) == 1
    assert len(pdetail["incoming_calls"]) == 1
    assert pdetail["incoming_calls"][0]["program_id"] == 100
    assert len(pdetail["outgoing_calls"]) == 0

    pdetail_caller = client.get("/api/v1/schema-map/programs/100").json()
    assert len(pdetail_caller["outgoing_calls"]) == 1
    assert pdetail_caller["outgoing_calls"][0]["program_id"] == 3380

    # Program graph scopes (all, tables, programs) and Mermaid flowchart
    pg_all = client.get("/api/v1/schema-map/programs/3380/graph?scope=all").json()
    assert "flowchart LR" in pg_all["mermaid"]
    assert pg_all["totals"]["tables"] == 2
    assert pg_all["totals"]["callers"] == 1
    assert any(n["kind"] == "table" for n in pg_all["nodes"])
    assert any(n["role"] == "caller" for n in pg_all["nodes"])

    pg_tbl = client.get("/api/v1/schema-map/programs/3380/graph?scope=tables").json()
    assert all(n["kind"] == "table" or n["role"] == "center" for n in pg_tbl["nodes"])

    pg_prg = client.get("/api/v1/schema-map/programs/3380/graph?scope=programs").json()
    assert all(n["kind"] == "program" for n in pg_prg["nodes"])

    # Export JSON roundtrip includes program_calls
    exp = client.get("/api/v1/schema-map/export-json")
    assert exp.status_code == 200
    assert len(exp.json()["tables"]) == 3
    assert len(exp.json()["program_calls"]) == 1


# def test_schema_map_permission_and_vercel_guard(isolated_env, monkeypatch):
# Gene - Dec, 22, 2026: replace Vercel guard check with production scan-root guard check
def test_schema_map_permission_and_production_guard(isolated_env, monkeypatch):
    from app.config import get_settings

    client, _ = isolated_env
    _login_super_admin(client)

    # Create a support user (no schema_map menu or scan perm)
    res_user = client.post(
        "/api/v1/users",
        json={
            "email": "support-schema@test.local",
            "full_name": "Support User",
            "password": "SupportPass123!",
            "role": "support",
        },
    )
    assert res_user.status_code in (200, 201), res_user.text

    client.post("/api/v1/auth/logout")
    _login(client, "support-schema@test.local", "SupportPass123!")
    assert client.get("/api/v1/schema-map/summary").status_code == 403
    assert client.post("/api/v1/schema-map/scan", json={"source_dir": r"C:\Fake"}).status_code == 403

    # Log back in as super admin and confirm production without a configured scan root blocks /scan while /import-json still works
    client.post("/api/v1/auth/logout")
    _login_super_admin(client)
    # monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("MYFLO_APP_ENV", "production")
    monkeypatch.setenv("MYFLO_SCHEMA_SCAN_ROOT", "")
    monkeypatch.setenv("MYFLO_UNIPAAS_SOURCE_DIR", "")
    monkeypatch.setenv("MYFLO_IMPORT_SCAN_ROOT", "")
    get_settings.cache_clear()
    try:
        scan_resp = client.post("/api/v1/schema-map/scan", json={"source_dir": r"C:\Fake"})
        # assert scan_resp.status_code == 400
        assert scan_resp.status_code == 403
        raw = json.dumps(_sample_snapshot()).encode("utf-8")
        imp_resp = client.post(
            "/api/v1/schema-map/import-json",
            files={"file": ("snap.json", io.BytesIO(raw), "application/json")},
        )
        assert imp_resp.status_code == 200
    finally:
        # monkeypatch.delenv("VERCEL", raising=False)
        monkeypatch.delenv("MYFLO_APP_ENV", raising=False)
        monkeypatch.delenv("MYFLO_SCHEMA_SCAN_ROOT", raising=False)
        monkeypatch.delenv("MYFLO_UNIPAAS_SOURCE_DIR", raising=False)
        monkeypatch.delenv("MYFLO_IMPORT_SCAN_ROOT", raising=False)
        get_settings.cache_clear()


# Gene - Dec 19, 2026: Saved scan folders CRUD, browse, allowlist enforcement, and 1-click scan
def test_schema_map_saved_folders_browse_and_allowlist(isolated_env, monkeypatch, tmp_path):
    from app.config import get_settings
    from app.routers import schema_map as sm_router

    client, _ = isolated_env
    _login_super_admin(client)

    allowed_root = tmp_path / "allowed"
    src_a = allowed_root / "myflo_src"
    src_b = allowed_root / "other_src"
    outside = tmp_path / "outside"
    for d in (src_a, src_b, outside):
        d.mkdir(parents=True)
    (src_a / "DataSources.xml").write_text("<Application/>", encoding="utf-8")

    # Create first folder (auto-becomes default) and second folder
    r1 = client.post(
        "/api/v1/schema-map/folders",
        json={"name": "Source A", "source_dir": str(src_a), "sync_sql": False},
    )
    assert r1.status_code == 200, r1.text
    f1 = r1.json()["folder"]
    assert f1["is_default"] is True
    assert f1["path_exists"] is True
    assert f1["has_datasources_xml"] is True

    r2 = client.post(
        "/api/v1/schema-map/folders",
        json={"name": "Source B", "source_dir": str(src_b), "sync_sql": False, "is_default": False},
    )
    assert r2.status_code == 200, r2.text
    f2 = r2.json()["folder"]
    assert f2["is_default"] is False
    assert f2["has_datasources_xml"] is False

    # Update second folder
    u2 = client.put(
        f"/api/v1/schema-map/folders/{f2['id']}",
        json={"name": "Source B Renamed", "source_dir": str(src_b), "sync_sql": False, "is_default": False},
    )
    assert u2.status_code == 200
    assert u2.json()["folder"]["name"] == "Source B Renamed"

    # Browse returns subfolders and detects DataSources.xml
    br = client.get("/api/v1/schema-map/folders/browse", params={"path": str(allowed_root)})
    assert br.status_code == 200, br.text
    entries = {e["name"]: e for e in br.json()["entries"]}
    assert entries["myflo_src"]["has_datasources_xml"] is True
    assert entries["other_src"]["has_datasources_xml"] is False

    # 1-click scan on saved folder updates scan counts and folder metadata
    monkeypatch.setattr(sm_router, "run_rust_scanner", lambda **kwargs: _sample_snapshot())
    scan_res = client.post(f"/api/v1/schema-map/folders/{f1['id']}/scan", json={})
    assert scan_res.status_code == 200, scan_res.text
    assert scan_res.json()["folder"]["last_tables_count"] == 2
    assert scan_res.json()["folder"]["last_programs_count"] == 2
    assert scan_res.json()["folder"]["last_links_count"] == 1
    assert scan_res.json()["scan"]["program_calls_count"] == 1

    # Production allowlist enforcement via MYFLO_SCHEMA_SCAN_ROOT
    monkeypatch.setenv("MYFLO_APP_ENV", "production")
    monkeypatch.setenv("MYFLO_SCHEMA_SCAN_ROOT", str(allowed_root))
    get_settings.cache_clear()
    try:
        assert client.get("/api/v1/schema-map/folders/browse", params={"path": str(outside)}).status_code == 403
        assert (
            client.post(
                "/api/v1/schema-map/folders",
                json={"name": "Bad", "source_dir": str(outside), "sync_sql": False},
            ).status_code
            == 403
        )
        assert client.get("/api/v1/schema-map/folders/browse", params={"path": str(allowed_root)}).status_code == 200
    finally:
        monkeypatch.delenv("MYFLO_APP_ENV", raising=False)
        monkeypatch.delenv("MYFLO_SCHEMA_SCAN_ROOT", raising=False)
        get_settings.cache_clear()

    # Deleting default folder promotes the remaining folder to default
    del_res = client.delete(f"/api/v1/schema-map/folders/{f1['id']}")
    assert del_res.status_code == 200
    remaining = client.get("/api/v1/schema-map/folders").json()["items"]
    assert len(remaining) == 1
    assert remaining[0]["id"] == f2["id"]
    assert remaining[0]["is_default"] is True


# Gene - Dec, 19, 2026: verify program SQL endpoints, caller bindings, export round-trip, and old snapshot compat
def test_schema_map_program_sql_and_caller_bindings(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)

    snap = _sample_snapshot()
    snap["program_calls"][0]["arg_bindings"] = [
        {
            "arg_index": 1,
            "param_name": "p_JobID",
            "param_type": "DECIMAL(10,0)",
            "caller_expr": "[dJobs].[jobID]",
            "source_table": "dJobs",
            "source_column": "jobID",
        }
    ]
    snap["program_tasks"] = [
        {
            "program_id": 3380,
            "task_isn": 1,
            "level": 0,
            "sort_order": 0,
            "hierarchy_path": "",
            "task_path": "InvoiceReports",
            "description": "InvoiceReports",
            "main_table": "dJobs",
            "data_source": "MyFlo",
            "initial_mode": "E",
            "task_kind": "select",
            "has_data_source": True,
            "is_direct_sql": False,
            "is_unused": False,
            "sql_text": "SELECT [dJobs].[jobID] FROM [dJobs] WHERE [dJobs].[jobID] = @p_JobID;",
            "params": [
                {
                    "name": "p_JobID",
                    "sql_type": "DECIMAL(10,0)",
                    "is_parameter": True,
                    "source_note": "",
                    "ordinal": 1,
                }
            ],
            "direct_sql_args": [],
        },
        {
            "program_id": 3380,
            "task_isn": 2,
            "level": 1,
            "sort_order": 1,
            "hierarchy_path": "1",
            "task_path": "InvoiceReports > Print Header",
            "description": "Print Header",
            "main_table": "mCustomers",
            "data_source": "MyFlo",
            "initial_mode": "E",
            "task_kind": "direct_sql",
            "has_data_source": True,
            "is_direct_sql": True,
            "is_unused": False,
            "sql_text": "SELECT cusName FROM mCustomers WHERE cusID = :1",
            "params": [
                {
                    "name": "parent_custID",
                    "sql_type": "DECIMAL(8,0)",
                    "is_parameter": False,
                    "source_note": "from enclosing task",
                    "ordinal": 0,
                }
            ],
            "direct_sql_args": [{"index": 1, "expression": "@parent_custID"}],
        },
    ]

    raw = json.dumps(snap).encode("utf-8")
    imp = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("sql_snap.json", io.BytesIO(raw), "application/json")},
    )
    assert imp.status_code == 200, imp.text

    # Filter programs by has_sql=yes
    has_sql_yes = client.get("/api/v1/schema-map/programs", params={"has_sql": "yes"}).json()
    assert has_sql_yes["total"] == 1
    assert has_sql_yes["items"][0]["program_id"] == 3380
    assert has_sql_yes["items"][0]["sql_task_count"] == 2

    has_sql_no = client.get("/api/v1/schema-map/programs", params={"has_sql": "no"}).json()
    assert has_sql_no["total"] == 1
    assert has_sql_no["items"][0]["program_id"] == 100

    # Gene - Dec 21, 2026: verify sort=sql and '#ID' search syntax
    sorted_sql = client.get("/api/v1/schema-map/programs", params={"sort": "sql"}).json()
    assert sorted_sql["items"][0]["program_id"] == 3380
    hash_search = client.get("/api/v1/schema-map/programs", params={"q": "#3380"}).json()
    assert hash_search["total"] == 1
    assert hash_search["items"][0]["program_id"] == 3380

    # Detail includes sql_summary and caller/callee arg_bindings
    detail = client.get("/api/v1/schema-map/programs/3380").json()
    assert detail["program"]["sql_task_count"] == 2
    assert detail["sql_summary"] == {"total_tasks": 2, "sql_tasks": 2, "direct_sql_tasks": 1}
    assert detail["incoming_calls"][0]["arg_bindings"][0]["param_name"] == "p_JobID"

    # Dedicated SQL endpoint returns tasks, callers, and callees
    sql_resp = client.get("/api/v1/schema-map/programs/3380/sql")
    assert sql_resp.status_code == 200, sql_resp.text
    sql_data = sql_resp.json()
    assert len(sql_data["tasks"]) == 2
    assert sql_data["tasks"][0]["task_kind"] == "select"
    assert sql_data["tasks"][1]["is_direct_sql"] is True
    assert sql_data["tasks"][1]["direct_sql_args"][0]["expression"] == "@parent_custID"
    assert len(sql_data["callers"]) == 1
    assert sql_data["callers"][0]["program_id"] == 100
    assert sql_data["callers"][0]["arg_bindings"][0]["caller_expr"] == "[dJobs].[jobID]"
    # Gene - Dec 21, 2026: table_ids maps referenced main/source tables to integer IDs
    assert "djobs" in sql_data["table_ids"]
    assert isinstance(sql_data["table_ids"]["djobs"], int)
    assert "mcustomers" in sql_data["table_ids"]
    assert isinstance(sql_data["table_ids"]["mcustomers"], int)

    caller_sql = client.get("/api/v1/schema-map/programs/100/sql").json()
    assert len(caller_sql["callees"]) == 1
    assert caller_sql["callees"][0]["program_id"] == 3380
    assert caller_sql["callees"][0]["sql_task_count"] == 2
    assert caller_sql["callees"][0]["arg_bindings"][0]["param_name"] == "p_JobID"

    # Export JSON round-trip preserves program_tasks and arg_bindings
    exported = client.get("/api/v1/schema-map/export-json")
    assert exported.status_code == 200
    exp_json = exported.json()
    assert exp_json["stats"]["sql_tasks_total"] == 2
    assert len(exp_json["program_tasks"]) == 2
    assert exp_json["program_calls"][0]["arg_bindings"][0]["param_name"] == "p_JobID"

    # Older snapshots without program_tasks or arg_bindings still import ok
    old_snap = _sample_snapshot()
    old_imp = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("old_snap.json", io.BytesIO(json.dumps(old_snap).encode("utf-8")), "application/json")},
    )
    assert old_imp.status_code == 200, old_imp.text
    old_sql = client.get("/api/v1/schema-map/programs/3380/sql").json()
    assert old_sql["tasks"] == []
    assert old_sql["callers"][0]["arg_bindings"] == []


# Gene - Dec, 19, 2026: ensure init_schema adds SQL columns and table on legacy SQLite DBs
def test_schema_map_legacy_db_sql_migration(tmp_path):
    from app.database import init_schema

    db_path = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE schema_scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_dir TEXT NOT NULL DEFAULT '',
            program_calls_count INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE schema_programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_id INTEGER NOT NULL,
            program_id INTEGER NOT NULL,
            name TEXT NOT NULL
        );
        CREATE TABLE schema_program_calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_id INTEGER NOT NULL,
            from_program_id INTEGER NOT NULL,
            to_program_id INTEGER NOT NULL
        );
        """
    )
    init_schema(conn)
    scan_cols = {r["name"] for r in conn.execute("PRAGMA table_info(schema_scans)").fetchall()}
    prog_cols = {r["name"] for r in conn.execute("PRAGMA table_info(schema_programs)").fetchall()}
    call_cols = {r["name"] for r in conn.execute("PRAGMA table_info(schema_program_calls)").fetchall()}
    tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    conn.close()

    assert "sql_tasks_count" in scan_cols
    assert "sql_task_count" in prog_cols
    assert "arg_bindings_json" in call_cols
    assert "schema_program_tasks" in tables


# Gene - Dec, 19, 2026: end-to-end Rust binary scan -> SQLite ingest check for SQL and caller bindings
def test_rust_scanner_end_to_end_sql_and_bindings(isolated_env, tmp_path):
    import pytest
    from app.config import get_settings
    from app.database import db_session
    from app.services.schema_scanner import ingest_scanner_payload, run_rust_scanner

    if not get_settings().schema_scanner_path.is_file():
        pytest.skip("Rust scanner release binary not built")

    src = tmp_path / "mini_unipaas"
    src.mkdir()

    (src / "Models.xml").write_text(
        """<Application><ModelsRepository><Models>
          <Model id="1" name="JobIdModel">
            <PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="10"/></PropertyList>
          </Model>
        </Models></ModelsRepository></Application>""",
        encoding="utf-8",
    )
    (src / "DataSources.xml").write_text(
        """<Application><DataSourceRepository><DataObjects>
          <DataObject id="7" name="dJobs" PhysicalName="dJobs" data_source="MyFlo">
            <Columns>
              <Column id="1" name="jobID"><PropertyList model="FIELD"><Model comp="-1" obj="1"/><DbColumnName val="jobID"/></PropertyList></Column>
              <Column id="4" name="jobCompany"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="6"/><DbColumnName val="jobCompany"/></PropertyList></Column>
              <Column id="9" name="jobStatus"><PropertyList model="FIELD"><Model attr_obj="FIELD_ALPHA"/><Picture valUnicode="20"/><DbColumnName val="jobStatus"/></PropertyList></Column>
            </Columns>
            <Indexes>
              <Index id="1" name="jobsPk"><Mode val="S"/><Primary val="Y"/><Segments><Segment><Column val="1"/><Order val="A"/></Segment></Segments></Index>
            </Indexes>
          </DataObject>
          <DataObject id="9" name="dCustomers" PhysicalName="dCustomers" data_source="MyFlo">
            <Columns>
              <Column id="1" name="custID"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="10"/><DbColumnName val="custID"/></PropertyList></Column>
              <Column id="2" name="custCode"><PropertyList model="FIELD"><Model attr_obj="FIELD_ALPHA"/><Picture valUnicode="20"/><DbColumnName val="custCode"/></PropertyList></Column>
              <Column id="3" name="custName"><PropertyList model="FIELD"><Model attr_obj="FIELD_ALPHA"/><Picture valUnicode="50"/><DbColumnName val="custName"/></PropertyList></Column>
            </Columns>
            <Indexes>
              <Index id="1" name="custPk"><Mode val="S"/><Primary val="Y"/><Segments><Segment><Column val="1"/><Order val="A"/></Segment></Segments></Index>
              <Index id="2" name="custByCode"><Mode val="N"/><Segments><Segment><Column val="2"/><Order val="D"/></Segment></Segments></Index>
            </Indexes>
          </DataObject>
        </DataObjects></DataSourceRepository></Application>""",
        encoding="utf-8",
    )
    (src / "ProgramHeaders.xml").write_text(
        """<Application><ProgramsRepositoryHeaders>
          <Header id="1" Description="Main Program"><TaskType val="O"/></Header>
          <Header id="10" Description="Job Caller"><TaskType val="B"/></Header>
          <Header id="20" Description="Job Lookup"><TaskType val="B"/></Header>
        </ProgramsRepositoryHeaders></Application>""",
        encoding="utf-8",
    )
    (src / "Progs.xml").write_text(
        """<Application><ProgramsRepositoryOutLine>
          <Program id="1"/>
          <Program id="10"/>
          <Program id="20"/>
        </ProgramsRepositoryOutLine></Application>""",
        encoding="utf-8",
    )
    (src / "Prg_1.xml").write_text(
        """<Application><ProgramsRepository><Programs>
          <Task MainProgram="Y">
            <Header Description="Main Program" ISN_2="1"/>
            <Resource><Columns>
              <Column id="1" name="g_Company"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="6"/></PropertyList></Column>
            </Columns></Resource>
            <TaskLogic><LogicUnit><Level val="R"/><Type val="M"/><LogicLines>
              <LogicLine><DATAVIEW_SRC Type="M"/></LogicLine>
              <LogicLine><Select FieldID="1"><Column val="1"/><Type val="V"/></Select></LogicLine>
            </LogicLines></LogicUnit></TaskLogic>
          </Task>
        </Programs></ProgramsRepository></Application>""",
        encoding="utf-8",
    )
    (src / "Prg_10.xml").write_text(
        """<Application><ProgramsRepository><Programs>
          <Task>
            <Header Description="Job Caller" id="10" ISN_2="1"/>
            <Information><DB comp="-1" obj="7"/><InitialMode val="E"/></Information>
            <TaskLogic>
              <LogicUnit><Level val="R"/><Type val="M"/><LogicLines>
                <LogicLine><DATAVIEW_SRC Type="M"/></LogicLine>
                <LogicLine><Select FieldID="1"><Column val="1"/><Type val="R"/></Select></LogicLine>
              </LogicLines></LogicUnit>
              <LogicUnit><Level val="R"/><Type val="S"/><LogicLines>
                <LogicLine>
                  <CallTask>
                    <OperationType val="P"/>
                    <TaskID comp="-1" obj="20"/>
                    <Arguments><Argument><Variable val="1"/></Argument></Arguments>
                    <Condition val="Y"/>
                  </CallTask>
                </LogicLine>
              </LogicLines></LogicUnit>
            </TaskLogic>
          </Task>
        </Programs></ProgramsRepository></Application>""",
        encoding="utf-8",
    )
    (src / "Prg_20.xml").write_text(
        """<Application><ProgramsRepository><Programs>
          <Task>
            <Header Description="Job Lookup" id="20" ISN_2="1"/>
            <Information><DB comp="-1" obj="7"/><InitialMode val="E"/></Information>
            <Resource><Columns>
              <Column id="1" name="p_JobID"><PropertyList model="FIELD"><Model comp="-1" obj="1"/></PropertyList></Column>
            </Columns></Resource>
            <TaskLogic><LogicUnit><Level val="R"/><Type val="M"/><LogicLines>
              <LogicLine><DATAVIEW_SRC Type="M"/></LogicLine>
              <LogicLine><Select FieldID="1"><Column val="1"/><Type val="V"/><IsParameter val="Y"/></Select></LogicLine>
              <LogicLine><Select FieldID="2"><Column val="1"/><Type val="R"/><Locate MIN="1" MAX="1"/></Select></LogicLine>
              <LogicLine><Select FieldID="3"><Column val="4"/><Type val="R"/><Range MIN="2" MAX="2"/></Select></LogicLine>
              <LogicLine><Select FieldID="4"><Column val="9"/><Type val="R"/></Select></LogicLine>
              <LogicLine><LNK Mode="R" Key="2"><DB comp="-1" obj="9"/></LNK></LogicLine>
              <LogicLine><Select FieldID="5"><Column val="2"/><Type val="R"/><Locate MIN="3" MAX="3"/></Select></LogicLine>
              <LogicLine><Select FieldID="6"><Column val="3"/><Type val="R"/></Select></LogicLine>
              <LogicLine><END_LINK/></LogicLine>
            </LogicLines></LogicUnit></TaskLogic>
            <Expressions>
              <Expression id="1"><ExpSyntax val="{0,1}"/></Expression>
              <Expression id="2"><ExpSyntax val="{32768,1}"/></Expression>
              <Expression id="3"><ExpSyntax val="Trim({0,4})"/></Expression>
            </Expressions>
            <Task>
              <Header Description="Child Direct SQL" ISN_2="2"><SQL val="Y"/></Header>
              <SQL_FORM DB="MyFlo" RESTAB="MyFlo">
                <SQL_STMT_U val="SELECT custID FROM dCustomers WHERE custID = :1"/>
                <INARG><Arguments><Argument><id val="1"/><Exp val="1"/></Argument></Arguments></INARG>
              </SQL_FORM>
              <Expressions><Expression id="1"><ExpSyntax val="{1,2}"/></Expression></Expressions>
            </Task>
            <Task>
              <Header Description="OldBackupNU" ISN_2="3"/>
              <Information><DB comp="-1" obj="9"/></Information>
            </Task>
          </Task>
        </Programs></ProgramsRepository></Application>""",
        encoding="utf-8",
    )

    payload = run_rust_scanner(str(src))
    client, _ = isolated_env
    _login_super_admin(client)

    with db_session() as conn:
        ingest_scanner_payload(conn, payload)

    sql_data = client.get("/api/v1/schema-map/programs/20/sql").json()
    assert len(sql_data["tasks"]) == 2  # NU backup subtask skipped
    root_task = sql_data["tasks"][0]
    child_task = sql_data["tasks"][1]
    assert "OUTER APPLY" in root_task["sql_text"]
    assert "@g_Company" in root_task["sql_text"]
    assert child_task["is_direct_sql"] is True
    assert "SELECT custID FROM dCustomers" in child_task["sql_text"]
    assert len(sql_data["callers"]) == 1
    assert sql_data["callers"][0]["program_id"] == 10
    binding = sql_data["callers"][0]["arg_bindings"][0]
    assert binding["param_name"] == "p_JobID"
    assert binding["caller_expr"] == "[dJobs].[jobID]"
    assert binding["source_table"] == "dJobs"
    assert binding["source_column"] == "jobID"


# Gene - Dec, 22, 2026: make sure offset pages stay unique when rows tie on sort columns
def test_schema_map_pagination_stability_with_ties(isolated_env):
    from app.database import db_session
    from app.services.schema_scanner import ingest_scanner_payload

    tables = [
        {
            "xml_id": i,
            "name": "SameTable" if i <= 8 else f"Table_{i:02d}",
            "physical_name": f"tbl_{i:02d}",
            "data_source": "MyFlo",
            "folder_name": "Core",
            "object_type": "T",
            "comment": "",
            "position_index": 1,
            "columns": [],
            "indexes": [],
        }
        for i in range(1, 16)
    ]
    programs = [
        {
            "program_id": i,
            "name": "SameProgram" if i <= 8 else f"Program_{i:02d}",
            "public_name": "",
            "folder_name": "Core",
            "filename": f"Prg_{i}.xml",
            "task_type": "O",
            "last_modified": "01/05/2026 10:00:00",
            "is_unused": False,
            "is_orphan": False,
        }
        for i in range(1, 16)
    ]
    payload = {
        "scanner_version": "0.1.0",
        "source_dir": r"C:\Fake\source",
        "include_unused": False,
        "include_orphans": False,
        "duration_ms": 10,
        "stats": {
            "tables_total": len(tables),
            "columns_total": 0,
            "xml_indexes_total": 0,
            "programs_listed": len(programs),
            "programs_scanned": len(programs),
            "programs_skipped_unused": 0,
            "subtasks_skipped_unused": 0,
            "links_total": 0,
            "link_usages_total": 0,
            "table_usages_total": 0,
            "program_calls_total": 0,
        },
        "warnings": [],
        "tables": tables,
        "programs": programs,
        "links": [],
        "table_usages": [],
        "program_calls": [],
    }

    client, _ = isolated_env
    _login_super_admin(client)
    with db_session() as conn:
        ingest_scanner_payload(conn, payload)

    t1 = client.get("/api/v1/schema-map/tables", params={"page": 1, "page_size": 10}).json()
    t2 = client.get("/api/v1/schema-map/tables", params={"page": 2, "page_size": 10}).json()
    assert t1["total"] == 15
    assert t2["total"] == 15
    assert len(t1["items"]) == 10
    assert len(t2["items"]) == 5
    t1_ids = {item["id"] for item in t1["items"]}
    t2_ids = {item["id"] for item in t2["items"]}
    assert t1_ids.isdisjoint(t2_ids)
    assert len(t1_ids | t2_ids) == 15

    for sort_key in ("id", "tables", "sql"):
        p1 = client.get(
            "/api/v1/schema-map/programs",
            params={"sort": sort_key, "page": 1, "page_size": 10},
        ).json()
        p2 = client.get(
            "/api/v1/schema-map/programs",
            params={"sort": sort_key, "page": 2, "page_size": 10},
        ).json()
        assert p1["total"] == 15
        assert p2["total"] == 15
        assert len(p1["items"]) == 10
        assert len(p2["items"]) == 5
        p1_ids = {item["program_id"] for item in p1["items"]}
        p2_ids = {item["program_id"] for item in p2["items"]}
        assert p1_ids.isdisjoint(p2_ids)
        assert len(p1_ids | p2_ids) == 15


# Gene - Dec 22, 2026: Verify column list, detail, graph, fallback, export/import, and legacy DB migration
def test_schema_map_column_focus_endpoints_and_fallback(isolated_env, tmp_path):
    from app.database import init_schema

    client, _ = isolated_env
    _login_super_admin(client)

    # 1. Legacy snapshot without column_usages falls back cleanly to schema_link_usages
    legacy_snap = _sample_snapshot()
    imp_old = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("legacy.json", io.BytesIO(json.dumps(legacy_snap).encode("utf-8")), "application/json")},
    )
    assert imp_old.status_code == 200, imp_old.text

    djobs_id = client.get("/api/v1/schema-map/tables?q=dJobs").json()["items"][0]["id"]
    tbl_cols_old = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns").json()
    assert tbl_cols_old["has_full_column_scan"] is False
    by_name_old = {c["name"]: c for c in tbl_cols_old["items"]}
    assert by_name_old["jobCustomerID"]["outgoing_link_count"] == 1
    assert by_name_old["jobCustomerID"]["program_usage_count"] == 1

    old_cd = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns/{by_name_old['jobCustomerID']['id']}").json()
    assert old_cd["has_full_column_scan"] is False
    assert old_cd["programs_total"] == 1
    assert old_cd["programs"][0]["program_id"] == 3380
    assert "link" in old_cd["programs"][0]["usage_kinds"]

    # 2. Full snapshot with column_usages populates counts, role filters, indexes, and graph
    full_snap = _sample_snapshot()
    full_snap["column_usages"] = [
        {
            "table_xml_id": 131,
            "col_xml_id": 22,
            "col_name": "jobCustomerID",
            "program_id": 3380,
            "usage_kinds": ["expr_ref", "link", "select"],
            "access_mode": "R",
            "task_count": 2,
            "sample_tasks": ["InvoiceReports > Print Header", "InvoiceReports > Totals"],
            "is_unused": False,
        },
        {
            "table_xml_id": 131,
            "col_xml_id": 22,
            "col_name": "jobCustomerID",
            "program_id": 100,
            "usage_kinds": ["select", "update"],
            "access_mode": "W",
            "task_count": 1,
            "sample_tasks": ["Job Details"],
            "is_unused": False,
        },
        {
            "table_xml_id": 131,
            "col_xml_id": 1,
            "col_name": "jobID",
            "program_id": 100,
            "usage_kinds": ["select"],
            "access_mode": "R",
            "task_count": 1,
            "sample_tasks": ["Job Details"],
            "is_unused": False,
        },
    ]
    full_snap["stats"]["column_usages_total"] = 3
    imp_full = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("full.json", io.BytesIO(json.dumps(full_snap).encode("utf-8")), "application/json")},
    )
    assert imp_full.status_code == 200, imp_full.text
    assert imp_full.json()["scan"]["column_usages_count"] == 3

    tbls = client.get("/api/v1/schema-map/tables").json()["items"]
    t_by_name = {t["name"]: t["id"] for t in tbls}
    djobs_id = t_by_name["dJobs"]
    mcus_id = t_by_name["mCustomers"]

    tbl_detail = client.get(f"/api/v1/schema-map/tables/{djobs_id}").json()
    assert tbl_detail["has_full_column_scan"] is True
    assert tbl_detail["outgoing_links"][0]["to_column_id"] is not None
    assert tbl_detail["outgoing_links"][0]["from_column_id"] is not None

    col_list = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns").json()
    assert col_list["has_full_column_scan"] is True
    cols_map = {c["name"]: c for c in col_list["items"]}
    jcid = cols_map["jobCustomerID"]["id"]
    jid = cols_map["jobID"]["id"]
    assert cols_map["jobCustomerID"]["outgoing_link_count"] == 1
    assert cols_map["jobCustomerID"]["program_usage_count"] == 2
    assert cols_map["jobCustomerID"]["write_program_count"] == 1
    assert cols_map["jobID"]["program_usage_count"] == 1
    assert cols_map["jobID"]["write_program_count"] == 0

    cd_all = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns/{jcid}").json()
    assert cd_all["has_full_column_scan"] is True
    assert cd_all["role_counts"]["all"] == 2
    assert cd_all["role_counts"]["write"] == 1
    assert cd_all["role_counts"]["update"] == 1
    assert cd_all["role_counts"]["link"] == 1
    assert cd_all["programs"][0]["program_id"] == 100  # write sorted first
    assert cd_all["outgoing_links"][0]["to_table_id"] == mcus_id
    assert cd_all["outgoing_links"][0]["to_column_id"] is not None

    cd_write = client.get(
        f"/api/v1/schema-map/tables/{djobs_id}/columns/{jcid}",
        params={"usage_role": "update", "access": "W", "usage_q": "#100"},
    ).json()
    assert cd_write["programs_total"] == 1
    assert cd_write["programs"][0]["program_id"] == 100

    cd_jid = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns/{jid}").json()
    assert cd_jid["role_counts"]["select_only"] == 1
    assert len(cd_jid["indexes"]) == 1
    assert cd_jid["indexes"][0]["column_role"] == "key"

    cg_all = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns/{jcid}/graph?scope=all").json()
    assert "flowchart LR" in cg_all["mermaid"]
    assert cg_all["totals"]["outgoing_links"] == 1
    assert cg_all["totals"]["programs"] == 2
    assert cg_all["totals"]["write_programs"] == 1
    assert any(n["kind"] == "column" and n["role"] == "outgoing" for n in cg_all["nodes"])
    assert any(n["kind"] == "program" and n["has_write"] is True for n in cg_all["nodes"])

    cg_write = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns/{jcid}/graph?scope=programs&program_filter=write").json()
    prog_nodes = [n for n in cg_write["nodes"] if n["kind"] == "program"]
    assert len(prog_nodes) == 1 and prog_nodes[0]["id"] == 100

    # 3. Export/Import round-trip preserves column_usages
    exp = client.get("/api/v1/schema-map/export-json").json()
    assert exp["stats"]["column_usages_total"] == 3
    assert len(exp["column_usages"]) == 3

    # 4. Legacy DB migration adds column_usages_count, schema_columns counters, and schema_column_usages table
    mig_db = tmp_path / "legacy_cols.db"
    conn = sqlite3.connect(str(mig_db))
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE schema_scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_dir TEXT NOT NULL DEFAULT '',
            program_calls_count INTEGER NOT NULL DEFAULT 0,
            sql_tasks_count INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE schema_tables (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            physical_name TEXT NOT NULL DEFAULT '',
            data_source TEXT NOT NULL DEFAULT '',
            folder_name TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE schema_columns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_id INTEGER NOT NULL,
            table_id INTEGER NOT NULL,
            ordinal INTEGER NOT NULL DEFAULT 0,
            name TEXT NOT NULL,
            db_column_name TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE schema_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_id INTEGER NOT NULL,
            from_table_id INTEGER NOT NULL,
            from_col_name TEXT NOT NULL,
            to_table_id INTEGER NOT NULL,
            to_col_name TEXT NOT NULL,
            confidence TEXT NOT NULL DEFAULT 'low',
            link_origin TEXT NOT NULL DEFAULT 'unipaas'
        );
        CREATE TABLE schema_link_usages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_id INTEGER NOT NULL,
            link_id INTEGER NOT NULL,
            program_id INTEGER NOT NULL,
            via TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE schema_programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_id INTEGER NOT NULL,
            program_id INTEGER NOT NULL,
            name TEXT NOT NULL
        );
        CREATE TABLE schema_program_calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scan_id INTEGER NOT NULL,
            from_program_id INTEGER NOT NULL,
            to_program_id INTEGER NOT NULL
        );
        INSERT INTO schema_scans (source_dir) VALUES ('legacy');
        INSERT INTO schema_tables (scan_id, name) VALUES (1, 'A'), (1, 'B');
        INSERT INTO schema_columns (scan_id, table_id, name, db_column_name) VALUES (1, 1, 'fkB', 'fkB'), (1, 2, 'idB', 'idB');
        INSERT INTO schema_links (scan_id, from_table_id, from_col_name, to_table_id, to_col_name) VALUES (1, 1, 'fkB', 2, 'idB');
        INSERT INTO schema_link_usages (scan_id, link_id, program_id, via) VALUES (1, 1, 42, 'locate');
        """
    )
    init_schema(conn)
    scan_cols = {r["name"] for r in conn.execute("PRAGMA table_info(schema_scans)").fetchall()}
    sc_cols = {r["name"] for r in conn.execute("PRAGMA table_info(schema_columns)").fetchall()}
    tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    backfilled = dict(conn.execute("SELECT outgoing_link_count, program_usage_count FROM schema_columns WHERE id = 1").fetchone())
    conn.close()

    assert "column_usages_count" in scan_cols
    assert {"outgoing_link_count", "incoming_link_count", "program_usage_count", "write_program_count"}.issubset(sc_cols)
    assert "schema_column_usages" in tables
    assert backfilled == {"outgoing_link_count": 1, "program_usage_count": 1}


# Gene - Dec 22, 2026: Verify pre-rescan SQL-text fallback for unlinked columns and caller chains across detail/graph endpoints
def test_schema_map_column_sql_fallback_and_callers(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)

    snap = _sample_snapshot()
    # Add an unlinked column on dJobs so fallback must find it through schema_program_tasks.sql_text
    snap["tables"][0]["columns"].append(
        {
            "xml_col_id": 99,
            "ordinal": 3,
            "name": "jobNotes",
            "db_column_name": "jobNotes",
            "data_type": "BLOB",
            "sql_data_type": "ntext",
            "picture": "",
            "size_len": 28,
            "decimals": None,
            "nullable": True,
            "default_value": "",
        }
    )
    snap["table_usages"].append(
        {
            "table_xml_id": 131,
            "table_name": "dJobs",
            "program_id": 3380,
            "program_name": "InvoiceReports",
            "program_file": "Prg_3380.xml",
            "program_folder": "Reports",
            "task_path": "InvoiceReports",
            "usage_kind": "main",
            "access_mode": "R",
            "initial_mode": "E",
            "is_unused": False,
        }
    )
    snap["program_tasks"] = [
        {
            "program_id": 3380,
            "task_isn": 1,
            "level": 0,
            "sort_order": 0,
            "hierarchy_path": "",
            "task_path": "InvoiceReports",
            "description": "InvoiceReports",
            "main_table": "dJobs",
            "data_source": "MyFlo",
            "initial_mode": "E",
            "task_kind": "select",
            "has_data_source": True,
            "is_direct_sql": False,
            "is_unused": False,
            "sql_text": "SELECT [dJobs].[jobID], [dJobs].[jobNotes] FROM [dJobs];",
            "params": [],
            "direct_sql_args": [],
        },
        {
            "program_id": 100,
            "task_isn": 1,
            "level": 0,
            "sort_order": 0,
            "hierarchy_path": "",
            "task_path": "Job Details",
            "description": "Job Details",
            "main_table": "dJobs",
            "data_source": "MyFlo",
            "initial_mode": "E",
            "task_kind": "select",
            "has_data_source": True,
            "is_direct_sql": False,
            "is_unused": False,
            # Literal string mention only; must NOT match as column usage
            "sql_text": "SELECT 'jobNotes literal only' FROM [dJobs];",
            "params": [],
            "direct_sql_args": [],
        },
    ]

    imp_old = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("fallback_sql.json", io.BytesIO(json.dumps(snap).encode("utf-8")), "application/json")},
    )
    assert imp_old.status_code == 200, imp_old.text

    djobs_id = client.get("/api/v1/schema-map/tables?q=dJobs").json()["items"][0]["id"]
    cols = {c["name"]: c for c in client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns").json()["items"]}
    notes_id = cols["jobNotes"]["id"]

    # Unlinked column with 0 links still discovers Prg_3380 via SQL text fallback and shows caller Prg_100
    cd_fb = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns/{notes_id}").json()
    assert cd_fb["has_full_column_scan"] is False
    assert cd_fb["outgoing_links"] == [] and cd_fb["incoming_links"] == []
    assert cd_fb["programs_total"] == 1
    assert cd_fb["programs"][0]["program_id"] == 3380
    assert cd_fb["programs"][0]["called_by_count"] == 1
    assert cd_fb["programs"][0]["called_by"][0]["program_id"] == 100
    assert cd_fb["caller_programs_total"] == 1
    assert cd_fb["caller_programs"][0]["program_id"] == 100
    assert cd_fb["caller_programs"][0]["called_programs"][0]["program_id"] == 3380

    # Graph includes caller node and program_call edge even with zero table links
    cg_fb = client.get(
        f"/api/v1/schema-map/tables/{djobs_id}/columns/{notes_id}/graph",
        params={"scope": "all", "include_callers": "true"},
    ).json()
    assert cg_fb["totals"]["incoming_links"] == 0
    assert cg_fb["totals"]["outgoing_links"] == 0
    assert cg_fb["totals"]["programs"] == 1
    assert cg_fb["totals"]["caller_programs"] == 1
    assert any(n["kind"] == "caller" and n["id"] == 100 for n in cg_fb["nodes"])
    assert any(e["kind"] == "program_call" and e["caller_id"] == 100 and e["program_id"] == 3380 for e in cg_fb["edges"])
    assert "P_100 -->|\"calls\"| P_3380" in cg_fb["mermaid"]

    # Full scan role filtering for form, call_arg, sql_where, called, and caller-name search
    snap_full = json.loads(json.dumps(snap))
    snap_full["column_usages"] = [
        {
            "table_xml_id": 131,
            "col_xml_id": 99,
            "col_name": "jobNotes",
            "program_id": 3380,
            "usage_kinds": ["select", "form", "call_arg", "sql_where"],
            "access_mode": "R",
            "task_count": 1,
            "sample_tasks": ["InvoiceReports"],
            "is_unused": False,
        }
    ]
    snap_full["stats"]["column_usages_total"] = 1
    imp_full = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("full_roles.json", io.BytesIO(json.dumps(snap_full).encode("utf-8")), "application/json")},
    )
    assert imp_full.status_code == 200, imp_full.text

    djobs_id = client.get("/api/v1/schema-map/tables?q=dJobs").json()["items"][0]["id"]
    notes_id = {c["name"]: c["id"] for c in client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns").json()["items"]}["jobNotes"]
    cd_full = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns/{notes_id}").json()
    assert cd_full["has_full_column_scan"] is True
    assert cd_full["role_counts"]["form"] == 1
    assert cd_full["role_counts"]["call_arg"] == 1
    assert cd_full["role_counts"]["sql_where"] == 1
    assert cd_full["role_counts"]["called"] == 1

    for role_key in ("form", "call_arg", "sql_where", "called"):
        filtered = client.get(
            f"/api/v1/schema-map/tables/{djobs_id}/columns/{notes_id}",
            params={"usage_role": role_key},
        ).json()
        assert filtered["programs_total"] == 1

    by_caller_q = client.get(
        f"/api/v1/schema-map/tables/{djobs_id}/columns/{notes_id}",
        params={"usage_q": "Job Details"},
    ).json()
    assert by_caller_q["programs_total"] == 1
    assert by_caller_q["programs"][0]["program_id"] == 3380


# Gene - Dec 22, 2026: End-to-end Rust binary test verifying column_usages ingestion and query
def test_rust_scanner_end_to_end_column_usages(isolated_env, tmp_path):
    import pytest
    from app.config import get_settings
    from app.database import db_session
    from app.services.schema_scanner import ingest_scanner_payload, run_rust_scanner

    if not get_settings().schema_scanner_path.is_file():
        pytest.skip("Rust scanner release binary not built")

    src = tmp_path / "mini_cols"
    src.mkdir()
    (src / "Models.xml").write_text("<Application><ModelsRepository><Models/></ModelsRepository></Application>", encoding="utf-8")
    (src / "DataSources.xml").write_text(
        """<Application><DataSourceRepository><DataObjects>
          <DataObject id="1" name="dJobs" PhysicalName="dJobs" data_source="MyFlo">
            <Columns>
              <Column id="1" name="jobID"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="10"/><DbColumnName val="jobID"/></PropertyList></Column>
              <Column id="2" name="jobNote"><PropertyList model="FIELD"><Model attr_obj="FIELD_ALPHA"/><Picture valUnicode="50"/><DbColumnName val="jobNote"/></PropertyList></Column>
            </Columns>
          </DataObject>
        </DataObjects></DataSourceRepository></Application>""",
        encoding="utf-8",
    )
    (src / "ProgramHeaders.xml").write_text(
        """<Application><ProgramsRepositoryHeaders>
          <Header id="10" Description="Note Updater"><TaskType val="B"/></Header>
        </ProgramsRepositoryHeaders></Application>""",
        encoding="utf-8",
    )
    (src / "Progs.xml").write_text(
        """<Application><ProgramsRepositoryOutLine><Program id="10"/></ProgramsRepositoryOutLine></Application>""",
        encoding="utf-8",
    )
    (src / "Prg_10.xml").write_text(
        """<Application><ProgramsRepository><Programs>
          <Task>
            <Header Description="Note Updater" ISN_2="1"/>
            <Information><DB comp="-1" obj="1"/><InitialMode val="M"/></Information>
            <SQL_WHERE_U>
              <TOKEN><CODE val="1"/><VAR_ISN val="1"/></TOKEN>
            </SQL_WHERE_U>
            <TaskForms>
              <FormEntry id="1">
                <Control id="5">
                  <PropertyList model="CTRL_GUI0_EDIT">
                    <Data FieldID="2" id="43"/>
                  </PropertyList>
                </Control>
              </FormEntry>
            </TaskForms>
            <TaskLogic>
              <LogicUnit><Level val="R"/><Type val="M"/><LogicLines>
                <LogicLine><Select FieldID="1"><Column val="1"/><Type val="R"/><Range MIN="1" MAX="1"/></Select></LogicLine>
                <LogicLine><Select FieldID="2"><Column val="2"/><Type val="R"/></Select></LogicLine>
              </LogicLines></LogicUnit>
              <LogicUnit><Level val="R"/><Type val="S"/><LogicLines>
                <LogicLine><Update><FieldID val="2"/><WithValue val="2"/></Update></LogicLine>
                <LogicLine><CallTask><OperationType val="P"/><TaskID comp="-1" obj="99"/><Arguments><Argument><Variable val="2"/></Argument></Arguments></CallTask></LogicLine>
              </LogicLines></LogicUnit>
            </TaskLogic>
            <Expressions>
              <Expression id="1"><ExpSyntax val="5"/></Expression>
              <Expression id="2"><ExpSyntax val="'DONE'"/></Expression>
            </Expressions>
          </Task>
        </Programs></ProgramsRepository></Application>""",
        encoding="utf-8",
    )

    payload = run_rust_scanner(str(src))
    assert payload["stats"]["column_usages_total"] >= 2

    client, _ = isolated_env
    _login_super_admin(client)
    with db_session() as conn:
        ingest_scanner_payload(conn, payload)

    djobs_id = client.get("/api/v1/schema-map/tables?q=dJobs").json()["items"][0]["id"]
    cols = {c["name"]: c for c in client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns").json()["items"]}
    note_detail = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns/{cols['jobNote']['id']}").json()
    assert note_detail["has_full_column_scan"] is True
    assert note_detail["programs_total"] == 1
    assert note_detail["programs"][0]["access_mode"] == "W"
    note_kinds = set(note_detail["programs"][0]["usage_kinds"])
    assert {"update", "form", "call_arg"}.issubset(note_kinds)
    id_detail = client.get(f"/api/v1/schema-map/tables/{djobs_id}/columns/{cols['jobID']['id']}").json()
    assert "sql_where" in id_detail["programs"][0]["usage_kinds"]


def test_schema_map_matched_columns_optimizations_and_gzip(isolated_env):
    # Gene - Dec 22, 2026: Verify matched_columns, include_previews, optimized filters, and gzip headers
    from app.database import db_session
    from app.services.schema_scanner import ingest_scanner_payload

    client, _ = isolated_env
    _login_super_admin(client)
    with db_session() as conn:
        ingest_scanner_payload(conn, _sample_snapshot())

    # 1. Column search returns matched_columns and skips Card Grid previews when include_previews=false
    tbl_resp = client.get("/api/v1/schema-map/tables?q=jobCustomerID&include_previews=false")
    assert tbl_resp.status_code == 200
    tbl_data = tbl_resp.json()
    assert tbl_data["total"] == 1
    djobs = tbl_data["items"][0]
    assert djobs["name"] == "dJobs"
    assert djobs["connected_tables"] == []
    assert djobs["top_programs"] == []
    assert djobs["matched_columns_total"] == 1
    mc = djobs["matched_columns"][0]
    assert mc["name"] == "jobCustomerID"
    assert mc["id"] > 0
    assert "program_usage_count" in mc
    assert "outgoing_link_count" in mc
    assert "incoming_link_count" in mc
    assert "write_program_count" in mc

    # 2. Links program filter hits scan_id-scoped IN subquery accurately
    lnk_ok = client.get("/api/v1/schema-map/links?program=InvoiceReports")
    assert lnk_ok.status_code == 200
    assert lnk_ok.json()["total"] == 1
    assert lnk_ok.json()["items"][0]["from_table"] == "dJobs"
    lnk_miss = client.get("/api/v1/schema-map/links?program=NoSuchProgramXYZ")
    assert lnk_miss.status_code == 200
    assert lnk_miss.json()["total"] == 0

    # 3. Programs table search & name search with include_previews=false
    prg_tbl = client.get("/api/v1/schema-map/programs?q=dJobs&include_previews=false")
    assert prg_tbl.status_code == 200
    assert prg_tbl.json()["total"] >= 1
    first_prg = prg_tbl.json()["items"][0]
    assert first_prg["connected_tables"] == []
    assert first_prg["connected_programs"] == []

    prg_name = client.get("/api/v1/schema-map/programs?q=InvoiceReports&include_previews=false")
    assert prg_name.status_code == 200
    assert any(p["name"] == "InvoiceReports" for p in prg_name.json()["items"])

    prg_miss = client.get("/api/v1/schema-map/programs?q=NoSuchTableOrProgramXYZ")
    assert prg_miss.status_code == 200
    assert prg_miss.json()["total"] == 0

    # 4. GZip compresses responses >= 1 KB while keeping security headers intact
    gz_resp = client.get(
        "/api/v1/schema-map/export-json",
        headers={"Accept-Encoding": "gzip"},
    )
    assert gz_resp.status_code == 200
    assert gz_resp.headers.get("content-encoding") == "gzip"
    assert gz_resp.headers.get("x-content-type-options") == "nosniff"
    assert len(gz_resp.json()["tables"]) == 2


def test_schema_fk_indexes_counter_recompute_and_phased_cleanup(isolated_env):
    # Gene - Dec 30, 2026: Verify schema_* child FK indexes prevent O(N^2) cascade scans and phased ingest cleans old scans cleanly
    from app.database import db_session
    from app.services.schema_scanner import ingest_scanner_payload
    from app.services.schema_sql_sync import recompute_scan_counters

    client, _ = isolated_env
    _login_super_admin(client)

    expected_fk_indexes = {
        "idx_schema_cols_table_id",
        "idx_schema_indexes_table_id",
        "idx_schema_links_from_table_id",
        "idx_schema_links_to_table_id",
        "idx_schema_link_usages_link_id",
        "idx_schema_table_usages_table_id",
        "idx_schema_col_usages_table_id",
        "idx_schema_col_usages_col_id",
    }
    with db_session() as conn:
        existing_indexes = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'").fetchall()
        }
        assert expected_fk_indexes.issubset(existing_indexes)

        for stmt in (
            "DELETE FROM schema_tables WHERE scan_id = 1",
            "DELETE FROM schema_columns WHERE scan_id = 1",
            "DELETE FROM schema_links WHERE scan_id = 1",
        ):
            plan_details = [r["detail"] for r in conn.execute(f"EXPLAIN QUERY PLAN {stmt}").fetchall()]
            assert plan_details
            assert all(not detail.startswith("SCAN ") for detail in plan_details), (
                f"Expected indexed FK cascade plan for '{stmt}', got: {plan_details}"
            )

        snap1 = _sample_snapshot()
        res1 = ingest_scanner_payload(conn, snap1, replace_previous=True)
        scan1_id = int(res1["scan"]["id"])

        # Add a third table with zero columns/links to verify GROUP BY counter zero-defaults
        snap2 = _sample_snapshot()
        snap2["tables"].append(
            {
                "xml_id": 99,
                "name": "dEmptyLookup",
                "physical_name": "dEmptyLookup",
                "data_source": "MyFlo",
                "folder_name": "Lookup",
                "object_type": "T",
                "comment": "",
                "position_index": None,
                "columns": [],
                "indexes": [],
            }
        )
        stages: list[str] = []
        res2 = ingest_scanner_payload(
            conn,
            snap2,
            replace_previous=True,
            progress_callback=lambda pct, stage, msg: stages.append(stage),
        )
        scan2_id = int(res2["scan"]["id"])
        assert scan2_id != scan1_id
        assert "cleanup" in stages
        assert "digest" in stages

        # Superseded scan rows must be gone across every schema_* table
        for tbl in (
            "schema_scans",
            "schema_tables",
            "schema_columns",
            "schema_indexes",
            "schema_links",
            "schema_link_usages",
            "schema_table_usages",
            "schema_column_usages",
            "schema_programs",
            "schema_program_calls",
            "schema_program_tasks",
        ):
            id_col = "id" if tbl == "schema_scans" else "scan_id"
            leftover = conn.execute(f"SELECT COUNT(*) FROM {tbl} WHERE {id_col} = ?", (scan1_id,)).fetchone()[0]
            assert leftover == 0, f"Expected 0 leftover rows in {tbl} for scan {scan1_id}, found {leftover}"

        # Verify GROUP BY recompute_scan_counters populates exact table counts including zero-count tables
        recompute_scan_counters(conn, scan2_id, include_details=False)
        recompute_scan_counters(conn, scan2_id, include_details=True)
        rows_by_name = {
            r["name"]: dict(r)
            for r in conn.execute("SELECT * FROM schema_tables WHERE scan_id = ?", (scan2_id,)).fetchall()
        }
        assert rows_by_name["dJobs"]["column_count"] == 2
        assert rows_by_name["dJobs"]["outgoing_link_count"] == 1
        assert rows_by_name["dJobs"]["incoming_link_count"] == 0
        assert rows_by_name["dJobs"]["program_usage_count"] == 1
        assert rows_by_name["mCustomers"]["incoming_link_count"] == 1
        assert rows_by_name["dEmptyLookup"]["column_count"] == 0
        assert rows_by_name["dEmptyLookup"]["outgoing_link_count"] == 0
        assert rows_by_name["dEmptyLookup"]["program_usage_count"] == 0


def test_public_context_article_and_search_do_not_block_during_active_sqlite_writer(isolated_env):
    # Gene - Dec 30, 2026: Ensure /api/v1/context, /articles/{slug}, and /search return promptly while a background scan holds the SQLite WAL write lock
    import sqlite3
    import time
    from app.config import get_settings
    from app.database import db_session

    client, _ = isolated_env
    _login_super_admin(client)

    create_resp = client.post(
        "/api/v1/articles",
        json={
            "title": "Job Scheduler v2 Concurrency Guide",
            "summary": "Dispatch guide mapped to JOBSCHEDULER_V2",
            "audience": "public",
            "doc_type": "user_guide",
            "status": "published",
            "content_md": "## Job Scheduler v2\n\nDispatch instructions for scheduler operations.",
            "screen_keys": [{"screen_key": "JOBSCHEDULER_V2", "legacy_doc_id": "", "is_primary": True}],
        },
    )
    assert create_resp.status_code == 201
    slug = create_resp.json()["slug"]
    article_id = create_resp.json()["id"]
    client.post("/api/v1/auth/logout")

    # Acquire exclusive SQLite WAL writer lock on a second connection to simulate an active Database Map scan
    db_path = get_settings().db_path
    locker = sqlite3.connect(str(db_path), isolation_level=None, timeout=5.0)
    try:
        locker.execute("BEGIN IMMEDIATE")
        locker.execute(
            "INSERT INTO app_settings (key, value, updated_at) VALUES ('_lock_test', '1', '2026-12-30T00:00:00Z') "
            "ON CONFLICT(key) DO UPDATE SET value = '1'"
        )

        t0 = time.perf_counter()
        ctx_resp = client.get("/api/v1/context?screen=JOBSCHEDULER_V2")
        ctx_elapsed = time.perf_counter() - t0
        assert ctx_resp.status_code == 200
        assert ctx_resp.json()["primaryArticle"]["slug"] == slug
        assert ctx_elapsed < 3.0, f"/api/v1/context stalled for {ctx_elapsed:.2f}s while DB writer lock was held"

        t1 = time.perf_counter()
        art_resp = client.get(f"/api/v1/articles/{slug}")
        art_elapsed = time.perf_counter() - t1
        assert art_resp.status_code == 200
        assert art_resp.json()["slug"] == slug
        assert art_elapsed < 3.0, f"/api/v1/articles stalled for {art_elapsed:.2f}s while DB writer lock was held"

        t2 = time.perf_counter()
        srch_resp = client.get("/api/v1/search?q=Scheduler")
        srch_elapsed = time.perf_counter() - t2
        assert srch_resp.status_code == 200
        assert any(item["slug"] == slug for item in srch_resp.json()["items"])
        assert srch_elapsed < 3.0, f"/api/v1/search stalled for {srch_elapsed:.2f}s while DB writer lock was held"
    finally:
        locker.execute("ROLLBACK")
        locker.close()

    # After writer lock releases, analytics writes (view_count and search_logs) resume normally
    assert client.get("/api/v1/context?screen=JOBSCHEDULER_V2").status_code == 200
    assert client.get(f"/api/v1/articles/{slug}").status_code == 200
    assert client.get("/api/v1/search?q=ConcurrencyGuideProbe").status_code == 200

    with db_session() as conn:
        vc = conn.execute("SELECT view_count FROM articles WHERE id = ?", (article_id,)).fetchone()[0]
        assert vc >= 2
        logged = conn.execute(
            "SELECT COUNT(*) FROM search_logs WHERE query = 'ConcurrencyGuideProbe'"
        ).fetchone()[0]
        assert logged >= 1
