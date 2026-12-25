# Gene - Dec, 25, 2026: Phase 4 tests for scan digests, snapshot diffing, blast-radius impact, and Dev Playbook FTS5/locking/edge validation
import io
import json
import os


def _login_admin(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
            "password": os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200, resp.text
    return resp


def _sample_snapshot(version_tag="v1"):
    tables = [
        {
            "xml_id": 1,
            "name": "Orders",
            "physical_name": "tblOrders",
            "data_source": "SQL",
            "folder_name": "Sales",
            "object_type": "T",
            "comment": "",
            "position_index": 1,
            "sql_schema": "dbo",
            "in_xml": True,
            "in_sql": True,
            "sql_row_count": 1000,
            "columns": [
                {"xml_col_id": 1, "ordinal": 1, "name": "OrderID", "db_column_name": "OrderID", "data_type": "Numeric", "sql_data_type": "int", "is_pk_xml": True, "is_pk_sql": True},
                {"xml_col_id": 2, "ordinal": 2, "name": "CustCode", "db_column_name": "CustCode", "data_type": "Alpha", "sql_data_type": "varchar(20)"},
            ],
            "indexes": [
                {"xml_index_id": 1, "name": "PK_Orders", "physical_name": "PK_Orders", "source": "both", "is_primary": True, "is_unique": True, "columns": [{"xml_col_id": 1, "name": "OrderID", "order": "ASC"}]},
            ],
        },
        {
            "xml_id": 2,
            "name": "Customers",
            "physical_name": "tblCustomers",
            "data_source": "SQL",
            "folder_name": "Sales",
            "object_type": "T",
            "comment": "",
            "position_index": 1,
            "sql_schema": "dbo",
            "in_xml": True,
            "in_sql": True,
            "sql_row_count": 200,
            "columns": [
                {"xml_col_id": 1, "ordinal": 1, "name": "CustCode", "db_column_name": "CustCode", "data_type": "Alpha", "sql_data_type": "varchar(20)", "is_pk_xml": True, "is_pk_sql": True},
            ],
            "indexes": [],
        },
    ]
    programs = [
        {"program_id": 10, "name": "Order Entry", "public_name": "ORD_ENTRY", "folder_name": "Sales", "filename": "Prg_10.xml", "task_type": "O"},
        {"program_id": 20, "name": "Dispatch Launcher", "public_name": "DISP_MENU", "folder_name": "Sales", "filename": "Prg_20.xml", "task_type": "O"},
    ]
    links = [
        {
            "from_table_xml_id": 1,
            "from_column": "CustCode",
            "to_table_xml_id": 2,
            "to_column": "CustCode",
            "link_origin": "unipaas",
            "confidence": "high",
            "occurrence_count": 1,
            "usages": [{"program_id": 10, "program_name": "Order Entry", "task_path": "1", "via": "locate", "link_mode": "Q"}],
        }
    ]
    table_usages = [
        {"program_id": 10, "program_name": "Order Entry", "task_path": "1", "table_xml_id": 1, "usage_kind": "main", "access_mode": "W"},
        {"program_id": 10, "program_name": "Order Entry", "task_path": "1", "table_xml_id": 2, "usage_kind": "link", "access_mode": "R"},
    ]
    column_usages = [
        {"program_id": 10, "table_xml_id": 1, "col_xml_id": 2, "col_name": "CustCode", "usage_kinds": ["select", "update"], "access_mode": "W", "task_count": 1},
        {"program_id": 10, "table_xml_id": 2, "col_xml_id": 1, "col_name": "CustCode", "usage_kinds": ["locate"], "access_mode": "R", "task_count": 1},
    ]
    program_calls = [
        {"from_program_id": 20, "from_program_name": "Dispatch Launcher", "to_program_id": 10, "to_program_name": "Order Entry", "task_path": "1", "call_kind": "call_prog", "arg_count": 0},
    ]
    program_tasks = [
        {
            "program_id": 10,
            "task_isn": 1,
            "level": 0,
            "sort_order": 0,
            "hierarchy_path": "1",
            "task_path": "1",
            "description": "Order Entry",
            "main_table": "Orders",
            "data_source": "SQL",
            "initial_mode": "M",
            "task_kind": "online",
            "has_data_source": True,
            "is_direct_sql": False,
            "sql_text": "SELECT OrderID, CustCode FROM dbo.tblOrders",
        }
    ]

    if version_tag == "v2":
        # Add Status column + new table + new program
        tables[0]["columns"].append(
            {"xml_col_id": 3, "ordinal": 3, "name": "OrderStatus", "db_column_name": "OrderStatus", "data_type": "Alpha", "sql_data_type": "varchar(12)"}
        )
        tables.append(
            {
                "xml_id": 3,
                "name": "Invoices",
                "physical_name": "tblInvoices",
                "data_source": "SQL",
                "folder_name": "Billing",
                "object_type": "T",
                "comment": "",
                "position_index": 1,
                "sql_schema": "dbo",
                "in_xml": True,
                "in_sql": True,
                "sql_row_count": 500,
                "columns": [
                    {"xml_col_id": 1, "ordinal": 1, "name": "InvoiceID", "db_column_name": "InvoiceID", "data_type": "Numeric", "sql_data_type": "int", "is_pk_xml": True}
                ],
                "indexes": [],
            }
        )
        programs.append(
            {"program_id": 30, "name": "Invoice Sync", "public_name": "INV_SYNC", "folder_name": "Billing", "filename": "Prg_30.xml", "task_type": "B"}
        )

    return {
        "scanner_version": "0.1.0",
        "source_dir": f"C:/uniPaaS/{version_tag}",
        "include_unused": False,
        "include_orphans": False,
        "duration_ms": 120,
        "stats": {"programs_listed": len(programs), "programs_scanned": len(programs)},
        "tables": tables,
        "programs": programs,
        "links": links,
        "table_usages": table_usages,
        "column_usages": column_usages,
        "program_calls": program_calls,
        "program_tasks": program_tasks,
        "warnings": [],
    }


def test_schema_scan_digests_diff_and_blast_radius_impact(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # Import v1 then v2 -> both recorded as compact digests even though v1 full scan is replaced
    r1 = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("scan_v1.json", json.dumps(_sample_snapshot("v1")).encode("utf-8"), "application/json")},
    )
    assert r1.status_code == 200, r1.text
    r2 = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("scan_v2.json", json.dumps(_sample_snapshot("v2")).encode("utf-8"), "application/json")},
    )
    assert r2.status_code == 200, r2.text

    hist = client.get("/api/v1/schema-map/history")
    assert hist.status_code == 200, hist.text
    items = hist.json()["items"]
    assert len(items) >= 2
    to_id = items[0]["id"]
    from_id = items[1]["id"]

    diff_resp = client.get(f"/api/v1/schema-map/diff?from_id={from_id}&to_id={to_id}")
    assert diff_resp.status_code == 200, diff_resp.text
    diff = diff_resp.json()
    assert any(t["name"] == "Invoices" for t in diff["tables"]["added"])
    assert any(c["table_name"] == "Orders" and c["column_name"] == "OrderStatus" for c in diff["columns"]["added"])
    assert any(p["program_id"] == 30 for p in diff["programs"]["added"])

    # Diff active scan against an uploaded older snapshot JSON directly
    diff_up = client.post(
        "/api/v1/schema-map/diff-upload",
        files={"file": ("baseline.json", json.dumps(_sample_snapshot("v1")).encode("utf-8"), "application/json")},
    )
    assert diff_up.status_code == 200, diff_up.text
    assert any(t["name"] == "Invoices" for t in diff_up.json()["tables"]["added"])

    # Table & Column blast-radius impact including upstream callers (Prg 20 -> Prg 10 -> Orders.CustCode)
    tables_res = client.get("/api/v1/schema-map/tables?q=Orders")
    orders = next(t for t in tables_res.json()["items"] if t["name"] == "Orders")

    t_impact = client.get(f"/api/v1/schema-map/tables/{orders['id']}/impact")
    assert t_impact.status_code == 200, t_impact.text
    ti = t_impact.json()
    assert ti["summary"]["direct_programs"] >= 1
    assert ti["summary"]["write_programs"] >= 1
    assert ti["summary"]["upstream_callers"] >= 1
    assert any(c["program_id"] == 20 for c in ti["upstream_callers"])
    assert ti["summary"]["sql_tasks"] >= 1

    cols_res = client.get(f"/api/v1/schema-map/tables/{orders['id']}/columns")
    cust_col = next(c for c in cols_res.json()["items"] if c["name"] == "CustCode")
    c_impact = client.get(f"/api/v1/schema-map/tables/{orders['id']}/columns/{cust_col['id']}/impact")
    assert c_impact.status_code == 200, c_impact.text
    ci = c_impact.json()
    assert ci["summary"]["direct_programs"] >= 1
    assert any(c["program_id"] == 20 for c in ci["upstream_callers"])


