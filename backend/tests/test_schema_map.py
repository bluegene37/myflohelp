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


def test_schema_map_permission_and_vercel_guard(isolated_env, monkeypatch):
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

    # Log back in as super admin and confirm VERCEL=1 blocks /scan while /import-json still works
    client.post("/api/v1/auth/logout")
    _login_super_admin(client)
    monkeypatch.setenv("VERCEL", "1")
    get_settings.cache_clear()
    try:
        scan_resp = client.post("/api/v1/schema-map/scan", json={"source_dir": r"C:\Fake"})
        assert scan_resp.status_code == 400
        raw = json.dumps(_sample_snapshot()).encode("utf-8")
        imp_resp = client.post(
            "/api/v1/schema-map/import-json",
            files={"file": ("snap.json", io.BytesIO(raw), "application/json")},
        )
        assert imp_resp.status_code == 200
    finally:
        monkeypatch.delenv("VERCEL", raising=False)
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
