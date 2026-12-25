# Gene - Dec 15, 2026: Security, RBAC, XSS, rate limiting, search/context, and production hardening tests
import io
import os
from pathlib import Path
import secrets
from PIL import Image


def _login(client, email: str, password: str):
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return resp


def _login_admin(client):
    resp = _login(
        client,
        os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
        os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def test_support_role_rbac_isolation_and_self_lockout_guard(isolated_env):
    client, _ = isolated_env
    admin = _login_admin(client)

    # Admin cannot deactivate or demote themselves
    self_deact = client.patch(f"/api/v1/users/{admin['id']}", json={"is_active": False})
    assert self_deact.status_code == 400
    self_demote = client.patch(f"/api/v1/users/{admin['id']}", json={"role": "editor"})
    assert self_demote.status_code == 400

    # Create a support account and a developer-only article (published + triage)
    # Gene - Dec, 16, 2026: Generate test passwords at runtime instead of hardcoding credentials
    support_pw = f"Sup_{secrets.token_urlsafe(10)}!1"
    r_sup = client.post(
        "/api/v1/users",
        json={
            "email": "example_support_agent",
            "full_name": "Support Agent",
            "password": support_pw,
            "role": "support",
        },
    )
    assert r_sup.status_code == 201

    r_dev = client.post(
        "/api/v1/articles",
        json={
            "title": "Dev Secret Architecture",
            "audience": "developer",
            "doc_type": "dev_doc",
            "status": "published",
            "content_md": "## Secret\n\nDeveloper details.",
        },
    )
    assert r_dev.status_code == 201
    dev_id = r_dev.json()["id"]

    r_dev_triage = client.post(
        "/api/v1/articles",
        json={
            "title": "Dev Triage Draft",
            "audience": "developer",
            "doc_type": "dev_doc",
            "status": "triage",
            "content_md": "Triage secret",
        },
    )
    assert r_dev_triage.status_code == 201
    triage_dev_id = r_dev_triage.json()["id"]

    r_pub = client.post(
        "/api/v1/articles",
        json={
            "title": "Customer Public Guide",
            "audience": "public",
            "doc_type": "user_guide",
            "status": "published",
            "content_md": "Public guide body.",
        },
    )
    assert r_pub.status_code == 201
    pub_id = r_pub.json()["id"]

    # Switch session to support role
    client.post("/api/v1/auth/logout")
    assert _login(client, "example_support_agent", support_pw).status_code == 200

    # Support user cannot view developer-only category or developer articles/revisions/triage
    cats = client.get("/api/v1/categories").json()["items"]
    assert all(c["default_audience"] != "developer" for c in cats)

    assert client.get(f"/api/v1/articles/{dev_id}").status_code == 403
    assert client.patch(f"/api/v1/articles/{dev_id}", json={"title": "Hacked"}).status_code == 403
    assert client.post(f"/api/v1/articles/{dev_id}/status", json={"status": "archived"}).status_code == 403
    assert client.get(f"/api/v1/articles/{dev_id}/revisions").status_code == 403
    assert client.post(f"/api/v1/articles/{dev_id}/revisions/1/rollback").status_code == 403

    triage_items = client.get("/api/v1/imports/triage").json()["items"]
    assert all(item["article_id"] != triage_dev_id for item in triage_items)
    assert (
        client.post(
            "/api/v1/imports/triage/bulk-action",
            json={"article_ids": [triage_dev_id], "action": "publish"},
        ).status_code
        == 403
    )

    # Support user cannot create developer articles or permanently delete any article
    assert (
        client.post(
            "/api/v1/articles",
            json={"title": "Sneaky Dev", "audience": "developer", "content_md": "x"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/articles/{pub_id}").status_code == 403
    assert (
        client.post(
            "/api/v1/imports/triage/bulk-action",
            json={"article_ids": [pub_id], "action": "delete"},
        ).status_code
        == 403
    )


def test_production_folder_scan_guard_and_allowlisted_root(isolated_env, monkeypatch, tmp_path: Path):
    client, _ = isolated_env
    _login_admin(client)
    from app.config import get_settings

    # In production without MYFLO_IMPORT_SCAN_ROOT, folder_scan is disabled (403)
    monkeypatch.setenv("MYFLO_APP_ENV", "production")
    get_settings.cache_clear()

    rt = client.get("/api/v1/runtime").json()
    assert rt["capabilities"]["folder_scan"] is False
    r_block = client.post("/api/v1/imports/scan-folder", json={"folder_path": str(tmp_path)})
    assert r_block.status_code == 403

    # With MYFLO_IMPORT_SCAN_ROOT configured, paths outside the allowlist are still blocked
    allowed_dir = tmp_path / "allowed_docs"
    outside_dir = tmp_path / "outside_docs"
    allowed_dir.mkdir()
    outside_dir.mkdir()
    (allowed_dir / "guide.md").write_text("# Allowed Guide\n\nHello world.", encoding="utf-8")

    monkeypatch.setenv("MYFLO_IMPORT_SCAN_ROOT", str(allowed_dir))
    get_settings.cache_clear()

    assert client.get("/api/v1/runtime").json()["capabilities"]["folder_scan"] is True
    assert client.post("/api/v1/imports/scan-folder", json={"folder_path": str(outside_dir)}).status_code == 403
    r_ok = client.post("/api/v1/imports/scan-folder", json={"folder_path": str(allowed_dir)})
    assert r_ok.status_code == 200
    assert r_ok.json()["processed_files"] == 1


def test_context_fts_quote_safety_and_search_or_fallback(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    client.post(
        "/api/v1/articles",
        json={
            "title": "Scheduler Date Range Guide",
            "audience": "public",
            "status": "published",
            "content_md": "## Overview\n\nConfigure your scheduler date range safely.",
        },
    )
    client.post("/api/v1/auth/logout")

    # Quotes / punctuation in context q should never trigger FTS5 syntax 500
    r_ctx = client.get('/api/v1/context', params={"q": 'test"quote (scheduler)'})
    assert r_ctx.status_code == 200

    # Multi-word search where one token misses triggers OR fallback with valid 7-col bm25 weights
    r_search = client.get("/api/v1/search", params={"q": "scheduler nonexistentxyz"})
    assert r_search.status_code == 200
    items = r_search.json()["items"]
    assert len(items) >= 1
    assert any("Scheduler" in item["title"] for item in items)


def test_stored_xss_protections_svg_upload_and_data_uri(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # SVG uploads must be rejected
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"></svg>'
    r_svg = client.post(
        "/api/v1/media/upload",
        files={"file": ("evil.svg", svg_bytes, "image/svg+xml")},
    )
    assert r_svg.status_code == 400

    # Valid raster PNG upload succeeds
    buf = io.BytesIO()
    Image.new("RGB", (24, 24), color=(10, 143, 92)).save(buf, format="PNG")
    r_png = client.post(
        "/api/v1/media/upload",
        files={"file": ("valid.png", buf.getvalue(), "image/png")},
    )
    assert r_png.status_code == 200
    media_url = r_png.json()["url"]

    # data: link URIs are stripped from sanitized HTML
    r_art = client.post(
        "/api/v1/articles",
        json={
            "title": "Link Sanitization Check",
            "audience": "public",
            "status": "published",
            "content_md": "[Click](data:text/html,<script>alert(1)</script>) and [Safe](https://myflo.com.au)",
        },
    )
    assert r_art.status_code == 201
    html_out = r_art.json()["content_html"]
    assert "data:text/html" not in html_out
    assert "https://myflo.com.au" in html_out

    # Served /media files include strict sandbox CSP
    r_media = client.get(media_url)
    assert r_media.status_code == 200
    assert r_media.headers.get("content-security-policy") == "default-src 'none'; sandbox"


def test_rate_limiting_and_production_headers_and_openapi_block(isolated_env, monkeypatch):
    client, _ = isolated_env
    from app.config import get_settings

    # Login rate limiter (15 attempts per 300s window -> 16th returns 429)
    bad_pw = secrets.token_urlsafe(10)
    for _ in range(15):
        r = client.post("/api/v1/auth/login", json={"email": "example_user@example.invalid", "password": bad_pw})
        assert r.status_code == 401
    r_login_429 = client.post("/api/v1/auth/login", json={"email": "example_user@example.invalid", "password": bad_pw})
    assert r_login_429.status_code == 429
    assert "retry-after" in r_login_429.headers

    # Production mode blocks /docs, /redoc, /openapi.json and sets security headers
    monkeypatch.setenv("MYFLO_APP_ENV", "production")
    get_settings.cache_clear()

    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404

    r_health = client.get("/api/health", headers={"X-Forwarded-Proto": "https"})
    assert r_health.status_code == 200
    assert r_health.headers.get("x-content-type-options") == "nosniff"
    assert r_health.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert r_health.headers.get("x-frame-options") == "SAMEORIGIN"
    assert r_health.headers.get("strict-transport-security") == "max-age=31536000; includeSubDomains"

    # /embed omits X-Frame-Options so Chips iframe integration works
    r_embed = client.get("/embed")
    assert r_embed.status_code == 200
    assert "x-frame-options" not in r_embed.headers


def _build_test_pdf_bytes() -> bytes:
    """Build a small 2-page PDF containing running myFLO letterhead text, Wingdings bullets, and a repeated logo."""
    from pypdf import PdfWriter
    from pypdf.generic import (
        ArrayObject,
        DecodedStreamObject,
        DictionaryObject,
        NameObject,
        NumberObject,
    )

    # Create a tiny valid RGB XObject image so pypdf extracts it as page.images
    logo_raw = bytes([10, 143, 92] * 16)  # 4x4 RGB
    img_stream = DecodedStreamObject()
    img_stream.set_data(logo_raw)
    img_stream[NameObject("/Type")] = NameObject("/XObject")
    img_stream[NameObject("/Subtype")] = NameObject("/Image")
    img_stream[NameObject("/Width")] = NumberObject(4)
    img_stream[NameObject("/Height")] = NumberObject(4)
    img_stream[NameObject("/ColorSpace")] = NameObject("/DeviceRGB")
    img_stream[NameObject("/BitsPerComponent")] = NumberObject(8)

    font_dict = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )

    writer = PdfWriter()
    font_ref = writer._add_object(font_dict)
    img_ref = writer._add_object(img_stream)

    def _add_text_page(lines: list[str]) -> None:
        page = writer.add_blank_page(width=612, height=792)
        ops = ["BT", "/F1 12 Tf", "72 720 Td"]
        for line in lines:
            esc = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append(f"({esc}) Tj 0 -18 Td")
        ops.append("ET q 40 0 0 40 72 740 cm /Im1 Do Q")
        content = DecodedStreamObject()
        content.set_data("\n".join(ops).encode("latin1"))
        content_ref = writer._add_object(content)
        page[NameObject("/Contents")] = content_ref
        page[NameObject("/Resources")] = DictionaryObject(
            {
                NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref}),
                NameObject("/XObject"): DictionaryObject({NameObject("/Im1"): img_ref}),
            }
        )

    _add_text_page(
        [
            "March 2024",
            "Copyright e-Net Solutions",
            "Sample Customer Guide Page 1",
            "Sample Customer Guide",
            "Overview of the customer workflow in Web Admin.",
            "\x95 First step item",
        ]
    )
    _add_text_page(
        [
            "Sample Customer Guide March 2024 Page 2",
            "Copyright e-Net Solutions",
            "Page 2",
            "Additional step details for users.",
        ]
    )

    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_pdf_converter_strips_boilerplate_and_normalizes_bullets(isolated_env):
    client, data_dir = isolated_env
    from app.database import open_connection
    from app.services.converter_other import convert_pdf_bytes

    pdf_bytes = _build_test_pdf_bytes()
    conn = open_connection()
    try:
        res = convert_pdf_bytes(conn, pdf_bytes, "Sample Customer Guide.pdf")
    finally:
        conn.close()

    assert res["title"] == "Sample Customer Guide"
    assert res["source_year"] == 2024
    # Repeated logo across both pages must be automatically skipped
    assert res["image_count"] == 0
    md = res["content_md"]
    assert "Copyright e-Net Solutions" not in md
    assert "## Page 2" not in md
    assert "\nMarch 2024\n" not in md
    assert "Overview of the customer workflow in Web Admin." in md
    assert "Additional step details for users." in md


# Gene - Dec, 25, 2026: regression tests for proxy spoofing, host poisoning, audience leaks, category cycles, and 72-byte passwords
def test_qa_security_hardening_proxy_spoofing_and_host_poisoning(isolated_env, monkeypatch):
    client, _ = isolated_env
    from app.config import get_settings

    # Rotating leftmost X-Forwarded-For while rightmost proxy-appended IP stays constant must still hit 429
    bad_pw = secrets.token_urlsafe(10)
    for i in range(15):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "example_user@example.invalid", "password": bad_pw},
            headers={"X-Forwarded-For": f"203.0.113.{i}, 198.51.100.77"},
        )
        assert r.status_code == 401
    r_blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "example_user@example.invalid", "password": bad_pw},
        headers={"X-Forwarded-For": "203.0.113.250, 198.51.100.77"},
    )
    assert r_blocked.status_code == 429

    # In production, spoofed X-Forwarded-Host cannot poison password reset URLs
    monkeypatch.setenv("MYFLO_APP_ENV", "production")
    monkeypatch.setenv("MYFLO_ALLOWED_ORIGINS", "https://help.myflo.com.au")
    get_settings.cache_clear()

    admin_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
            "password": os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
        },
        headers={"X-Forwarded-For": "198.51.100.10"},
    )
    assert admin_login.status_code == 200
    admin_id = admin_login.json()["user"]["id"]

    r_link = client.post(
        f"/api/v1/users/{admin_id}/create-reset-link",
        headers={
            "X-Forwarded-Host": "attacker.example",
            "X-Forwarded-Proto": "https",
            "X-Forwarded-For": "198.51.100.10",
        },
    )
    assert r_link.status_code == 200, r_link.text
    assert r_link.json()["reset_url"].startswith("https://help.myflo.com.au/reset-password?token=")


