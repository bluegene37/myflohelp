# Gene - Dec 22, 2026: Tests for developer and admin only Release Notes & Changelog
import json
import os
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


def _create_user_with_level(client: TestClient, email: str, password: str, level_slug: str, name: str):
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


def test_release_notes_rbac_defaults_and_non_destructive_backfill(isolated_env):
    from app.database import db_session
    from app.init_db import initialize_database

    client, _ = isolated_env
    _login_super_admin(client)

    levels = {item["slug"]: item for item in client.get("/api/v1/access-levels").json()["items"]}
    for slug in ("super_admin", "admin", "developer"):
        assert levels[slug]["menus"].get("release_notes") is True
        assert levels[slug]["permissions"].get("release_notes.manage") is True
    for slug in ("editor", "support"):
        assert levels[slug]["menus"].get("release_notes") is False
        assert levels[slug]["permissions"].get("release_notes.manage") is False

    # Simulate legacy DB: remove keys from developer, set explicit False on admin
    with db_session() as conn:
        dev_row = conn.execute("SELECT id, menus_json, permissions_json FROM access_levels WHERE slug = 'developer'").fetchone()
        dev_m = json.loads(dev_row["menus_json"])
        dev_p = json.loads(dev_row["permissions_json"])
        dev_m.pop("release_notes", None)
        dev_p.pop("release_notes.manage", None)
        conn.execute(
            "UPDATE access_levels SET menus_json = ?, permissions_json = ? WHERE id = ?",
            (json.dumps(dev_m), json.dumps(dev_p), dev_row["id"]),
        )

        adm_row = conn.execute("SELECT id, menus_json, permissions_json FROM access_levels WHERE slug = 'admin'").fetchone()
        adm_m = json.loads(adm_row["menus_json"])
        adm_p = json.loads(adm_row["permissions_json"])
        adm_m["release_notes"] = False
        adm_p["release_notes.manage"] = False
        conn.execute(
            "UPDATE access_levels SET menus_json = ?, permissions_json = ? WHERE id = ?",
            (json.dumps(adm_m), json.dumps(adm_p), adm_row["id"]),
        )

    initialize_database(seed_welcome=False)

    refreshed = {item["slug"]: item for item in client.get("/api/v1/access-levels").json()["items"]}
    assert refreshed["developer"]["menus"].get("release_notes") is True
    assert refreshed["developer"]["permissions"].get("release_notes.manage") is True
    assert refreshed["admin"]["menus"].get("release_notes") is False
    assert refreshed["admin"]["permissions"].get("release_notes.manage") is False


