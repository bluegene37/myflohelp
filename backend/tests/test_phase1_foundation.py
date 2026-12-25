# Gene - Dec, 25, 2026: Phase 1 tests for CSRF, magic-byte validation, backup integrity, ETag caching, background jobs, and system health
import io
import os
import time
import zipfile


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


def test_csrf_cookie_issued_and_enforced(isolated_env):
    client, _ = isolated_env
    login_resp = _login_admin(client)
    assert "myflo_help_csrf" in client.cookies
    token = login_resp.json()["access_token"]

    # Disable automatic header forwarding to simulate a cross-site request
    client.auto_csrf = False
    missing_hdr = client.post(
        "/api/v1/categories",
        json={"name": "Blocked Category", "description": "no csrf"},
    )
    assert missing_hdr.status_code == 403

    bad_hdr = client.post(
        "/api/v1/categories",
        json={"name": "Blocked Category 2", "description": "wrong csrf"},
        headers={"X-CSRF-Token": "wrong-token"},
    )
    assert bad_hdr.status_code == 403

    cross_site = client.post(
        "/api/v1/categories",
        json={"name": "Cross Site", "description": "bad sec-fetch-site"},
        headers={
            "X-CSRF-Token": client.cookies["myflo_help_csrf"],
            "Sec-Fetch-Site": "cross-site",
        },
    )
    assert cross_site.status_code == 403

    bad_origin = client.post(
        "/api/v1/categories",
        json={"name": "Bad Origin", "description": "evil origin"},
        headers={
            "X-CSRF-Token": client.cookies["myflo_help_csrf"],
            "Origin": "https://evil.example.com",
        },
    )
    assert bad_origin.status_code == 403

    # Matching CSRF header succeeds
    ok_resp = client.post(
        "/api/v1/categories",
        json={"name": "Allowed Category", "description": "valid csrf"},
        headers={"X-CSRF-Token": client.cookies["myflo_help_csrf"]},
    )
    assert ok_resp.status_code == 201

    # Public article feedback stays exempt from CSRF even with a session cookie
    pub_art = client.get("/api/v1/articles/welcome-to-myflo-help-center?track_view=false").json()
    fb_resp = client.post(
        f"/api/v1/articles/{pub_art['id']}/feedback",
        json={"rating": 5, "helpful": True, "comment": "Great guide"},
    )
    assert fb_resp.status_code == 201

    # Bearer token clients are exempt from cookie CSRF checks
    client.cookies.clear()
    bearer_resp = client.post(
        "/api/v1/categories",
        json={"name": "Bearer Category", "description": "bearer auth"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert bearer_resp.status_code == 201


def test_csrf_backfilled_on_auth_me(isolated_env):
    client, _ = isolated_env
    _login_admin(client)
    client.cookies.delete("myflo_help_csrf")
    assert "myflo_help_csrf" not in client.cookies

    me_resp = client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["authenticated"] is True
    assert "myflo_help_csrf" in client.cookies


def test_import_rejects_spoofed_magic_bytes(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # Disguised executable bytes named .docx
    resp_docx = client.post(
        "/api/v1/imports/upload",
        files=[("files", ("fake.docx", b"MZ\x90\x00not-a-zip-docx", "application/octet-stream"))],
    )
    assert resp_docx.status_code == 400
    assert "signature" in resp_docx.text.lower() or "invalid" in resp_docx.text.lower()

    # Disguised HTML named .pdf
    resp_pdf = client.post(
        "/api/v1/imports/upload",
        files=[("files", ("fake.pdf", b"<html>not a pdf</html>", "application/pdf"))],
    )
    assert resp_pdf.status_code == 400

    # Disguised text named .zip
    resp_zip = client.post(
        "/api/v1/imports/upload",
        files=[("files", ("fake.zip", b"NOTAZIP12345", "application/zip"))],
    )
    assert resp_zip.status_code == 400

    # Binary NUL bytes disguised as .md
    resp_bin_md = client.post(
        "/api/v1/imports/upload",
        files=[("files", ("binary.md", b"# fake\x00\x01\x02binary", "text/markdown"))],
    )
    assert resp_bin_md.status_code == 400

    # Valid markdown still imports cleanly
    resp_md = client.post(
        "/api/v1/imports/upload",
        files=[("files", ("guide.md", b"# Real Guide\n\nSome steps.\n", "text/markdown"))],
    )
    assert resp_md.status_code == 200
    assert resp_md.json()["processed_files"] == 1


def test_backup_runs_integrity_check_and_aborts_on_failure(isolated_env, monkeypatch):
    client, _ = isolated_env
    _login_admin(client)

    ok_resp = client.get("/api/v1/studio/backup")
    assert ok_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(ok_resp.content)) as zf:
        assert "data/myflo_help.db" in zf.namelist()

    # Simulate integrity_check failure
    from app.routers import feedback_settings as fs_mod

    monkeypatch.setattr(fs_mod, "verify_sqlite_integrity", lambda conn, quick=False: (False, "corrupt page 4"))
    fail_resp = client.get("/api/v1/studio/backup")
    assert fail_resp.status_code == 500
    assert "integrity" in fail_resp.text.lower()


def test_etag_and_304_on_hot_read_routes(isolated_env):
    client, _ = isolated_env

    # 1. Categories
    cat1 = client.get("/api/v1/categories")
    assert cat1.status_code == 200
    cat_etag = cat1.headers.get("etag")
    assert cat_etag and cat_etag.startswith('W/"')
    assert "Cookie" in (cat1.headers.get("vary") or "")
    cat_304 = client.get("/api/v1/categories", headers={"If-None-Match": cat_etag})
    assert cat_304.status_code == 304
    assert cat_304.content == b""

    # 2. Search index
    idx1 = client.get("/api/v1/search/index")
    assert idx1.status_code == 200
    idx_etag = idx1.headers.get("etag")
    assert idx_etag and idx_etag.startswith('W/"')
    idx_304 = client.get("/api/v1/search/index", headers={"If-None-Match": idx_etag})
    assert idx_304.status_code == 304

    # 3. Runtime metadata
    rt1 = client.get("/api/v1/runtime")
    assert rt1.status_code == 200
    rt_etag = rt1.headers.get("etag")
    assert rt_etag and rt_etag.startswith('W/"')
    rt_304 = client.get("/api/v1/runtime", headers={"If-None-Match": rt_etag})
    assert rt_304.status_code == 304

    # 4. Article detail: 304 keeps view_count incrementing and invalidates on update
    art1 = client.get("/api/v1/articles/welcome-to-myflo-help-center")
    assert art1.status_code == 200
    art_etag = art1.headers.get("etag")
    assert art_etag and art_etag.startswith('W/"')
    views_before = art1.json()["view_count"]

    art_304 = client.get(
        "/api/v1/articles/welcome-to-myflo-help-center",
        headers={"If-None-Match": art_etag},
    )
    assert art_304.status_code == 304
    assert art_304.content == b""

    # Login and edit article -> view_count incremented and ETag must change
    _login_admin(client)
    art_after_304 = client.get("/api/v1/articles/welcome-to-myflo-help-center?track_view=false")
    assert art_after_304.status_code == 200
    assert art_after_304.json()["view_count"] >= views_before + 1
    assert art_after_304.headers.get("etag") != art_etag  # staff audience differs from public ETag

    art_id = art_after_304.json()["id"]
    staff_etag = art_after_304.headers.get("etag")
    upd = client.patch(
        f"/api/v1/articles/{art_id}",
        json={"summary": "Updated summary for ETag invalidation test"},
    )
    assert upd.status_code == 200
    art_new = client.get(
        "/api/v1/articles/welcome-to-myflo-help-center?track_view=false",
        headers={"If-None-Match": staff_etag},
    )
    assert art_new.status_code == 200
    assert art_new.headers.get("etag") != staff_etag


def test_async_import_job_lifecycle_and_rbac(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    resp = client.post(
        "/api/v1/imports/upload?async_mode=true",
        files=[("files", ("async-guide.md", b"# Async Guide\n\nImported in background.\n", "text/markdown"))],
        data={"batch_name": "Async Batch"},
    )
    assert resp.status_code == 202, resp.text
    body = resp.json()
    job_id = body["job_id"]
    assert body["status"] in ("queued", "running", "succeeded")

    final_job = None
    for _ in range(60):
        poll = client.get(f"/api/v1/jobs/{job_id}")
        assert poll.status_code == 200
        final_job = poll.json()
        if final_job["status"] in ("succeeded", "failed"):
            break
        time.sleep(0.05)

    assert final_job is not None
    assert final_job["status"] == "succeeded", final_job
    assert final_job["progress_pct"] == 100
    assert final_job["result"]["processed_files"] == 1

    # Job appears in /api/v1/jobs list
    listing = client.get("/api/v1/jobs")
    assert listing.status_code == 200
    assert any(j["id"] == job_id for j in listing.json()["items"])

    # Unauthenticated visitor cannot read jobs
    client.cookies.clear()
    anon = client.get(f"/api/v1/jobs/{job_id}")
    assert anon.status_code == 401


def test_stale_jobs_marked_failed_on_startup(isolated_env):
    client, _ = isolated_env
    from app.database import db_session, utc_now_iso
    from app.services.job_runner import fail_stale_jobs

    now = utc_now_iso()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO background_jobs (id, job_type, title, status, progress_pct, stage, message, created_at)
            VALUES ('stale-test-job', 'schema_scan', 'Interrupted Scan', 'running', 40, 'scanning', 'Working...', ?)
            """,
            (now,),
        )
        updated = fail_stale_jobs(conn)
        assert updated >= 1
        row = conn.execute(
            "SELECT status, error_text, finished_at FROM background_jobs WHERE id = 'stale-test-job'"
        ).fetchone()
        assert row["status"] == "failed"
        assert "restart" in row["error_text"].lower()
        assert row["finished_at"]


def test_system_health_endpoint_and_rbac(isolated_env):
    client, _ = isolated_env

    # Unauthenticated request is rejected
    assert client.get("/api/v1/studio/system-health").status_code == 401

    _login_admin(client)
    resp = client.get("/api/v1/studio/system-health")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["integrity_ok"] is True
    assert data["integrity_status"] == "ok"
    assert isinstance(data["db_size_bytes"], int) and data["db_size_bytes"] > 0
    assert isinstance(data["disk_free_bytes"], int) and data["disk_free_bytes"] > 0
    assert isinstance(data["disk_total_bytes"], int) and data["disk_total_bytes"] >= data["disk_free_bytes"]
    assert isinstance(data["process_uptime_seconds"], (int, float))
    assert "recent_jobs" in data
    assert "journal_mode" in data