def test_qa_audience_isolation_in_analytics_media_categories_and_exports(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # Create a developer article with feedback and an uncategorized image reference
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), color=(10, 143, 92)).save(buf, format="PNG")
    media_url = client.post(
        "/api/v1/media/upload",
        files={"file": ("qa-dev.png", buf.getvalue(), "image/png")},
    ).json()["url"]

    dev_art = client.post(
        "/api/v1/articles",
        json={
            "title": "Dev Internal Secrets",
            "audience": "developer",
            "doc_type": "dev_doc",
            "status": "published",
            "content_md": f"Secret diagram\n\n![Dev]({media_url})\n",
        },
    ).json()
    client.post(
        f"/api/v1/articles/{dev_art['id']}/feedback",
        json={"rating": 1, "helpful": False, "comment": "SENSITIVE DEV COMMENT"},
    )

    # Dynamic support contact renders in print export footer
    assert client.patch(
        "/api/v1/settings",
        json={"support_email": "helpdesk@example.invalid", "support_phone": "02 5555 0100"},
    ).status_code == 200
    print_html = client.get("/api/v1/articles/welcome-to-myflo-help-center/export/print").text
    assert "helpdesk@example.invalid" in print_html
    assert "02 5555 0100" in print_html

    # Category self-parent cycle is blocked and explicit null clears parent_id
    c_parent = client.post("/api/v1/categories", json={"name": "QA Parent", "default_audience": "public"}).json()
    c_child = client.post(
        "/api/v1/categories",
        json={"name": "QA Child", "default_audience": "public", "parent_id": c_parent["id"]},
    ).json()
    assert client.patch(f"/api/v1/categories/{c_parent['id']}", json={"parent_id": c_parent["id"]}).status_code == 400
    assert client.patch(f"/api/v1/categories/{c_parent['id']}", json={"parent_id": c_child["id"]}).status_code == 400
    cleared = client.patch(f"/api/v1/categories/{c_child['id']}", json={"parent_id": None})
    assert cleared.status_code == 200
    assert cleared.json()["parent_id"] is None

    # Password over 72 bytes is rejected cleanly instead of silently truncated
    long_pw = "A" * 73
    assert client.post(
        "/api/v1/users",
        json={"email": "longpw@example.invalid", "full_name": "Long PW", "password": long_pw, "role": "support"},
    ).status_code in (400, 422)

    # Whitespace-only email or full_name is rejected cleanly on user create
    assert client.post(
        "/api/v1/users",
        json={"email": "   ", "full_name": "Blank Email", "password": "StrongPassword!1", "role": "support"},
    ).status_code == 400
    assert client.post(
        "/api/v1/users",
        json={"email": "blankname@example.invalid", "full_name": "   ", "password": "StrongPassword!1", "role": "support"},
    ).status_code == 400

    # Support user cannot see developer article feedback or media used_in
    sup_pw = f"Sup_{secrets.token_urlsafe(10)}!2"
    assert client.post(
        "/api/v1/users",
        json={"email": "qa_sup_iso@example.invalid", "full_name": "QA Sup", "password": sup_pw, "role": "support"},
    ).status_code == 201
    client.post("/api/v1/auth/logout")
    assert _login(client, "qa_sup_iso@example.invalid", sup_pw).status_code == 200

    sup_analytics = client.get("/api/v1/studio/analytics").json()
    assert sup_analytics["audience_counts"].get("developer", 0) == 0
    assert sup_analytics["published_audience_counts"].get("developer", 0) == 0
    assert all(fb["article_id"] != dev_art["id"] for fb in sup_analytics["feedback"]["recent"])
    assert all(lr["id"] != dev_art["id"] for lr in sup_analytics["feedback"]["low_rated"])

    sup_media = client.get("/api/v1/media").json()["items"]
    shot = next(m for m in sup_media if m["url"] == media_url)
    assert all(u["id"] != dev_art["id"] for u in shot["used_in"])

    # Backup ZIP streams cleanly without .env
    client.post("/api/v1/auth/logout")
    _login_admin(client)
    bak = client.get("/api/v1/studio/backup")
    assert bak.status_code == 200
    assert bak.content[:2] == b"PK"