def test_dev_playbook_fts5_optimistic_lock_and_dangling_edge_guard(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # Dangling workflow edge (points to missing node 'n99') must be rejected with 400
    bad_wf = client.post(
        "/api/v1/dev-playbook",
        json={
            "title": "Bad Workflow",
            "section": "flows",
            "diagram_kind": "workflow",
            "diagram_code": json.dumps({
                "v": 1,
                "nodes": [{"id": "n1", "label": "Start"}],
                "edges": [{"id": "e1", "from": "n1", "to": "n99"}],
            }),
        },
    )
    assert bad_wf.status_code == 400
    assert "node" in bad_wf.text.lower() or "edge" in bad_wf.text.lower()

    # Valid playbook item with unique keyword in snippet + subtask
    created = client.post(
        "/api/v1/dev-playbook",
        json={
            "title": "SQL Lock Diagnostics Runbook",
            "section": "sql",
            "summary": "Investigate blocking spids fast",
            "code_snippet": "SELECT session_id FROM sys.dm_exec_requests -- xyzzy_lock_probe",
            "code_language": "sql",
            "tags": ["sql", "locking"],
            "subtasks": [{"title": "Check sp_who2 blockers", "details": "Run query on prod replica"}],
        },
    )
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["edit_version"] == 1

    # FTS5 search finds item by code snippet keyword and by subtask title
    hit_code = client.get("/api/v1/dev-playbook?q=xyzzy_lock_probe")
    assert hit_code.status_code == 200
    assert any(i["id"] == item["id"] for i in hit_code.json()["items"])

    hit_sub = client.get("/api/v1/dev-playbook?q=sp_who2")
    assert hit_sub.status_code == 200
    assert any(i["id"] == item["id"] for i in hit_sub.json()["items"])

    # Optimistic locking on PATCH
    ok_upd = client.patch(
        f"/api/v1/dev-playbook/{item['id']}",
        json={"summary": "Updated summary v2", "expected_version": 1},
    )
    assert ok_upd.status_code == 200
    assert ok_upd.json()["edit_version"] == 2

    stale_upd = client.patch(
        f"/api/v1/dev-playbook/{item['id']}",
        json={"summary": "Stale overwrite", "expected_version": 1},
    )
    assert stale_upd.status_code == 409
