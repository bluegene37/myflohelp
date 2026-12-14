# Gene - Dec 14, 2026: Tests for Vercel serverless entrypoint, staging banner config, demo seeding, and print export fallback
import importlib.util
import os
from pathlib import Path
import secrets
import sqlite3
from fastapi.testclient import TestClient


REPO_ROOT = Path(__file__).resolve().parents[2]


def test_api_index_entrypoint_exposes_app(isolated_env):
    _client, _ = isolated_env
    index_path = REPO_ROOT / "api" / "index.py"
    assert index_path.exists()
    spec = importlib.util.spec_from_file_location("vercel_api_index", index_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, "app")
    assert getattr(mod.app, "title", "") == "myFLO Help Center API"


def test_vercel_config_detection_and_banner_defaults(monkeypatch):
    from app.config import Settings

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("VERCEL_GIT_COMMIT_REF", "staging")
    monkeypatch.setenv("VERCEL_GIT_COMMIT_SHA", "abcdef1234567890")
    monkeypatch.delenv("MYFLO_HELP_DATA_DIR", raising=False)
    monkeypatch.delenv("MYFLO_APP_ENV", raising=False)
    monkeypatch.delenv("MYFLO_STAGING_BANNER", raising=False)
    monkeypatch.delenv("MYFLO_SEED_DEMO_DATA", raising=False)

    s = Settings(_env_file=None)
    assert s.is_vercel is True
    assert s.resolved_app_env == "preview"
    assert s.data_dir == Path("/tmp/myflo-help-data")
    assert s.staging_banner_enabled is True
    assert s.seed_demo_data_enabled is True
    assert s.git_branch == "staging"
    assert s.git_sha == "abcdef1"


def test_runtime_endpoint_and_banner_overrides(isolated_env, monkeypatch):
    client, _ = isolated_env
    from app.config import get_settings

    # Default local/test mode shows staging banner and enables folder scan
    r_default = client.get("/api/v1/runtime")
    assert r_default.status_code == 200
    body = r_default.json()
    assert body["staging_banner"]["enabled"] is True
    assert body["capabilities"]["folder_scan"] is True
    assert body["capabilities"]["docx_export"] is True

    # MYFLO_STAGING_BANNER=false disables banner
    monkeypatch.setenv("MYFLO_STAGING_BANNER", "false")
    get_settings.cache_clear()
    r_disabled = client.get("/api/v1/runtime")
    assert r_disabled.status_code == 200
    assert r_disabled.json()["staging_banner"]["enabled"] is False

    # MYFLO_APP_ENV=production hides banner when explicit flag is unset
    monkeypatch.delenv("MYFLO_STAGING_BANNER", raising=False)
    monkeypatch.setenv("MYFLO_APP_ENV", "production")
    get_settings.cache_clear()
    r_prod = client.get("/api/v1/runtime")
    assert r_prod.status_code == 200
    assert r_prod.json()["environment"] == "production"
    assert r_prod.json()["staging_banner"]["enabled"] is False


def test_vercel_serverless_guards_and_health(isolated_env, monkeypatch):
    client, _ = isolated_env
    from app.config import get_settings

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_ENV", "preview")
    get_settings.cache_clear()

    health = client.get("/api/health")
    assert health.status_code == 200
    h_json = health.json()
    assert h_json["status"] == "ok"
    assert h_json["is_serverless"] is True
    assert h_json["ephemeral_storage"] is True

    runtime = client.get("/api/v1/runtime")
    assert runtime.status_code == 200
    rt_json = runtime.json()
    assert rt_json["is_vercel"] is True
    assert rt_json["capabilities"]["folder_scan"] is False
    assert rt_json["staging_banner"]["enabled"] is True
    assert rt_json["staging_banner"]["label"] == "PREVIEW ENVIRONMENT"

    # Authenticate as admin and verify folder scan is gracefully rejected on Vercel
    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
            "password": os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
        },
    )
    assert login.status_code == 200
    scan = client.post("/api/v1/imports/scan-folder", json={"folder_path": "."})
    assert scan.status_code == 400
    assert "serverless staging" in scan.json()["detail"].lower()


def test_demo_seeding_and_print_export_rbac(tmp_path: Path, monkeypatch):
    data_dir = tmp_path / "demo_data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("MYFLO_HELP_DATA_DIR", str(data_dir))
    monkeypatch.setenv("MYFLO_JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_EMAIL", "test-admin@example.invalid")
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_PASSWORD", secrets.token_urlsafe(16))
    monkeypatch.setenv("MYFLO_SEED_DEMO_DATA", "true")

    from app.config import get_settings

    get_settings.cache_clear()
    from app.init_db import initialize_database

    initialize_database(seed_welcome=True)
    from app.main import app

    with TestClient(app) as client:
        # Public sample guides are visible to anonymous callers
        r_pub = client.get("/api/v1/articles/using-instant-search-and-keyboard-shortcuts")
        assert r_pub.status_code == 200

        # Developer sample guide is blocked from anonymous callers (both API and print export)
        r_dev_anon = client.get("/api/v1/articles/chips-context-api-and-embed-guide")
        assert r_dev_anon.status_code in (401, 403)
        r_print_anon = client.get("/api/v1/articles/chips-context-api-and-embed-guide/export/print")
        assert r_print_anon.status_code in (401, 403)

        # Public print export fallback returns branded HTML with autoprint script
        r_print_pub = client.get("/api/v1/articles/using-instant-search-and-keyboard-shortcuts/export/print?autoprint=1")
        assert r_print_pub.status_code == 200
        assert "text/html" in r_print_pub.headers.get("content-type", "")
        assert "window.print()" in r_print_pub.text
        assert "Using Instant Search" in r_print_pub.text

        # Staff login unlocks seeded internal and developer guides
        login = client.post(
            "/api/v1/auth/login",
            json={
                "email": os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
                "password": os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
            },
        )
        assert login.status_code == 200
        assert client.get("/api/v1/articles/staff-authoring-and-triage-checklist").status_code == 200
        assert client.get("/api/v1/articles/chips-context-api-and-embed-guide/export/print").status_code == 200

    get_settings.cache_clear()


def test_blank_credentials_initialize_cleanly_without_hardcoded_secrets(tmp_path: Path, monkeypatch):
    data_dir = tmp_path / "blank_creds"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("MYFLO_HELP_DATA_DIR", str(data_dir))
    monkeypatch.setenv("MYFLO_JWT_SECRET", "")
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_EMAIL", "")
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_PASSWORD", "")

    from app.config import Settings, get_settings

    s = Settings(_env_file=None)
    assert len(s.myflo_jwt_secret) == 64
    assert s.myflo_default_admin_email == ""
    assert s.myflo_default_admin_password == ""

    get_settings.cache_clear()
    from app.init_db import initialize_database

    initialize_database(seed_welcome=True)
    with sqlite3.connect(str(data_dir / "myflo_help.db")) as conn:
        user_cnt = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        assert user_cnt == 0

    from app.main import app

    with TestClient(app) as client:
        r_home = client.get("/api/v1/articles/welcome-to-myflo-help-center")
        assert r_home.status_code == 200

    get_settings.cache_clear()
