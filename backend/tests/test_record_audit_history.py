# Gene - Dec 22, 2026: Tests for field-level audit diffs, per-record history RBAC, privacy scrubbing, and global filters
import os
import secrets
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


def _create_staff(client: TestClient, email: str, password: str, level_slug: str, name: str) -> dict:
    levels = client.get("/api/v1/access-levels").json()["items"]
    lvl = next(item for item in levels if item["slug"] == level_slug)
    resp = client.post(
        "/api/v1/users",
        json={
            "email": email,
            "full_name": name,
            "password": password,
            "role": lvl["base_role"],
            "access_level_id": lvl["id"],
            "is_active": True,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_field_level_diffs_captured_across_entities_and_secrets_redacted(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)

    # 1. Article create, update, status transition, rollback, bulk action
    art_resp = client.post(
        "/api/v1/articles",
        json={
            "title": "Audit Diff Article v1",
            "summary": "Initial summary",
            "audience": "public",
            "doc_type": "user_guide",
            "status": "draft",
            "tags": ["alpha"],
            "content_md": "# Hello\n\nOriginal body text for audit test.",
        },
    )
    assert art_resp.status_code == 201, art_resp.text
    art_id = art_resp.json()["id"]

    upd_resp = client.patch(
        f"/api/v1/articles/{art_id}",
        json={
            "title": "Audit Diff Article v2",
            "summary": "Updated summary",
            "tags": ["alpha", "beta"],
            "content_md": "# Hello\n\nRevised body text with extra details.",
            "change_note": "Refined wording",
        },
    )
    assert upd_resp.status_code == 200, upd_resp.text

    st_resp = client.post(f"/api/v1/articles/{art_id}/status", json={"status": "published"})
    assert st_resp.status_code == 200, st_resp.text

    revs = client.get(f"/api/v1/articles/{art_id}/revisions").json()["items"]
    oldest_rev = min(revs, key=lambda r: r["revision_number"])
    rb_resp = client.post(f"/api/v1/articles/{art_id}/revisions/{oldest_rev['id']}/rollback")
    assert rb_resp.status_code == 200, rb_resp.text

    bulk_resp = client.post(
        "/api/v1/articles/bulk-action",
        json={"article_ids": [art_id], "action": "archive"},
    )
    assert bulk_resp.status_code == 200, bulk_resp.text

    art_hist = client.get(f"/api/v1/audit-logs/record/article/{art_id}")
    assert art_hist.status_code == 200, art_hist.text
    art_data = art_hist.json()
    assert art_data["can_view_global_audit"] is True
    assert art_data["total"] == 5
    actions = [item["action"] for item in art_data["items"]]
    assert actions == ["article.status", "article.rollback", "article.status", "article.update", "article.create"]
    assert "ip_address" in art_data["items"][0]

    # Verify update field diffs
    upd_event = next(i for i in art_data["items"] if i["action"] == "article.update")
    by_field = {c["field"]: c for c in upd_event["changes"]}
    assert by_field["title"]["from"] == "Audit Diff Article v1"
    assert by_field["title"]["to"] == "Audit Diff Article v2"
    assert by_field["summary"]["from"] == "Initial summary"
    assert by_field["summary"]["to"] == "Updated summary"
    assert "beta" in by_field["tags"]["to"]
    assert "chars)" in by_field["content_md"]["to"]

    # Verify global filter returns same record with structured details.changes
    global_resp = client.get(f"/api/v1/audit-logs?entity_type=article&entity_id={art_id}")
    assert global_resp.status_code == 200, global_resp.text
    g_upd = next(i for i in global_resp.json()["items"] if i["action"] == "article.update")
    assert any(c["field"] == "title" for c in g_upd["details"]["changes"])

    # Verify keyset pagination
    p1 = client.get(f"/api/v1/audit-logs/record/article/{art_id}?limit=2").json()
    assert len(p1["items"]) == 2
    assert p1["has_more"] is True
    assert p1["total"] == 5
    p2 = client.get(f"/api/v1/audit-logs/record/article/{art_id}?limit=2&before_id={p1['next_cursor']}").json()
    assert len(p2["items"]) == 2
    assert p2["has_more"] is True
    assert set(i["id"] for i in p1["items"]).isdisjoint(i["id"] for i in p2["items"])

    # 2. Category create + update
    cat_resp = client.post(
        "/api/v1/categories",
        json={"name": "Audit Cat A", "description": "Old desc", "sort_order": 50, "default_audience": "public"},
    )
    assert cat_resp.status_code == 201, cat_resp.text
    cat_id = cat_resp.json()["id"]
    cat_upd = client.patch(f"/api/v1/categories/{cat_id}", json={"name": "Audit Cat B", "sort_order": 20})
    assert cat_upd.status_code == 200, cat_upd.text
    cat_hist = client.get(f"/api/v1/audit-logs/record/category/{cat_id}").json()
    cat_changes = {c["field"]: c for c in cat_hist["items"][0]["changes"]}
    assert cat_changes["name"]["from"] == "Audit Cat A"
    assert cat_changes["name"]["to"] == "Audit Cat B"
    assert cat_changes["sort_order"]["from"] == "50"
    assert cat_changes["sort_order"]["to"] == "20"

    # 3. Staff user update including redacted password change
    secret_pw_1 = "Init_" + secrets.token_urlsafe(10)
    secret_pw_2 = "Next_" + secrets.token_urlsafe(10)
    staff = _create_staff(client, "diff-staff@example.invalid", secret_pw_1, "editor", "Old Name")
    user_upd = client.patch(
        f"/api/v1/users/{staff['id']}",
        json={"full_name": "New Name", "password": secret_pw_2, "is_active": False},
    )
    assert user_upd.status_code == 200, user_upd.text
    u_hist = client.get(f"/api/v1/audit-logs/record/user/{staff['id']}").json()
    u_upd_event = u_hist["items"][0]
    u_changes = {c["field"]: c for c in u_upd_event["changes"]}
    assert u_changes["full_name"] == {"field": "full_name", "label": "Full Name", "from": "Old Name", "to": "New Name"}
    assert u_changes["is_active"]["from"] == "Yes"
    assert u_changes["is_active"]["to"] == "No"
    assert u_changes["password"] == {"field": "password", "label": "Password", "from": "[REDACTED]", "to": "[UPDATED]"}
    assert secret_pw_1 not in str(u_hist)
    assert secret_pw_2 not in str(u_hist)

    # 4. Access level create + update compact bool-map diff
    lvl_resp = client.post(
        "/api/v1/access-levels",
        json={
            "name": "QA Custom",
            "description": "Custom test role",
            "base_role": "support",
            "menus": {"dashboard": True, "articles": True},
            "permissions": {"articles.create_edit": True},
            "audiences": ["public"],
        },
    )
    assert lvl_resp.status_code == 201, lvl_resp.text
    lvl_id = lvl_resp.json()["id"]
    lvl_upd = client.patch(
        f"/api/v1/access-levels/{lvl_id}",
        json={
            "menus": {"dashboard": True, "articles": False, "templates": True},
            "permissions": {"articles.create_edit": True, "articles.publish": True},
        },
    )
    assert lvl_upd.status_code == 200, lvl_upd.text
    lvl_hist = client.get(f"/api/v1/audit-logs/record/access_level/{lvl_id}").json()
    lvl_changes = {c["field"]: c for c in lvl_hist["items"][0]["changes"]}
    assert "-articles" in lvl_changes["menus"]["from"]
    assert "+templates" in lvl_changes["menus"]["to"]
    assert "+articles.publish" in lvl_changes["permissions"]["to"]

    # 5. Settings update queryable via singleton _all
    s_upd = client.patch("/api/v1/settings", json={"site_name": "myFLO Audit Test Site"})
    assert s_upd.status_code == 200, s_upd.text
    s_hist = client.get("/api/v1/audit-logs/record/settings/_all")
    assert s_hist.status_code == 200, s_hist.text
    s_changes = {c["field"]: c for c in s_hist.json()["items"][0]["changes"]}
    assert s_changes["site_name"]["to"] == "myFLO Audit Test Site"

    # 6. Release note create + update
    rn_create = client.post(
        "/api/v1/release-notes",
        json={
            "version": "9.9.9",
            "title": "Audit Test Release",
            "release_date": "2026-12-22",
            "entry_type": "release",
            "summary": "Initial release summary",
            "changes": [{"tag": "feature", "text": "Added history drawer"}],
            "is_pinned": False,
        },
    )
    assert rn_create.status_code == 201, rn_create.text
    rn_id = rn_create.json()["id"]
    rn_upd = client.patch(
        f"/api/v1/release-notes/{rn_id}",
        json={"title": "Audit Test Release Updated", "is_pinned": True},
    )
    assert rn_upd.status_code == 200, rn_upd.text
    rn_hist = client.get(f"/api/v1/audit-logs/record/release_note/{rn_id}").json()
    rn_changes = {c["field"]: c for c in rn_hist["items"][0]["changes"]}
    assert rn_changes["title"]["from"] == "Audit Test Release"
    assert rn_changes["title"]["to"] == "Audit Test Release Updated"
    assert rn_changes["is_pinned"]["from"] == "No"
    assert rn_changes["is_pinned"]["to"] == "Yes"


def test_record_history_rbac_and_privacy_scrubbing(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)

    pw_sup = "Sup_" + secrets.token_urlsafe(10)
    pw_ed = "Ed_" + secrets.token_urlsafe(10)
    pw_dev = "Dev_" + secrets.token_urlsafe(10)
    _create_staff(client, "sup-hist@example.invalid", pw_sup, "support", "Support User")
    _create_staff(client, "ed-hist@example.invalid", pw_ed, "editor", "Editor User")
    _create_staff(client, "dev-hist@example.invalid", pw_dev, "developer", "Dev User")

    pub_art_id = client.post(
        "/api/v1/articles",
        json={"title": "Public Guide", "audience": "public", "status": "draft", "content_md": "Public body"},
    ).json()["id"]
    dev_art_id = client.post(
        "/api/v1/articles",
        json={"title": "Dev Only Guide", "audience": "developer", "status": "draft", "content_md": "Dev body"},
    ).json()["id"]
    rn_id = client.post(
        "/api/v1/release-notes",
        json={"version": "8.8.8", "title": "Internal Dev Note", "release_date": "2026-12-22", "changes": []},
    ).json()["id"]
    lvl_id = client.get("/api/v1/access-levels").json()["items"][0]["id"]
    client.patch("/api/v1/settings", json={"site_name": "RBAC Check Site"})

    # Unauthenticated -> 401
    client.cookies.clear()
    assert client.get(f"/api/v1/audit-logs/record/article/{pub_art_id}").status_code == 401

    # Support user checks
    _login(client, "sup-hist@example.invalid", pw_sup)
    assert client.get("/api/v1/audit-logs/record/unknown_type/1").status_code == 400
    assert client.get(f"/api/v1/audit-logs/record/article/{dev_art_id}").status_code == 403
    assert client.get(f"/api/v1/audit-logs/record/release_note/{rn_id}").status_code == 403
    assert client.get("/api/v1/audit-logs/record/user/1").status_code == 403
    assert client.get(f"/api/v1/audit-logs/record/access_level/{lvl_id}").status_code == 403
    assert client.get("/api/v1/audit-logs/record/settings/_all").status_code == 403

    # Editor user checks: allowed on article, privacy-scrubbed, denied on admin/dev-only entities
    _login(client, "ed-hist@example.invalid", pw_ed)
    ed_art_resp = client.get(f"/api/v1/audit-logs/record/article/{pub_art_id}")
    assert ed_art_resp.status_code == 200, ed_art_resp.text
    ed_payload = ed_art_resp.json()
    assert ed_payload["can_view_global_audit"] is False
    assert ed_payload["items"]
    assert "ip_address" not in ed_payload["items"][0]
    assert "user_agent" not in ed_payload["items"][0]
    assert client.get(f"/api/v1/audit-logs/record/release_note/{rn_id}").status_code == 403
    assert client.get("/api/v1/audit-logs/record/settings/_all").status_code == 403
    assert client.get(f"/api/v1/audit-logs/record/access_level/{lvl_id}").status_code == 403

    # Developer user checks: allowed on release_note and schema_scan_folder, scrubbed if lacking audit.view
    _login(client, "dev-hist@example.invalid", pw_dev)
    dev_rn_resp = client.get(f"/api/v1/audit-logs/record/release_note/{rn_id}")
    assert dev_rn_resp.status_code == 200, dev_rn_resp.text
    assert dev_rn_resp.json()["items"]
    dev_folder_resp = client.get("/api/v1/audit-logs/record/schema_scan_folder/999")
    assert dev_folder_resp.status_code == 200, dev_folder_resp.text
    assert dev_folder_resp.json()["items"] == []
