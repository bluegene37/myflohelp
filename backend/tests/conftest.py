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


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("MYFLO_HELP_DATA_DIR", str(data_dir))
    # Gene - Dec 14, 2026: Generate per-session random test credentials instead of hardcoded literals
    monkeypatch.setenv("MYFLO_JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_EMAIL", "test-admin@example.invalid")
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_PASSWORD", secrets.token_urlsafe(16))

    from app.config import get_settings
    from app.rate_limit import reset_all_rate_limiters

    get_settings.cache_clear()
    # Gene - Dec 15, 2026: Reset rate limit buckets between isolated test sessions
    reset_all_rate_limiters()

    from app.init_db import initialize_database
    initialize_database(seed_welcome=True)

    from app.main import app
    with TestClient(app) as client:
        yield client, data_dir

    reset_all_rate_limiters()
    get_settings.cache_clear()
