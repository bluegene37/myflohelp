# Gene - Dec 21, 2026: Tests for Super Admin-only Environment & File Locations settings table and runtime overrides
import os

from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import db_session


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


def _create_user_with_slug(client: TestClient, email: str, password: str, slug: str) -> None:
    levels = client.get("/api/v1/access-levels").json()["items"]
    lvl = next(item for item in levels if item["slug"] == slug)
    resp = client.post(
        "/api/v1/users",
        json={
            "full_name": f"Test {slug}",
            "email": email,
            "password": password,
            "access_level_id": lvl["id"],
        },
    )
    assert resp.status_code in (200, 201), resp.text


def test_env_config_requires_super_admin(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)
    for slug in ("admin", "editor", "support"):
        _create_user_with_slug(client, f"{slug}@example.com", "StrongPass!123", slug)

    for slug in ("admin", "editor", "support"):
        _login(client, f"{slug}@example.com", "StrongPass!123")
        assert client.get("/api/v1/settings/env-config").status_code == 403
        patch_resp = client.patch(
            "/api/v1/settings/env-config",
            json={"overrides": {"MYFLO_STAGING_BANNER_TEXT": "nope"}},
        )
        assert patch_resp.status_code == 403


def test_env_config_masks_secrets_and_rejects_readonly_edits(isolated_env, monkeypatch):
    client, _ = isolated_env
    secret_resend = "re_test_secret_5432"
    secret_smtp = "smtp_super_secret_1111"
    monkeypatch.setenv("RESEND_API_KEY", secret_resend)
    monkeypatch.setenv("MYFLO_SMTP_PASSWORD", secret_smtp)
    get_settings.cache_clear()

    _login_super_admin(client)
    res = client.get("/api/v1/settings/env-config")
    assert res.status_code == 200, res.text
    raw_text = res.text
    assert secret_resend not in raw_text
    assert secret_smtp not in raw_text

    by_key = {item["env_key"]: item for item in res.json()["items"]}
    # Gene - Dec 22, 2026: Confirm retired Gemini env keys are excluded
    assert "GEMINI_API_KEY" not in by_key
    assert "GEMINI_MODEL" not in by_key
    assert by_key["RESEND_API_KEY"]["env_value"] == "...5432"
    assert by_key["MYFLO_SMTP_PASSWORD"]["env_value"] == "...1111"
    assert by_key["MYFLO_JWT_SECRET"]["editable"] is False
    assert by_key["MYFLO_HELP_PORT"]["editable"] is False
    # Gene - Dec, 25, 2026: confirm scanner executable path is read-only (.env only) and email category renamed
    assert by_key["MYFLO_SCHEMA_SCANNER_BIN"]["editable"] is False
    assert by_key["MYFLO_EMAIL_ENABLED"]["category"] == "Email"
    assert all(item["category"] != "AI & Email" for item in res.json()["items"])

    for blocked_key in (
        "RESEND_API_KEY",
        "MYFLO_SMTP_PASSWORD",
        "MYFLO_JWT_SECRET",
        "MYFLO_HELP_PORT",
        "MYFLO_SCHEMA_SCANNER_BIN",
    ):
        resp = client.patch(
            "/api/v1/settings/env-config",
            json={"overrides": {blocked_key: "tampered"}},
        )
        assert resp.status_code == 400, f"{blocked_key} should be rejected"

    with db_session() as conn:
        rows = conn.execute(
            "SELECT key FROM app_settings WHERE key IN ('resend_api_key', 'smtp_password', 'jwt_secret')"
        ).fetchall()
    assert rows == []


