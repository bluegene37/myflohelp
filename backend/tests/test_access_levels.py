# Gene - Dec, 16, 2026: Tests for customizable access levels, menu visibility, and Super Admin user deletion guards
import os
from pathlib import Path
import secrets
import sqlite3


def _login(client, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _login_super_admin(client):
    res = _login(
        client,
        os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
        os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
    )
    assert res.status_code == 200, res.text
    return res.json()["user"]


def test_super_admin_exclusive_user_delete_and_rbac_lock(isolated_env):
    client, _ = isolated_env
    super_admin = _login_super_admin(client)
    assert super_admin["is_super_admin"] is True
    assert super_admin["access_level_slug"] == "super_admin"
    assert super_admin["menus"]["access_levels"] is True
    assert super_admin["permissions"]["users.delete"] is True

    # Load seeded system access levels
    levels_res = client.get("/api/v1/access-levels")
    assert levels_res.status_code == 200
    levels = {l["slug"]: l for l in levels_res.json()["items"]}
    assert {"super_admin", "admin", "editor", "developer", "support"} <= set(levels.keys())

    # Attempting to turn on users.delete or access.manage on non-super-admin levels gets stripped by backend
    patch_dev = client.patch(
        f"/api/v1/access-levels/{levels['developer']['id']}",
        json={
            "menus": {**levels["developer"]["menus"], "access_levels": True},
            "permissions": {**levels["developer"]["permissions"], "users.delete": True, "access.manage": True},
        },
    )
    assert patch_dev.status_code == 200
    assert patch_dev.json()["menus"]["access_levels"] is False
    assert patch_dev.json()["permissions"]["users.delete"] is False
    assert patch_dev.json()["permissions"]["access.manage"] is False

    # Cannot edit locked super_admin level or delete system level
    assert (
        client.patch(
            f"/api/v1/access-levels/{levels['super_admin']['id']}",
            json={"name": "Unlocked"},
        ).status_code
        == 400
    )
    assert client.delete(f"/api/v1/access-levels/{levels['support']['id']}").status_code == 400

    # Create standard Admin, Developer, and Support users
    dev_pw = f"Dev_{secrets.token_urlsafe(8)}!1"
    sup_pw = f"Sup_{secrets.token_urlsafe(8)}!1"
    adm_pw = f"Adm_{secrets.token_urlsafe(8)}!1"

    dev_user = client.post(
        "/api/v1/users",
        json={"email": "dev_user@example.invalid", "full_name": "Dev User", "password": dev_pw, "role": "developer"},
    ).json()
    sup_user = client.post(
        "/api/v1/users",
        json={"email": "sup_user@example.invalid", "full_name": "Sup User", "password": sup_pw, "role": "support"},
    ).json()
    std_admin = client.post(
        "/api/v1/users",
        json={
            "email": "ops_admin@example.invalid",
            "full_name": "Ops Admin",
            "password": adm_pw,
            "role": "admin",
            "access_level_id": levels["admin"]["id"],
        },
    ).json()
    assert std_admin["is_super_admin"] is False

    # Developer cannot delete users, manage access levels, or access settings
    client.post("/api/v1/auth/logout")
    r_dev_login = _login(client, dev_user["email"], dev_pw)
    assert r_dev_login.status_code == 200
    assert r_dev_login.json()["user"]["permissions"]["users.delete"] is False
    assert client.delete(f"/api/v1/users/{sup_user['id']}").status_code == 403
    assert client.post("/api/v1/access-levels", json={"name": "Illegal Tier", "base_role": "support"}).status_code == 403
    assert client.get("/api/v1/users").status_code == 403

    # Support cannot delete users or access settings
    client.post("/api/v1/auth/logout")
    assert _login(client, sup_user["email"], sup_pw).status_code == 200
    assert client.delete(f"/api/v1/users/{dev_user['id']}").status_code == 403
    assert client.get("/api/v1/settings").status_code == 403

    # Standard Admin (non-super) can edit settings/create users, CANNOT delete users, escalate to Super Admin, or edit Super Admin
    client.post("/api/v1/auth/logout")
    r_adm_login = _login(client, std_admin["email"], adm_pw)
    assert r_adm_login.status_code == 200
    assert r_adm_login.json()["user"]["is_super_admin"] is False
    assert r_adm_login.json()["user"]["permissions"]["users.delete"] is False
    assert client.delete(f"/api/v1/users/{sup_user['id']}").status_code == 403
    assert client.patch(f"/api/v1/users/{super_admin['id']}", json={"full_name": "Hijack"}).status_code == 403
    assert (
        client.patch(
            f"/api/v1/users/{sup_user['id']}",
            json={"access_level_id": levels["super_admin"]["id"]},
        ).status_code
        == 403
    )
    assert client.post("/api/v1/access-levels", json={"name": "Sub Admin Tier", "base_role": "admin"}).status_code == 403

    # Super Admin CAN delete non-self users cleanly, and cannot self-delete
    client.post("/api/v1/auth/logout")
    _login_super_admin(client)
    assert client.delete(f"/api/v1/users/{super_admin['id']}").status_code == 400
    assert client.delete(f"/api/v1/users/{std_admin['id']}").status_code == 200


def test_custom_access_level_menus_and_permissions_enforcement(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)

    levels = {l["slug"]: l for l in client.get("/api/v1/access-levels").json()["items"]}

    # Create custom access level without triage menu, but allowing developer audience & articles.delete
    created = client.post(
        "/api/v1/access-levels",
        json={
            "name": "QA Lead",
            "description": "Can test dev docs and clean up drafts, no triage menu.",
            "base_role": "support",
            "menus": {"dashboard": True, "triage": False, "articles": True},
            "permissions": {"articles.create_edit": True, "articles.publish": True, "articles.delete": True},
            "audiences": ["public", "internal", "developer"],
        },
    )
    assert created.status_code == 201, created.text
    qa_lvl = created.json()

    # Create user assigned to custom QA Lead level
    qa_pw = f"Qa_{secrets.token_urlsafe(8)}!1"
    qa_user = client.post(
        "/api/v1/users",
        json={
            "email": "qa_lead@example.invalid",
            "full_name": "QA Lead User",
            "password": qa_pw,
            "role": "support",
            "access_level_id": qa_lvl["id"],
        },
    ).json()
    assert qa_user["access_level_name"] == "QA Lead"

    # Assigned level cannot be deleted while in use (409)
    assert client.delete(f"/api/v1/access-levels/{qa_lvl['id']}").status_code == 409

    # Sign in as QA Lead and check toggled menus & permissions
    client.post("/api/v1/auth/logout")
    login_data = _login(client, "qa_lead@example.invalid", qa_pw).json()["user"]
    assert login_data["menus"]["triage"] is False
    assert login_data["menus"]["articles"] is True
    assert login_data["permissions"]["articles.delete"] is True
    assert "developer" in login_data["audiences"]

    # Triage menu OFF -> 403 on triage listing
    assert client.get("/api/v1/imports/triage").status_code == 403

    # Developer audience ON + articles.delete ON -> can create and delete a developer doc
    dev_art = client.post(
        "/api/v1/articles",
        json={"title": "QA Dev Spec", "audience": "developer", "doc_type": "dev_doc", "status": "published", "content_md": "QA"},
    )
    assert dev_art.status_code == 201
    assert client.delete(f"/api/v1/articles/{dev_art.json()['id']}").status_code == 200

    # Reassign user back to Support and delete custom level
    client.post("/api/v1/auth/logout")
    _login_super_admin(client)
    assert (
        client.patch(
            f"/api/v1/users/{qa_user['id']}",
            json={"access_level_id": levels["support"]["id"]},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/v1/access-levels/{qa_lvl['id']}").status_code == 200


def test_legacy_db_upgrade_adds_access_level_id_and_backfills(tmp_path: Path, monkeypatch):
    data_dir = tmp_path / "legacy_upgrade"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_file = data_dir / "myflo_help.db"

    # Build a legacy users table without access_level_id
    conn = sqlite3.connect(str(db_file))
    conn.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'editor',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            last_login_at TEXT
        );
        INSERT INTO users (email, full_name, password_hash, role, is_active, created_at)
        VALUES
            ('legacy-admin@example.invalid', 'Legacy Admin', 'x', 'admin', 1, '2026-01-01T00:00:00Z'),
            ('legacy-dev@example.invalid', 'Legacy Dev', 'x', 'developer', 1, '2026-01-01T00:00:00Z'),
            ('legacy-sup@example.invalid', 'Legacy Support', 'x', 'support', 1, '2026-01-01T00:00:00Z');
        """
    )
    conn.commit()
    conn.close()

    monkeypatch.setenv("MYFLO_HELP_DATA_DIR", str(data_dir))
    monkeypatch.setenv("MYFLO_APP_ENV", "development")

    from app.config import get_settings
    from app.init_db import initialize_database

    get_settings.cache_clear()
    initialize_database(seed_welcome=False)

    upgraded = sqlite3.connect(str(db_file))
    upgraded.row_factory = sqlite3.Row
    rows = {
        r["email"]: r["slug"]
        for r in upgraded.execute(
            "SELECT u.email, l.slug FROM users u JOIN access_levels l ON l.id = u.access_level_id"
        ).fetchall()
    }
    upgraded.close()
    get_settings.cache_clear()

    assert rows["legacy-admin@example.invalid"] == "super_admin"
    assert rows["legacy-dev@example.invalid"] == "developer"
    assert rows["legacy-sup@example.invalid"] == "support"
