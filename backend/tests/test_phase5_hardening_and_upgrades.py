# Gene - Dec 26, 2026: Comprehensive regression tests for security hardening, redirects, content health, exports, Schema Map, and job runner
import io
import json
import os
import threading
import time

from PIL import Image
from app.database import db_session
from app.services.job_runner import JobConflictError, submit_background_job
from app.markdown_utils import render_markdown_to_html_and_toc
from app.services.schema_diff import build_digest_from_payload, build_digest_from_scan, compute_schema_diff
from app.services.schema_impact import _is_write_access, compute_column_impact, compute_table_impact
from app.services.workflow_svg import render_chart_html_table, render_workflow_svg


def _login(client, email, password):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp


def _login_admin(client):
    return _login(
        client,
        os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
        os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
    )


def _create_article(client, title, content_md="## Overview\n\nBody text.", audience="public", status="published", slug=None):
    payload = {
        "title": title,
        "summary": f"Summary for {title}",
        "content_md": content_md,
        "audience": audience,
        "status": status,
    }
    if slug:
        payload["slug"] = slug
    resp = client.post("/api/v1/articles", json=payload)
    assert resp.status_code in (200, 201), resp.text
    return resp.json()


def test_csrf_blocks_bearer_cookie_bypass_and_null_origin(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # Save valid CSRF cookie and attempt a fake Bearer header alongside auth cookie without X-CSRF-Token
    csrf_cookie = client.cookies.get("myflo_help_csrf")
    assert csrf_cookie

    # Missing X-CSRF-Token even with fake Authorization Bearer must still fail CSRF when cookie auth is present
    resp_bypass = client.post(
        "/api/v1/articles",
        json={"title": "CSRF Attempt", "content_md": "test", "audience": "public", "status": "draft"},
        headers={"Authorization": "Bearer not-a-real-token", "X-CSRF-Token": ""},
    )
    assert resp_bypass.status_code in (401, 403), resp_bypass.text

    # Origin: null must be rejected on mutating requests
    resp_null = client.post(
        "/api/v1/articles",
        json={"title": "Null Origin Attempt", "content_md": "test", "audience": "public", "status": "draft"},
        headers={"Origin": "null", "X-CSRF-Token": csrf_cookie},
    )
    assert resp_null.status_code == 403, resp_null.text


def test_markdown_sanitizes_raw_inputs_and_preserves_task_list_formatting():
    md = (
        "- [x] Verify **bold** and `code` inside task\n"
        "- [ ] Pending *italic* item\n\n"
        "<input type=\"password\" value=\"secret\" name=\"pw\">\n"
        "<div id=\"clobber-dom\">Safe text</div>\n"
    )
    html, _toc, _plain = render_markdown_to_html_and_toc(md)
    assert 'type="password"' not in html
    assert 'name="pw"' not in html
    assert 'id="clobber-dom"' not in html
    assert "<strong>bold</strong>" in html
    assert "<code>code</code>" in html
    assert "<em>italic</em>" in html
    assert 'type="checkbox"' in html
    assert "disabled" in html


def test_slug_redirects_mark_reviewed_and_feedback_triage(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    art = _create_article(
        client,
        title="Dispatch Guide",
        slug="dispatch-guide-old",
        content_md="## Steps\n\nFollow the dispatch workflow.",
    )
    art_id = art["id"]

    # Rename slug -> creates redirect from dispatch-guide-old -> dispatch-guide-new
    upd = client.patch(
        f"/api/v1/articles/{art_id}",
        json={"slug": "dispatch-guide-new", "edit_version": art["edit_version"]},
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["slug"] == "dispatch-guide-new"

    # Fetching old slug transparently resolves canonical article with redirect metadata
    old_fetch = client.get("/api/v1/articles/dispatch-guide-old")
    assert old_fetch.status_code == 200, old_fetch.text
    old_data = old_fetch.json()
    assert old_data["id"] == art_id
    assert old_data["canonical_slug"] == "dispatch-guide-new"
    assert old_data["redirected_from"] == "dispatch-guide-old"

    # List and delete the redirect
    red_list = client.get(f"/api/v1/articles/{art_id}/redirects")
    assert red_list.status_code == 200, red_list.text
    redirects = red_list.json()["items"]
    assert any(r["old_slug"] == "dispatch-guide-old" for r in redirects)

    del_red = client.delete(f"/api/v1/articles/{art_id}/redirects/dispatch-guide-old")
    assert del_red.status_code == 200, del_red.text
    assert client.get("/api/v1/articles/dispatch-guide-old").status_code == 404

    # Mark reviewed endpoint rolls review_due_at forward
    rev = client.post(f"/api/v1/articles/{art_id}/mark-reviewed")
    assert rev.status_code == 200, rev.text
    assert rev.json().get("review_due_at")

    # Submit feedback and triage status via PATCH /api/v1/studio/feedback/{id}
    fb_sub = client.post(
        f"/api/v1/articles/{art_id}/feedback",
        json={"rating": 2, "comment": "Need clearer screenshots"},
    )
    assert fb_sub.status_code in (200, 201), fb_sub.text

    analytics = client.get("/api/v1/studio/analytics")
    assert analytics.status_code == 200, analytics.text
    recent_fb = (analytics.json().get("feedback") or {}).get("recent") or []
    assert len(recent_fb) >= 1
    fb_id = recent_fb[0]["id"]

    triaged = client.patch(f"/api/v1/studio/feedback/{fb_id}", json={"status": "resolved"})
    assert triaged.status_code == 200, triaged.text
    assert triaged.json()["status"] == "resolved"


def test_content_health_skips_code_fences_and_flags_real_broken_links(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    clean_art = _create_article(
        client,
        title="Clean Code Examples",
        slug="clean-code-examples",
        content_md=(
            "## Code Samples\n\n"
            "Inline example `/docs/not-a-real-slug` should be ignored.\n\n"
            "```markdown\n"
            "[Fake](/docs/also-not-real)\n"
            "```\n"
        ),
    )
    broken_art = _create_article(
        client,
        title="Broken Link Article",
        slug="broken-link-article",
        content_md="## Broken\n\nSee [Missing Guide](/docs/definitely-missing-slug) for details.\n",
    )

    health = client.get("/api/v1/studio/content-health")
    assert health.status_code == 200, health.text
    issues_by_id = {item["id"]: item for item in health.json().get("items", [])}

    clean_issue = issues_by_id.get(clean_art["id"])
    assert not clean_issue or not clean_issue.get("broken_doc_links"), f"Code block link falsely flagged: {clean_issue}"

    broken_issue = issues_by_id.get(broken_art["id"])
    assert broken_issue is not None
    assert any("definitely-missing-slug" in str(bl) for bl in broken_issue.get("broken_doc_links", []))


def test_restricted_media_rbac_blocks_anonymous_access_to_internal_media(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # Generate a real valid PNG via Pillow
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), (10, 143, 92)).save(buf, format="PNG")
    png_bytes = buf.getvalue()
    up = client.post(
        "/api/v1/media/upload",
        files={"file": ("secret-diagram.png", io.BytesIO(png_bytes), "image/png")},
    )
    assert up.status_code == 200, up.text
    media_url = up.json()["url"]

    _create_article(
        client,
        title="Internal Secret SOP",
        slug="internal-secret-sop",
        audience="internal",
        content_md=f"## Internal Diagram\n\n![Secret]({media_url})\n",
    )

    # Authenticated admin with internal audience can fetch the media
    ok_res = client.get(media_url)
    assert ok_res.status_code == 200

    # Unauthenticated anonymous reader must be denied access to internal-only media (404 to prevent existence leaks)
    client.post("/api/v1/auth/logout")
    anon_res = client.get(media_url)
    assert anon_res.status_code in (403, 404), f"Expected 403/404 for anonymous fetch of internal media, got {anon_res.status_code}"


def test_workflow_svg_and_chart_export_pdf_and_docx(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    wf_spec = {
        "v": 1,
        "nodes": [
            {"id": "n1", "type": "start", "label": "Receive Order"},
            {"id": "n2", "type": "step", "label": "Dispatch Driver"},
        ],
        "edges": [{"id": "e1", "from": "n1", "to": "n2", "label": "Approved"}],
    }
    chart_spec = {
        "type": "bar",
        "title": "Monthly Deliveries",
        "labels": ["Jan", "Feb"],
        "datasets": [{"label": "Completed", "data": [120, 145]}],
    }

    svg = render_workflow_svg(wf_spec)
    assert "<svg " in svg
    assert "Receive Order" in svg and "Dispatch Driver" in svg

    chart_html = render_chart_html_table(chart_spec)
    assert "Monthly Deliveries" in chart_html and "145" in chart_html

    art = _create_article(
        client,
        title="Visual Export Guide",
        slug="visual-export-guide",
        content_md=f"## Process\n\n```workflow\n{json.dumps(wf_spec)}\n```\n\n```chart\n{json.dumps(chart_spec)}\n```\n",
    )

    docx_resp = client.get(f"/api/v1/articles/{art['id']}/export/docx")
    assert docx_resp.status_code == 200, docx_resp.text
    assert docx_resp.content[:2] == b"PK"

    pdf_resp = client.get(f"/api/v1/articles/{art['id']}/export/pdf")
    assert pdf_resp.status_code == 200, pdf_resp.text
    assert pdf_resp.content[:4] == b"%PDF"


def test_schema_impact_read_access_fix_and_diff_upgrades(isolated_env):
    client, db_path = isolated_env
    _login_admin(client)

    # Exact access-mode token check: "READ" must NEVER match write mode!
    assert _is_write_access("READ") is False
    assert _is_write_access("R") is False
    assert _is_write_access("ReadOnly") is False
    assert _is_write_access("W") is True
    assert _is_write_access("WRITE") is True
    assert _is_write_access("MODIFY") is True
    assert _is_write_access("DELETE") is True
    assert _is_write_access("R/W") is True

    snap_v1 = {
        "source_dir": "C:\\Mock\\v1",
        "include_unused": False,
        "include_orphans": False,
        "duration_ms": 50,
        "stats": {"programs_listed": 2, "programs_scanned": 2},
        "tables": [
            {
                "xml_id": 1,
                "name": "Orders",
                "physical_name": "tblOrders",
                "data_source": "MyFlo",
                "folder_name": "Sales",
                "columns": [
                    {"xml_col_id": 1, "ordinal": 1, "name": "ID", "db_column_name": "ID", "data_type": "Numeric", "sql_data_type": "int", "is_pk_xml": True},
                    {"xml_col_id": 2, "ordinal": 2, "name": "Status", "db_column_name": "Status", "data_type": "Alpha", "sql_data_type": "varchar(10)"},
                ],
                "indexes": [
                    {"xml_index_id": 1, "name": "IX_Orders_Status", "is_primary": False, "is_unique": False, "columns": [{"name": "Status"}]},
                ],
            },
            {
                "xml_id": 2,
                "name": "Orders",  # Duplicate logical table name (e.g. ReadOnly alias)
                "physical_name": "tblOrders",
                "data_source": "MyFloReadOnly",
                "folder_name": "Aliases",
                "columns": [
                    {"xml_col_id": 1, "ordinal": 1, "name": "ID", "db_column_name": "ID", "data_type": "Numeric", "sql_data_type": "int"},
                ],
                "indexes": [],
            },
            {
                "xml_id": 3,
                "name": "AuditLog",
                "physical_name": "tblAuditLog",
                "data_source": "MyFlo",
                "folder_name": "System",
                "columns": [
                    {"xml_col_id": 1, "ordinal": 1, "name": "ID", "db_column_name": "ID", "data_type": "Numeric", "sql_data_type": "int"},
                ],
                "indexes": [],
            },
        ],
        "programs": [
            {"program_id": 10, "name": "Order Reader", "folder_name": "Sales", "filename": "Prg_10.xml", "task_type": "O"},
            {"program_id": 99, "name": "Audit Cleaner", "folder_name": "System", "filename": "Prg_99.xml", "task_type": "B"},
        ],
        "links": [],
        "table_usages": [
            {"program_id": 10, "program_name": "Order Reader", "task_path": "1", "table_xml_id": 1, "usage_kind": "main", "access_mode": "READ"},
            {"program_id": 99, "program_name": "Audit Cleaner", "task_path": "1", "table_xml_id": 3, "usage_kind": "main", "access_mode": "W"},
        ],
        "column_usages": [
            {"program_id": 10, "table_xml_id": 1, "col_xml_id": 1, "col_name": "ID", "usage_kinds": ["select"], "access_mode": "R", "task_count": 1},
        ],
        "program_calls": [],
        "program_tasks": [
            {"program_id": 10, "task_isn": 1, "level": 0, "sort_order": 0, "task_path": "1", "description": "Read Orders", "main_table": "Orders", "has_data_source": True, "sql_text": "SELECT [ID], [Status] FROM [tblOrders]"},
            {"program_id": 99, "task_isn": 1, "level": 0, "sort_order": 0, "task_path": "1", "description": "Purge Audit", "main_table": "AuditLog", "has_data_source": True, "sql_text": "DELETE FROM [tblAuditLog] WHERE [ID] < 10"},
        ],
        "warnings": [],
    }

    r_imp = client.post(
        "/api/v1/schema-map/import-json",
        files={"file": ("snap_v1.json", json.dumps(snap_v1).encode("utf-8"), "application/json")},
    )
    assert r_imp.status_code == 200, r_imp.text
    scan_id = r_imp.json()["scan"]["id"]

    with db_session() as conn:
        orders_row = conn.execute(
            "SELECT id FROM schema_tables WHERE scan_id = ? AND xml_id = 1", (scan_id,)
        ).fetchone()
        id_col = conn.execute(
            "SELECT id FROM schema_columns WHERE scan_id = ? AND table_id = ? AND name = 'ID'",
            (scan_id, orders_row["id"]),
        ).fetchone()

        # Table impact: Order Reader uses access_mode="READ", so write_programs must be 0
        t_imp = compute_table_impact(conn, scan_id, int(orders_row["id"]))
        assert t_imp["summary"]["direct_programs"] == 1
        assert t_imp["summary"]["write_programs"] == 0
        assert t_imp["summary"]["read_programs"] == 1
        assert "truncated" in t_imp

        # Column impact on Orders.ID must NOT match unrelated AuditLog SQL task (#99)
        c_imp = compute_column_impact(conn, scan_id, int(orders_row["id"]), int(id_col["id"]))
        sql_pids = {t["program_id"] for t in c_imp["sql_tasks"]}
        assert 10 in sql_pids
        assert 99 not in sql_pids

        # Digest from payload vs DB scan should NOT show spurious nullable diffs or drop duplicate table names
        d_db = build_digest_from_scan(conn, scan_id)
        d_payload = build_digest_from_payload(snap_v1)
        assert len(d_db["tables"]) == 3
        assert len(d_payload["tables"]) == 3
        self_diff = compute_schema_diff(d_payload, d_db)
        assert self_diff["summary"]["columns_modified"] == 0

        # Modified index & modified program detection
        snap_v2 = json.loads(json.dumps(snap_v1))
        snap_v2["tables"][0]["indexes"][0]["is_unique"] = True
        snap_v2["tables"][0]["indexes"][0]["columns"] = [{"name": "Status"}, {"name": "ID"}]
        snap_v2["programs"][0]["name"] = "Order Viewer Renamed"
        d_v2 = build_digest_from_payload(snap_v2)
        diff_12 = compute_schema_diff(d_payload, d_v2)
        assert diff_12["summary"]["indexes_modified"] == 1
        assert diff_12["summary"]["programs_modified"] == 1
        assert "truncated" in diff_12


def test_background_job_exclusive_conflict_and_cancel(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    started = threading.Event()
    release = threading.Event()

    def _slow_worker(conn, report):
        started.set()
        report(25, "working", "Holding exclusive key")
        release.wait(timeout=5)
        return {"ok": True}

    job1 = submit_background_job("test_job", "Exclusive Job 1", None, _slow_worker, exclusive_key="unit_test_excl")
    assert started.wait(timeout=3)

    # Submitting a second job with the same exclusive_key must raise JobConflictError
    conflict_raised = False
    try:
        submit_background_job("test_job", "Exclusive Job 2", None, _slow_worker, exclusive_key="unit_test_excl")
    except JobConflictError:
        conflict_raised = True
    assert conflict_raised

    # Cancel job1 via API
    cancel_resp = client.post(f"/api/v1/jobs/{job1['id']}/cancel")
    assert cancel_resp.status_code == 200, cancel_resp.text
    assert cancel_resp.json()["status"] == "failed"
    assert cancel_resp.json()["stage"] == "cancelled"

    release.set()
    time.sleep(0.1)


def test_subset_delegation_blocks_non_super_admin_privilege_escalation(isolated_env):
    client, db_path = isolated_env
    _login_admin(client)

    # Create a custom non-super-admin access level with users.manage + public audience only
    lvl_resp = client.post(
        "/api/v1/access-levels",
        json={
            "name": "Limited Manager",
            "description": "Can manage public staff only",
            "menus": {"dashboard": True, "articles": True, "settings": True, "schema_map": True},
            "permissions": {"users.manage": True, "articles.create_edit": True},
            "audiences": ["public"],
        },
    )
    assert lvl_resp.status_code in (200, 201), lvl_resp.text
    limited_level_id = lvl_resp.json()["id"]

    # Create a user assigned to Limited Manager
    u_resp = client.post(
        "/api/v1/users",
        json={
            "email": "limited-mgr@example.com",
            "full_name": "Limited Mgr",
            "password": "StrongPassword123!",
            "access_level_id": limited_level_id,
        },
    )
    assert u_resp.status_code in (200, 201), u_resp.text

    # Find Super Admin access level id
    lvls = client.get("/api/v1/access-levels").json()["items"]
    super_lvl = next(l for l in lvls if l.get("is_super_admin"))

    # Switch to Limited Manager session
    client.post("/api/v1/auth/logout")
    _login(client, "limited-mgr@example.com", "StrongPassword123!")

    # Attempting to create a Super Admin user must be blocked with 403
    esc_resp = client.post(
        "/api/v1/users",
        json={
            "email": "evil-super@example.com",
            "full_name": "Evil Super",
            "password": "StrongPassword123!",
            "access_level_id": super_lvl["id"],
        },
    )
    assert esc_resp.status_code == 403, esc_resp.text

    # Limited Manager has schema_map menu but NOT schema_map.scan permission -> diff-upload must return 403
    diff_up = client.post(
        "/api/v1/schema-map/diff-upload",
        files={"file": ("baseline.json", b'{"tables":[]}', "application/json")},
    )
    assert diff_up.status_code == 403, diff_up.text
