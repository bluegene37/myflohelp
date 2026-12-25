# Gene - Dec, 25, 2026: Phase 3 backend tests for optimistic locking, scheduled publish, content health, and needs-review filtering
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


def test_optimistic_locking_returns_409_on_stale_version(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    cats = client.get("/api/v1/categories").json()["items"]
    created = client.post(
        "/api/v1/articles",
        json={
            "title": "Concurrency Test Guide",
            "summary": "Initial summary",
            "category_id": cats[0]["id"],
            "audience": "public",
            "status": "draft",
            "content_md": "# Initial\n\nBody v1.",
        },
    )
    assert created.status_code == 201, created.text
    art = created.json()
    assert art["edit_version"] == 1

    # First editor saves with expected_version=1 -> succeeds and bumps edit_version to 2
    upd1 = client.patch(
        f"/api/v1/articles/{art['id']}",
        json={"summary": "Editor A update", "expected_version": 1},
    )
    assert upd1.status_code == 200, upd1.text
    assert upd1.json()["edit_version"] == 2

    # Second editor saves with stale expected_version=1 -> 409 Conflict
    upd2 = client.patch(
        f"/api/v1/articles/{art['id']}",
        json={"summary": "Editor B stale update", "expected_version": 1},
    )
    assert upd2.status_code == 409, upd2.text
    detail = upd2.json()["detail"]
    assert "conflict" in str(detail).lower() or "version" in str(detail).lower()

    # Force overwrite without expected_version (or with latest expected_version=2) succeeds -> version 3
    upd3 = client.patch(
        f"/api/v1/articles/{art['id']}",
        json={"summary": "Editor B merged update", "expected_version": 2},
    )
    assert upd3.status_code == 200
    assert upd3.json()["edit_version"] == 3


def test_scheduled_publish_promotes_due_articles_automatically(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    cats = client.get("/api/v1/categories").json()["items"]
    # Past scheduled timestamp -> should auto-promote to published
    due = client.post(
        "/api/v1/articles",
        json={
            "title": "Scheduled Launch Guide",
            "summary": "Auto-published guide",
            "category_id": cats[0]["id"],
            "audience": "public",
            "status": "draft",
            "scheduled_publish_at": "2020-01-01T00:00:00Z",
            "content_md": "# Scheduled Launch\n\nAuto publish works.",
        },
    )
    assert due.status_code == 201, due.text
    slug = due.json()["slug"]

    # Future scheduled timestamp -> stays draft
    future = client.post(
        "/api/v1/articles",
        json={
            "title": "Future Release Guide",
            "summary": "Not due yet",
            "category_id": cats[0]["id"],
            "audience": "public",
            "status": "draft",
            "scheduled_publish_at": "2099-12-31T23:59:00Z",
            "content_md": "# Future\n\nStill draft.",
        },
    )
    assert future.status_code == 201
    future_slug = future.json()["slug"]

    # Public visitor can now read the due guide directly and find it in search, while future stays hidden
    client.cookies.clear()
    pub_due = client.get(f"/api/v1/articles/{slug}")
    assert pub_due.status_code == 200, pub_due.text
    assert pub_due.json()["status"] == "published"
    assert pub_due.json()["scheduled_publish_at"] is None

    pub_future = client.get(f"/api/v1/articles/{future_slug}")
    assert pub_future.status_code == 401


def test_content_health_detects_broken_links_missing_media_and_overdue_reviews(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    cats = client.get("/api/v1/categories").json()["items"]
    art = client.post(
        "/api/v1/articles",
        json={
            "title": "Broken Links Audit Target",
            "summary": "",
            "category_id": cats[0]["id"],
            "audience": "public",
            "status": "published",
            "review_due_at": "2020-05-01",
            "content_md": (
                "# Audit\n\n"
                "See [Valid](/docs/welcome-to-myflo-help-center) and [Broken](/docs/does-not-exist-xyz).\n\n"
                "![Missing Shot](/media/missing_hash_999.webp)\n"
            ),
        },
    )
    assert art.status_code == 201, art.text
    art_id = art.json()["id"]

    # Live check endpoint for editor pre-publish check
    check = client.post(
        "/api/v1/articles/check-health",
        json={
            "title": "Draft Check",
            "summary": "",
            "content_md": "Link [Bad](/docs/no-such-slug) and ![Img](/media/nope.png)",
            "review_due_at": "2020-05-01",
        },
    )
    assert check.status_code == 200, check.text
    chk = check.json()
    assert "no-such-slug" in chk["broken_doc_links"]
    assert "nope.png" in chk["missing_media"]
    assert chk["missing_summary"] is True
    assert chk["review_overdue"] is True

    # Studio-wide content health report
    report = client.get("/api/v1/studio/content-health")
    assert report.status_code == 200, report.text
    rep = report.json()
    assert rep["summary"]["broken_links_articles"] >= 1
    assert rep["summary"]["missing_media_articles"] >= 1
    assert rep["summary"]["overdue_review_articles"] >= 1

    # Needs-review filter on /api/v1/articles
    due_list = client.get("/api/v1/articles?status=all&needs_review=true")
    assert due_list.status_code == 200
    assert any(item["id"] == art_id for item in due_list.json()["items"])
