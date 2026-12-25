# Gene - Dec 12, 2026: Pytest fixtures providing isolated temporary SQLite DB and media storage per test session
import os
from pathlib import Path
import secrets
import sys
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


# Gene - Dec, 25, 2026: forward myflo_help_csrf cookie as X-CSRF-Token on mutations just like browser api.js
class CsrfTestClient(TestClient):
    auto_csrf: bool = True

    def request(self, method: str, url, *args, **kwargs):
        if self.auto_csrf and str(method).upper() in ("POST", "PUT", "PATCH", "DELETE"):
            raw_headers = dict(kwargs.get("headers") or {})
            lower_keys = {str(k).lower() for k in raw_headers}
            if "x-csrf-token" not in lower_keys and "authorization" not in lower_keys:
                csrf_val = self.cookies.get("myflo_help_csrf")
                if csrf_val:
                    raw_headers["X-CSRF-Token"] = csrf_val
                    kwargs["headers"] = raw_headers
        return super().request(method, url, *args, **kwargs)


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("MYFLO_HELP_DATA_DIR", str(data_dir))
    # Gene - Dec 14, 2026: Generate per-session random test credentials instead of hardcoded literals
    monkeypatch.setenv("MYFLO_JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_EMAIL", "test-admin@example.invalid")
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_PASSWORD", secrets.token_urlsafe(16))

    # Gene - Dec 18, 2026: Isolate tests from local .env credentials and mail settings
    for var in (
        "RESEND_API_KEY",
        "MYFLO_RESEND_WEBHOOK_SECRET",
        "MYFLO_PUBLIC_BASE_URL",
        "MYFLO_EMAIL_PROVIDER",
        "MYFLO_SMTP_HOST",
        "MYFLO_SMTP_USERNAME",
        "MYFLO_SMTP_PASSWORD",
        "MYFLO_SMTP_FROM_EMAIL",
        "MYFLO_SMTP_FROM_NAME",
        "MYFLO_MANDRILL_SUBACCOUNT",
    ):
        monkeypatch.setenv(var, "")
    monkeypatch.setenv("MYFLO_SMTP_PORT", "587")
    monkeypatch.setenv("MYFLO_SMTP_USE_TLS", "true")
    monkeypatch.setenv("MYFLO_SMTP_USE_SSL", "false")
    monkeypatch.setenv("MYFLO_EMAIL_ENABLED", "true")

    from app.config import get_settings
    from app.rate_limit import reset_all_rate_limiters

    get_settings.cache_clear()
    # Gene - Dec 15, 2026: Reset rate limit buckets between isolated test sessions
    reset_all_rate_limiters()

    from app.init_db import initialize_database
    initialize_database(seed_welcome=True)

    from app.main import app
    # with TestClient(app) as client:
    #     yield client, data_dir
    with CsrfTestClient(app) as client:
        yield client, data_dir

    reset_all_rate_limiters()
    get_settings.cache_clear()