def test_env_config_overrides_paths_and_runtime_live_in_production(isolated_env, monkeypatch, tmp_path):
    client, _ = isolated_env
    src_dir = tmp_path / "unipaas_src"
    src_dir.mkdir()
    scanner_bin = tmp_path / "unipaas-scanner.exe"
    scanner_bin.write_bytes(b"fake-bin")
    import_dir = tmp_path / "docs_import"
    import_dir.mkdir()

    monkeypatch.setenv("MYFLO_APP_ENV", "production")
    monkeypatch.setenv("MYFLO_SCHEMA_SCAN_ROOT", "")
    monkeypatch.setenv("MYFLO_UNIPAAS_SOURCE_DIR", "")
    monkeypatch.setenv("MYFLO_IMPORT_SCAN_ROOT", "")
    # Gene - Dec, 25, 2026: configure scanner binary strictly via env var instead of DB override
    monkeypatch.setenv("MYFLO_SCHEMA_SCANNER_BIN", str(scanner_bin))
    get_settings.cache_clear()

    _login_super_admin(client)

    # Before overrides in production, scanning is disabled
    rt_before = client.get("/api/v1/runtime").json()
    assert rt_before["capabilities"]["folder_scan"] is False
    sm_before = client.get("/api/v1/schema-map/summary").json()
    assert sm_before["capabilities"]["local_scan_enabled"] is False

    # Apply live overrides via Super Admin env-config endpoint
    patch_res = client.patch(
        "/api/v1/settings/env-config",
        json={
            "overrides": {
                "MYFLO_SCHEMA_SCAN_ROOT": str(tmp_path),
                "MYFLO_UNIPAAS_SOURCE_DIR": str(src_dir),
                # "MYFLO_SCHEMA_SCANNER_BIN": str(scanner_bin),
                "MYFLO_IMPORT_SCAN_ROOT": str(import_dir),
                "MYFLO_STAGING_BANNER": "true",
                "MYFLO_STAGING_BANNER_TEXT": "Custom Live Notice",
                "MYFLO_RESET_TOKEN_EXPIRE_HOURS": "48",
            }
        },
    )
    assert patch_res.status_code == 200, patch_res.text
    by_key = {item["env_key"]: item for item in patch_res.json()["items"]}
    assert by_key["MYFLO_SCHEMA_SCAN_ROOT"]["source"] == "db"
    assert by_key["MYFLO_SCHEMA_SCAN_ROOT"]["path_exists"] is True
    assert by_key["MYFLO_SCHEMA_SCANNER_BIN"]["source"] == "env"
    assert by_key["MYFLO_SCHEMA_SCANNER_BIN"]["path_exists"] is True

    rt_after = client.get("/api/v1/runtime").json()
    assert rt_after["capabilities"]["folder_scan"] is True
    assert rt_after["staging_banner"]["enabled"] is True
    assert rt_after["staging_banner"]["message"] == "Custom Live Notice"

    sm_after = client.get("/api/v1/schema-map/summary").json()
    assert sm_after["capabilities"]["local_scan_enabled"] is True
    assert sm_after["capabilities"]["scan_root_restricted"] is True
    assert sm_after["capabilities"]["rust_scanner_available"] is True
    assert sm_after["defaults"]["source_dir"] == str(src_dir)

    settings_after = client.get("/api/v1/settings").json()
    assert settings_after["reset_expire_hours"] == 48

    # Clearing overrides restores .env fallback immediately
    reset_res = client.patch(
        "/api/v1/settings/env-config",
        json={
            "overrides": {
                "MYFLO_SCHEMA_SCAN_ROOT": None,
                "MYFLO_UNIPAAS_SOURCE_DIR": "",
                "MYFLO_IMPORT_SCAN_ROOT": None,
                "MYFLO_STAGING_BANNER": None,
                "MYFLO_STAGING_BANNER_TEXT": None,
                "MYFLO_RESET_TOKEN_EXPIRE_HOURS": None,
            }
        },
    )
    assert reset_res.status_code == 200, reset_res.text
    rt_reset = client.get("/api/v1/runtime").json()
    assert rt_reset["capabilities"]["folder_scan"] is False
    assert rt_reset["staging_banner"]["enabled"] is False
    assert client.get("/api/v1/schema-map/summary").json()["capabilities"]["local_scan_enabled"] is False
    assert client.get("/api/v1/settings").json()["reset_expire_hours"] == 24


# Gene - Dec 21, 2026: verify deploy-time default uniPaaS source seeding is idempotent and non-destructive
def test_ensure_default_schema_scan_config_idempotent_and_non_destructive(isolated_env, monkeypatch, tmp_path):
    from app.services.runtime_config import ensure_default_schema_scan_config

    client, _ = isolated_env
    src_dir = tmp_path / "MyFlo" / "source"
    src_dir.mkdir(parents=True)
    other_dir = tmp_path / "Other" / "source"
    other_dir.mkdir(parents=True)

    monkeypatch.setenv("MYFLO_APP_ENV", "production")
    monkeypatch.setenv("MYFLO_SCHEMA_SCAN_ROOT", "")
    monkeypatch.setenv("MYFLO_UNIPAAS_SOURCE_DIR", "")
    monkeypatch.setenv("MYFLO_IMPORT_SCAN_ROOT", "")
    get_settings.cache_clear()

    _login_super_admin(client)
    assert client.get("/api/v1/schema-map/summary").json()["capabilities"]["local_scan_enabled"] is False

    with db_session() as conn:
        first = ensure_default_schema_scan_config(conn, str(src_dir))
    assert first == {
        "updated_scan_root": True,
        "updated_source_dir": True,
        "created_folder": True,
    }

    summary = client.get("/api/v1/schema-map/summary").json()
    assert summary["capabilities"]["local_scan_enabled"] is True
    assert summary["defaults"]["source_dir"] == str(src_dir)

    folders = client.get("/api/v1/schema-map/folders").json()["items"]
    assert len(folders) == 1
    assert folders[0]["name"] == "MyFlo Source XML"
    assert folders[0]["source_dir"] == str(src_dir)
    assert folders[0]["sync_sql"] is False
    assert folders[0]["is_default"] is True

    with db_session() as conn:
        second = ensure_default_schema_scan_config(conn, str(other_dir))
    assert second == {
        "updated_scan_root": False,
        "updated_source_dir": False,
        "created_folder": False,
    }
    assert client.get("/api/v1/schema-map/summary").json()["defaults"]["source_dir"] == str(src_dir)
    assert len(client.get("/api/v1/schema-map/folders").json()["items"]) == 1