def test_release_notes_access_control_crud_override_and_isolation(isolated_env):
    from app.database import db_session

    client, _ = isolated_env

    # Unauthenticated visitor gets 401
    client.cookies.clear()
    assert client.get("/api/v1/release-notes").status_code == 401
    assert client.get("/api/v1/release-notes/export.md").status_code == 401

    _login_super_admin(client)
    _create_user_with_level(client, "dev@example.com", "DevPass123!", "developer", "Dev User")
    _create_user_with_level(client, "editor@example.com", "EditPass123!", "editor", "Editor User")
    _create_user_with_level(client, "support@example.com", "SuppPass123!", "support", "Support User")

    # Create a read-only custom access level with menu enabled but manage disabled
    ro_lvl = client.post(
        "/api/v1/access-levels",
        json={
            "name": "Release Viewer",
            "base_role": "developer",
            "menus": {"dashboard": True, "release_notes": True},
            "permissions": {"release_notes.manage": False},
            "audiences": ["public", "developer"],
        },
    )
    assert ro_lvl.status_code == 201, ro_lvl.text
    client.post(
        "/api/v1/users",
        json={
            "email": "viewer@example.com",
            "full_name": "Viewer User",
            "password": "ViewPass123!",
            "role": "developer",
            "access_level_id": ro_lvl.json()["id"],
            "is_active": True,
        },
    )

    # Editor and Support get 403 on every endpoint
    for creds in (("editor@example.com", "EditPass123!"), ("support@example.com", "SuppPass123!")):
        _login(client, *creds)
        assert client.get("/api/v1/release-notes").status_code == 403
        assert client.get("/api/v1/release-notes/export.md").status_code == 403
        assert client.post("/api/v1/release-notes", json={"version": "9.9.9", "title": "Blocked"}).status_code == 403

    # Read-only viewer can read/export but cannot mutate
    _login(client, "viewer@example.com", "ViewPass123!")
    ro_list = client.get("/api/v1/release-notes")
    assert ro_list.status_code == 200
    assert ro_list.json()["can_manage"] is False
    assert ro_list.json()["all_total"] >= 10
    assert client.post("/api/v1/release-notes", json={"version": "9.9.9", "title": "Denied"}).status_code == 403

    # Developer can read, create, edit, customize shipped version, revert, and export
    _login(client, "dev@example.com", "DevPass123!")
    dev_list = client.get("/api/v1/release-notes")
    assert dev_list.status_code == 200
    payload = dev_list.json()
    assert payload["can_manage"] is True
    assert "current_release" in payload
    assert "feature" in payload["tag_counts"]

    # Create a custom team note with a single unique token (no underscores, to avoid FTS OR-fallback on common words)
    unique_marker = "ZXQ981DEVNOTE77"
    created_resp = client.post(
        "/api/v1/release-notes",
        json={
            "version": "1.9.0",
            "title": "Internal DB Maintenance",
            "release_date": "2026-12-22",
            "commit_sha": "deadbee",
            "entry_type": "infra",
            "summary": unique_marker,
            "deploy_notes": "Restart service after updating .env.",
            "is_pinned": True,
            "changes": [{"tag": "infra", "text": "Rotated local backup folder."}],
        },
    )
    assert created_resp.status_code == 201, created_resp.text
    note_id = created_resp.json()["id"]
    assert created_resp.json()["source"] == "studio"
    assert created_resp.json()["overrides_git"] is False

    # Update note
    patched = client.patch(
        f"/api/v1/release-notes/{note_id}",
        json={"title": "Updated DB Maintenance", "is_pinned": False},
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Updated DB Maintenance"
    assert patched.json()["is_pinned"] is False

    # Export markdown includes custom note
    exp = client.get("/api/v1/release-notes/export.md")
    assert exp.status_code == 200
    assert "text/markdown" in exp.headers.get("content-type", "")
    assert unique_marker in exp.text

    # Customizing shipped 1.2.19 overrides git entry without duplicating version 1.2.19
    override_resp = client.post(
        "/api/v1/release-notes",
        json={
            "version": "1.2.19",
            "title": "Custom 1.2.19 Summary",
            "release_date": "2026-12-22",
            "entry_type": "release",
            "summary": "Team-edited note for 1.2.19.",
            "changes": [{"tag": "feature", "text": "Override entry."}],
        },
    )
    assert override_resp.status_code == 201
    override_id = override_resp.json()["id"]
    assert override_resp.json()["overrides_git"] is True

    after_override = client.get("/api/v1/release-notes").json()["items"]
    matches_1219 = [i for i in after_override if i["version"] == "1.2.19"]
    assert len(matches_1219) == 1
    assert matches_1219[0]["source"] == "studio"
    assert matches_1219[0]["overrides_git"] is True

    # Deleting override cleanly restores shipped git 1.2.19 entry
    del_override = client.delete(f"/api/v1/release-notes/{override_id}")
    assert del_override.status_code == 200
    after_revert = client.get("/api/v1/release-notes").json()["items"]
    reverted_1219 = [i for i in after_revert if i["version"] == "1.2.19"]
    assert len(reverted_1219) == 1
    assert reverted_1219[0]["source"] == "git"

    # Confirm internal release notes never leak into public search or search index
    client.cookies.clear()
    pub_search = client.get(f"/api/v1/search?q={unique_marker}")
    assert pub_search.status_code == 200
    assert pub_search.json()["total"] == 0
    pub_idx = client.get("/api/v1/search/index").json()["items"]
    assert all(unique_marker not in json.dumps(item) for item in pub_idx)

    # Audit log captured create/update/delete events
    with db_session() as conn:
        actions = {
            r[0]
            for r in conn.execute(
                "SELECT action FROM audit_logs WHERE entity_type = 'release_note'"
            ).fetchall()
        }
    assert {"release_note.create", "release_note.update", "release_note.delete"}.issubset(actions)
