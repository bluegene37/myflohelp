# Gene - Dec, 16, 2026: Tests for release metadata, sign-in diagnostics, templates CRUD, media library, and studio upgrades
import io
import json
import os
from pathlib import Path
import secrets
import sqlite3
from PIL import Image
from fastapi.testclient import TestClient


def _login_admin(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
            "password": os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def test_runtime_exposes_release_and_auth_status(isolated_env):
    client, _ = isolated_env
    # Gene - Dec 16, 2026: Compare against version.json so tests remain valid across auto release bumps
    version_file = Path(__file__).resolve().parents[2] / "version.json"
    expected_version = json.loads(version_file.read_text(encoding="utf-8"))["version"] if version_file.exists() else "1.0.0"

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["release"]["version"] == expected_version

    rt = client.get("/api/v1/runtime")
    assert rt.status_code == 200
    body = rt.json()
    assert body["release"]["version"] == expected_version
    assert "released_at" in body["release"]
    assert body["auth_status"]["has_users"] is True


def test_login_503_when_no_users_and_late_env_seed_on_existing_db(tmp_path: Path, monkeypatch):
    data_dir = tmp_path / "late_seed"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("MYFLO_HELP_DATA_DIR", str(data_dir))
    monkeypatch.setenv("MYFLO_JWT_SECRET", "")
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_EMAIL", "")
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_PASSWORD", "")

    from app.config import get_settings
    from app.database import ensure_database_ready
    from app.rate_limit import reset_all_rate_limiters

    get_settings.cache_clear()
    reset_all_rate_limiters()
    ensure_database_ready()

    from app.main import app

    with TestClient(app) as client:
        rt = client.get("/api/v1/runtime").json()
        assert rt["auth_status"]["has_users"] is False
        assert rt["auth_status"]["ephemeral_jwt_secret"] is True

        # Gene - Dec, 16, 2026: Use runtime-generated placeholder password in test payload
        r_login = client.post(
            "/api/v1/auth/login",
            json={"email": "test-admin@example.invalid", "password": secrets.token_urlsafe(10)},
        )
        assert r_login.status_code == 503
        assert "no active staff accounts" in r_login.json()["detail"].lower()

    # Now configure admin env vars against the already-existing DB and re-initialize
    admin_pw = secrets.token_urlsafe(14)
    monkeypatch.setenv("MYFLO_JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_EMAIL", "late-admin@example.invalid")
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_PASSWORD", admin_pw)
    get_settings.cache_clear()

    from app.init_db import initialize_database

    initialize_database(seed_welcome=True)
    with TestClient(app) as client:
        r_ok = client.post(
            "/api/v1/auth/login",
            json={"email": "late-admin@example.invalid", "password": admin_pw},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["user"]["role"] == "admin"

    get_settings.cache_clear()


def test_templates_crud_duplicate_builtin_guard_and_rbac(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # Built-in templates seeded automatically
    r_list = client.get("/api/v1/templates")
    assert r_list.status_code == 200
    items = r_list.json()["items"]
    assert len(items) >= 9
    builtin_article = next(t for t in items if t["is_builtin"] and t["template_kind"] == "article")
    assert any(t["template_kind"] == "snippet" for t in items)

    # Cannot delete built-in template
    r_del_builtin = client.delete(f"/api/v1/templates/{builtin_article['id']}")
    assert r_del_builtin.status_code == 400

    # Duplicate built-in template into custom copy, edit, and delete
    r_dup = client.post(f"/api/v1/templates/{builtin_article['id']}/duplicate")
    assert r_dup.status_code == 201
    dup_id = r_dup.json()["id"]
    assert r_dup.json()["is_builtin"] is False

    r_patch = client.patch(f"/api/v1/templates/{dup_id}", json={"name": "Custom Onboarding Template"})
    assert r_patch.status_code == 200
    assert r_patch.json()["name"] == "Custom Onboarding Template"

    # Create developer-only template and verify support role cannot see or load it
    r_dev_tpl = client.post(
        "/api/v1/templates",
        json={
            "name": "Dev Internal Template",
            "template_kind": "article",
            "doc_type": "dev_doc",
            "audience": "developer",
            "content_md": "## Dev Spec\n\nDetails.",
        },
    )
    assert r_dev_tpl.status_code == 201
    dev_tpl_id = r_dev_tpl.json()["id"]

    assert client.delete(f"/api/v1/templates/{dup_id}").status_code == 200

    support_pw = f"Tpl_{secrets.token_urlsafe(10)}!1"
    client.post(
        "/api/v1/users",
        json={
            "email": "example_support_tpl",
            "full_name": "Support Tpl",
            "password": support_pw,
            "role": "support",
        },
    )
    client.post("/api/v1/auth/logout")
    assert client.post("/api/v1/auth/login", json={"email": "example_support_tpl", "password": support_pw}).status_code == 200

    sup_list = client.get("/api/v1/templates").json()["items"]
    assert all(t["id"] != dev_tpl_id for t in sup_list)
    assert client.get(f"/api/v1/templates/{dev_tpl_id}").status_code == 403


def test_media_library_usage_alt_update_and_delete_guard(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    buf = io.BytesIO()
    Image.new("RGB", (120, 80), color=(10, 143, 92)).save(buf, format="PNG")
    r_up = client.post("/api/v1/media/upload", files={"file": ("screen-a.png", buf.getvalue(), "image/png")})
    assert r_up.status_code == 200
    media_url = r_up.json()["url"]

    # Reference it in an article
    r_art = client.post(
        "/api/v1/articles",
        json={
            "title": "Media Test Guide",
            "audience": "public",
            "status": "published",
            "content_md": f"## Screen\n\n![Figure 1: Screen A]({media_url})",
        },
    )
    assert r_art.status_code == 201

    media_list = client.get("/api/v1/media").json()["items"]
    asset = next(m for m in media_list if m["url"] == media_url)
    assert asset["usage_count"] == 1
    assert asset["used_in"][0]["title"] == "Media Test Guide"

    # Update alt_text
    r_patch = client.patch(f"/api/v1/media/{asset['id']}", json={"alt_text": "Figure 1: Updated caption"})
    assert r_patch.status_code == 200
    assert r_patch.json()["alt_text"] == "Figure 1: Updated caption"

    # Delete without force fails with 409 when referenced; force=true deletes cleanly
    assert client.delete(f"/api/v1/media/{asset['id']}").status_code == 409
    assert client.delete(f"/api/v1/media/{asset['id']}?force=true").status_code == 200


# Gene - Dec, 19, 2026: cover media category upload, filtering, edits, dedup, delete, and RBAC
def test_media_categories_upload_filter_update_dedup_and_rbac(isolated_env):
    client, data_dir = isolated_env
    _login_admin(client)

    def _png(rgb):
        buf = io.BytesIO()
        Image.new("RGB", (64, 48), color=rgb).save(buf, format="PNG")
        return buf.getvalue()

    cats = {c["slug"]: c for c in client.get("/api/v1/categories").json()["items"]}
    gs = cats["getting-started"]
    billing = cats["billing-invoicing-payments"]
    dev = cats["developer-api-documentation"]

    png_a = _png((10, 143, 92))
    png_b = _png((32, 96, 180))
    png_c = _png((180, 64, 48))
    png_d = _png((120, 48, 160))

    r_a = client.post(
        "/api/v1/media/upload",
        files={"file": ("cat-a.png", png_a, "image/png")},
        data={"category_id": str(gs["id"])},
    )
    assert r_a.status_code == 200, r_a.text
    assert r_a.json()["category_id"] == gs["id"]
    url_a = r_a.json()["url"]

    r_b = client.post(
        "/api/v1/media/upload",
        files={"file": ("cat-b.png", png_b, "image/png")},
    )
    assert r_b.status_code == 200, r_b.text
    assert r_b.json()["category_id"] is None
    url_b = r_b.json()["url"]

    media_dir = data_dir / "media"
    files_before = set(p.name for p in media_dir.iterdir())
    r_bad = client.post(
        "/api/v1/media/upload",
        files={"file": ("cat-c.png", png_c, "image/png")},
        data={"category_id": "999999"},
    )
    assert r_bad.status_code == 400
    assert set(p.name for p in media_dir.iterdir()) == files_before

    items = client.get("/api/v1/media").json()["items"]
    asset_a = next(m for m in items if m["url"] == url_a)
    asset_b = next(m for m in items if m["url"] == url_b)
    assert asset_a["category_id"] == gs["id"]
    assert asset_a["category_name"] == gs["name"]
    assert asset_a["category_slug"] == gs["slug"]
    assert asset_b["category_id"] is None
    assert asset_b["category_name"] is None
    assert asset_b["category_slug"] is None

    by_slug = client.get("/api/v1/media?category=getting-started").json()["items"]
    assert any(m["id"] == asset_a["id"] for m in by_slug)
    assert all(m["id"] != asset_b["id"] for m in by_slug)

    by_id = client.get(f"/api/v1/media?category={gs['id']}").json()["items"]
    assert any(m["id"] == asset_a["id"] for m in by_id)
    assert all(m["id"] != asset_b["id"] for m in by_id)

    uncat = client.get("/api/v1/media?category=uncategorized").json()["items"]
    assert any(m["id"] == asset_b["id"] for m in uncat)
    assert all(m["id"] != asset_a["id"] for m in uncat)

    by_name = client.get("/api/v1/media?q=Getting%20Started").json()["items"]
    assert any(m["id"] == asset_a["id"] for m in by_name)
    assert all(m["id"] != asset_b["id"] for m in by_name)

    r_keep = client.patch(f"/api/v1/media/{asset_a['id']}", json={"alt_text": "Keep cat"})
    assert r_keep.status_code == 200
    assert r_keep.json()["category_id"] == gs["id"]

    r_move = client.patch(f"/api/v1/media/{asset_a['id']}", json={"category_id": billing["id"]})
    assert r_move.status_code == 200
    assert r_move.json()["category_id"] == billing["id"]
    assert r_move.json()["category_slug"] == billing["slug"]

    assert client.patch(f"/api/v1/media/{asset_a['id']}", json={"category_id": 999999}).status_code == 400

    r_clear = client.patch(f"/api/v1/media/{asset_a['id']}", json={"category_id": None})
    assert r_clear.status_code == 200
    assert r_clear.json()["category_id"] is None
    assert r_clear.json()["category_name"] is None

    # Dedup fills an empty category once, then leaves an existing category alone
    r_fill = client.post(
        "/api/v1/media/upload",
        files={"file": ("cat-b-again.png", png_b, "image/png")},
        data={"category_id": str(gs["id"])},
    )
    assert r_fill.status_code == 200
    assert r_fill.json()["category_id"] == gs["id"]

    r_preserve = client.post(
        "/api/v1/media/upload",
        files={"file": ("cat-b-billing.png", png_b, "image/png")},
        data={"category_id": str(billing["id"])},
    )
    assert r_preserve.status_code == 200
    assert r_preserve.json()["category_id"] == gs["id"]

    # Deleting a category keeps the image and clears category_id
    r_tmp_cat = client.post("/api/v1/categories", json={"name": "Temp Media Cat", "default_audience": "public"})
    assert r_tmp_cat.status_code == 201, r_tmp_cat.text
    tmp_cat_id = r_tmp_cat.json()["id"]
    assert client.patch(f"/api/v1/media/{asset_a['id']}", json={"category_id": tmp_cat_id}).status_code == 200
    assert client.delete(f"/api/v1/categories/{tmp_cat_id}").status_code == 200
    after_del = next(m for m in client.get("/api/v1/media").json()["items"] if m["id"] == asset_a["id"])
    assert after_del["category_id"] is None

    # Audience RBAC: support cannot see, edit, upload into, or overwrite developer-only images
    assert client.patch(f"/api/v1/media/{asset_a['id']}", json={"category_id": dev["id"]}).status_code == 200
    support_pw = secrets.token_urlsafe(16)
    r_sup = client.post(
        "/api/v1/users",
        json={
            "email": "example_support_media",
            "full_name": "Support Media",
            "password": support_pw,
            "role": "support",
        },
    )
    assert r_sup.status_code == 201, r_sup.text
    client.post("/api/v1/auth/logout")
    assert client.post("/api/v1/auth/login", json={"email": "example_support_media", "password": support_pw}).status_code == 200

    sup_items = client.get("/api/v1/media").json()["items"]
    assert all(m["id"] != asset_a["id"] for m in sup_items)
    assert any(m["id"] == asset_b["id"] for m in sup_items)

    assert client.post(
        "/api/v1/media/upload",
        files={"file": ("cat-d.png", png_d, "image/png")},
        data={"category_id": str(dev["id"])},
    ).status_code == 403
    assert client.patch(f"/api/v1/media/{asset_a['id']}", json={"alt_text": "Nope"}).status_code == 403
    assert client.patch(f"/api/v1/media/{asset_b['id']}", json={"category_id": dev["id"]}).status_code == 403

    r_sup_dup = client.post(
        "/api/v1/media/upload",
        files={"file": ("cat-a-dup.png", png_a, "image/png")},
        data={"category_id": str(gs["id"])},
    )
    assert r_sup_dup.status_code == 200
    assert r_sup_dup.json()["category_id"] is None

    client.post("/api/v1/auth/logout")
    _login_admin(client)
    rechecked = next(m for m in client.get("/api/v1/media").json()["items"] if m["id"] == asset_a["id"])
    assert rechecked["category_id"] == dev["id"]


def test_media_assets_category_migration_on_legacy_db(tmp_path: Path):
    from app.database import init_schema

    db_file = tmp_path / "legacy.db"
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.execute(
            """
            CREATE TABLE media_assets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sha256 TEXT NOT NULL UNIQUE,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                width INTEGER NOT NULL DEFAULT 0,
                height INTEGER NOT NULL DEFAULT 0,
                size_bytes INTEGER NOT NULL DEFAULT 0,
                storage_path TEXT NOT NULL,
                alt_text TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            INSERT INTO media_assets (sha256, filename, mime_type, storage_path, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("deadbeef", "legacy.png", "image/png", "deadbeef.png", "2026-01-01T00:00:00Z"),
        )
        init_schema(conn)

        cols = {r["name"] for r in conn.execute("PRAGMA table_info(media_assets)").fetchall()}
        indexes = {r["name"] for r in conn.execute("PRAGMA index_list(media_assets)").fetchall()}
        assert "category_id" in cols
        assert "idx_media_assets_category" in indexes
        row = conn.execute("SELECT category_id FROM media_assets WHERE sha256 = 'deadbeef'").fetchone()
        assert row["category_id"] is None
    finally:
        conn.close()


def test_articles_search_duplicate_bulk_and_category_slug_guard(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    a1 = client.post(
        "/api/v1/articles",
        json={"title": "Alpha Dispatch Guide", "audience": "public", "status": "draft", "content_md": "Alpha body"},
    ).json()
    a2 = client.post(
        "/api/v1/articles",
        json={"title": "Beta Billing Guide", "audience": "public", "status": "draft", "content_md": "Beta body"},
    ).json()

    # Keyword filter in GET /api/v1/articles
    filtered = client.get("/api/v1/articles?status=all&q=alpha").json()["items"]
    assert len(filtered) == 1
    assert filtered[0]["id"] == a1["id"]

    # Duplicate article
    dup = client.post(f"/api/v1/articles/{a1['id']}/duplicate")
    assert dup.status_code == 201
    assert dup.json()["status"] == "draft"
    assert "(Copy)" in dup.json()["title"]

    # Bulk publish
    bulk = client.post(
        "/api/v1/articles/bulk-action",
        json={"article_ids": [a1["id"], a2["id"]], "action": "publish"},
    )
    assert bulk.status_code == 200
    assert bulk.json()["updated"] == 2
    assert client.get(f"/api/v1/articles/{a1['id']}?track_view=false").json()["status"] == "published"

    # Category duplicate slug guard on PATCH
    cats = client.get("/api/v1/categories").json()["items"]
    assert len(cats) >= 2
    r_dup_slug = client.patch(f"/api/v1/categories/{cats[1]['id']}", json={"slug": cats[0]["slug"]})
    assert r_dup_slug.status_code == 400


def test_studio_analytics_chart_series_and_role_scope(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    pub = client.post(
        "/api/v1/articles",
        json={
            "title": "Public Scheduler Walkthrough",
            "audience": "public",
            "doc_type": "user_guide",
            "status": "published",
            "content_md": "Scheduler instructions",
        },
    ).json()
    dev = client.post(
        "/api/v1/articles",
        json={
            "title": "Internal Dev Webhook Spec",
            "audience": "developer",
            "doc_type": "dev_doc",
            "status": "published",
            "content_md": "Webhook implementation details",
        },
    ).json()

    # Record a search hit, a search miss, a view, and two ratings (5 and 4)
    client.get("/api/v1/search?q=scheduler")
    client.get("/api/v1/search?q=nonexistentterm999")
    client.get(f"/api/v1/articles/{pub['id']}?track_view=true")
    client.post(f"/api/v1/articles/{pub['id']}/feedback", json={"rating": 5, "helpful": True, "comment": "Great"})
    client.post(f"/api/v1/articles/{pub['id']}/feedback", json={"rating": 4, "helpful": False, "comment": "Ok"})

    res = client.get("/api/v1/studio/analytics?days=7")
    assert res.status_code == 200
    body = res.json()

    assert body["doc_type_counts"].get("user_guide", 0) >= 1
    assert body["total_views"] >= 1
    assert len(body["category_breakdown"]) >= 1
    assert any(a["id"] == pub["id"] for a in body["top_articles"])
    assert any(a["id"] == dev["id"] for a in body["top_articles"])

    assert body["feedback"]["helpful_rate"] == 50.0
    assert body["feedback"]["rating_distribution"]["5"] == 1
    assert body["feedback"]["rating_distribution"]["4"] == 1
    assert set(body["feedback"]["rating_distribution"].keys()) == {"1", "2", "3", "4", "5"}

    trend = body["activity_trend"]
    assert trend["days"] == 7
    assert len(trend["dates"]) == 7
    assert len(trend["searches"]) == 7
    assert len(trend["zero_searches"]) == 7
    assert len(trend["revisions"]) == 7
    assert trend["total_searches"] >= 2
    assert trend["total_zero_searches"] >= 1

    # Support users should not see developer-only guides in top_articles
    sup_email = "example_support@example.com"
    sup_pw = f"Sup_{secrets.token_urlsafe(10)}!9"
    created = client.post(
        "/api/v1/users",
        json={"email": sup_email, "full_name": "Example Support", "password": sup_pw, "role": "support"},
    )
    assert created.status_code == 201
    client.post("/api/v1/auth/logout")
    sup_login = client.post("/api/v1/auth/login", json={"email": sup_email, "password": sup_pw})
    assert sup_login.status_code == 200

    sup_analytics = client.get("/api/v1/studio/analytics?days=14").json()
    assert all(a["id"] != dev["id"] for a in sup_analytics["top_articles"])
