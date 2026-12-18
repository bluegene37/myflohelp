# Gene - Dec, 17, 2026: Regression tests for email recovery, webhooks, security limits, CLI reset, and diagram FTS
import base64
from datetime import datetime, timezone
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import time
import zipfile

import httpx
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request


def _login(client, email: str, password: str):
    client.cookies.clear()
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _login_super_admin(client):
    resp = _login(
        client,
        os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
        os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def _get_level_id(client, slug: str) -> int:
    resp = client.get("/api/v1/access-levels")
    assert resp.status_code == 200, resp.text
    for item in resp.json()["items"]:
        if item["slug"] == slug:
            return int(item["id"])
    raise AssertionError(f"Access level slug not found: {slug}")


def _extract_reset_token(url_or_text: str) -> str:
    m = re.search(r"/reset-password\?token=([A-Za-z0-9_-]+)", url_or_text)
    assert m, f"Missing reset token in: {url_or_text}"
    return m.group(1)


def _install_fake_resend(monkeypatch, single_id: str = "re_msg_single"):
    calls = []

    class _FakeResp:
        def __init__(self, status_code: int, body: dict):
            self.status_code = status_code
            self._body = body
            self.text = json.dumps(body)

        def json(self):
            return self._body

    class _FakeHttpxClient:
        def __init__(self, timeout=20.0):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, headers=None, json=None):
            calls.append({"url": url, "headers": dict(headers or {}), "json": json})
            if isinstance(json, list):
                return _FakeResp(200, {"data": [{"id": f"{single_id}_{i}"} for i in range(len(json))]})
            return _FakeResp(200, {"id": single_id})

    monkeypatch.setattr(httpx, "Client", _FakeHttpxClient)
    return calls


# Gene - Dec 18, 2026: Configure .env-only RESEND_API_KEY via monkeypatch and non-secret sender fields via API
def _configure_resend(client, monkeypatch, from_email: str = "noreply@example.invalid"):
    monkeypatch.setenv("RESEND_API_KEY", f"re_test_{secrets.token_hex(8)}")
    from app.config import get_settings

    get_settings.cache_clear()
    res = client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "resend",
            "smtp_from_email": from_email,
            "smtp_from_name": "myFLO Test",
            "public_base_url": "https://help.example.invalid",
            "email_enabled": True,
        },
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_forgot_password_flows_and_rate_limit(isolated_env, monkeypatch):
    from app.rate_limit import reset_all_rate_limiters

    client, data_dir = isolated_env
    calls = _install_fake_resend(monkeypatch, single_id="re_forgot_1")

    # 503 when email is unconfigured
    r_unconf = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.invalid"})
    assert r_unconf.status_code == 503

    reset_all_rate_limiters()
    _login_super_admin(client)
    _configure_resend(client, monkeypatch)
    support_id = _get_level_id(client, "support")
    staff_pw = secrets.token_urlsafe(12)
    r_user = client.post(
        "/api/v1/users",
        json={
            "full_name": "Reset Requester",
            "email": "requester@example.invalid",
            "password": staff_pw,
            "access_level_id": support_id,
        },
    )
    assert r_user.status_code == 201, r_user.text
    client.cookies.clear()

    # Unknown email returns generic 200 with zero outbound calls
    r_unknown = client.post("/api/v1/auth/forgot-password", json={"email": "unknown@example.invalid"})
    assert r_unknown.status_code == 200
    assert r_unknown.json()["ok"] is True
    assert len(calls) == 0

    # Plain username returns generic 200 without calling provider
    r_plain = client.post("/api/v1/auth/forgot-password", json={"email": "plainuser"})
    assert r_plain.status_code == 200
    assert len(calls) == 0

    # Active email triggers outbound reset link and logs email_logs row
    r_hit = client.post("/api/v1/auth/forgot-password", json={"email": "requester@example.invalid"})
    assert r_hit.status_code == 200
    assert len(calls) == 1
    assert calls[0]["json"]["to"] == ["requester@example.invalid"]

    with sqlite3.connect(data_dir / "myflo_help.db") as conn:
        cnt = conn.execute(
            "SELECT COUNT(*) FROM email_logs WHERE recipient_email = 'requester@example.invalid'"
        ).fetchone()[0]
    assert cnt >= 1

    # 4th and 5th requests succeed, 6th hits forgot_password_limiter (5 per 300s)
    r4 = client.post("/api/v1/auth/forgot-password", json={"email": "unknown2@example.invalid"})
    r5 = client.post("/api/v1/auth/forgot-password", json={"email": "unknown3@example.invalid"})
    r6 = client.post("/api/v1/auth/forgot-password", json={"email": "unknown4@example.invalid"})
    assert r4.status_code == 200
    assert r5.status_code == 200
    assert r6.status_code == 429
    reset_all_rate_limiters()


def test_create_reset_link_permissions_and_verification(isolated_env):
    client, _ = isolated_env
    super_admin = _login_super_admin(client)
    admin_level_id = _get_level_id(client, "admin")
    support_level_id = _get_level_id(client, "support")

    admin_pw = secrets.token_urlsafe(12)
    support_pw = secrets.token_urlsafe(12)
    r_admin = client.post(
        "/api/v1/users",
        json={
            "full_name": "Ops Admin",
            "email": "ops-admin@example.invalid",
            "password": admin_pw,
            "access_level_id": admin_level_id,
        },
    )
    assert r_admin.status_code == 201, r_admin.text
    ops_admin_id = r_admin.json()["id"]

    r_sup = client.post(
        "/api/v1/users",
        json={
            "full_name": "Front Support",
            "email": "front-support@example.invalid",
            "password": support_pw,
            "access_level_id": support_level_id,
        },
    )
    assert r_sup.status_code == 201, r_sup.text
    sup_id = r_sup.json()["id"]

    # Super admin can create a manual reset link for active staff user
    r_link = client.post(f"/api/v1/users/{sup_id}/create-reset-link")
    assert r_link.status_code == 200, r_link.text
    link_data = r_link.json()
    assert link_data["ok"] is True
    assert link_data["email"] == "front-support@example.invalid"
    token = _extract_reset_token(link_data["reset_url"])

    r_verify = client.post("/api/v1/auth/password-reset/verify", json={"token": token})
    assert r_verify.status_code == 200, r_verify.text
    assert r_verify.json()["valid"] is True

    # Inactive user returns 400
    assert client.patch(f"/api/v1/users/{sup_id}", json={"is_active": False}).status_code == 200
    r_inactive = client.post(f"/api/v1/users/{sup_id}/create-reset-link")
    assert r_inactive.status_code == 400
    assert client.patch(f"/api/v1/users/{sup_id}", json={"is_active": True}).status_code == 200

    # Standard admin cannot create a link targeting a super admin (403)
    assert _login(client, "ops-admin@example.invalid", admin_pw).status_code == 200
    r_forbidden_super = client.post(f"/api/v1/users/{super_admin['id']}/create-reset-link")
    assert r_forbidden_super.status_code == 403

    # Support user lacks users.manage permission (403)
    assert _login(client, "front-support@example.invalid", support_pw).status_code == 200
    r_forbidden_sup = client.post(f"/api/v1/users/{ops_admin_id}/create-reset-link")
    assert r_forbidden_sup.status_code == 403


def test_user_invite_onboarding_and_password_min_length(isolated_env, monkeypatch):
    client, _ = isolated_env
    calls = _install_fake_resend(monkeypatch, single_id="re_invite_1")
    _login_super_admin(client)
    support_id = _get_level_id(client, "support")

    # Password shorter than 8 chars without send_invite fails
    r_short = client.post(
        "/api/v1/users",
        json={
            "full_name": "Short Pw",
            "email": "shortpw@example.invalid",
            "password": "short",
            "access_level_id": support_id,
        },
    )
    assert r_short.status_code in (400, 422)

    # send_invite rejects plain non-email username
    r_plain_invite = client.post(
        "/api/v1/users",
        json={
            "full_name": "Plain Invite",
            "email": "plainlogin",
            "access_level_id": support_id,
            "send_invite": True,
        },
    )
    assert r_plain_invite.status_code == 400

    # send_invite fails with 503 when email delivery is not configured
    r_no_mail = client.post(
        "/api/v1/users",
        json={
            "full_name": "Early Invite",
            "email": "early-invite@example.invalid",
            "access_level_id": support_id,
            "send_invite": True,
        },
    )
    assert r_no_mail.status_code == 503

    # Configure Resend and invite a user without specifying a temp password
    _configure_resend(client, monkeypatch)
    r_invited = client.post(
        "/api/v1/users",
        json={
            "full_name": "Invited Staff",
            "email": "invited-staff@example.invalid",
            "access_level_id": support_id,
            "send_invite": True,
        },
    )
    assert r_invited.status_code == 201, r_invited.text
    invited = r_invited.json()
    assert invited["invite_sent"] is True
    assert invited["invite_error"] == ""
    assert len(calls) == 1
    assert calls[0]["json"]["to"] == ["invited-staff@example.invalid"]


def test_session_invalidation_on_password_change_and_reset(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)
    support_id = _get_level_id(client, "support")
    pw1 = secrets.token_urlsafe(12)
    pw2 = secrets.token_urlsafe(12)
    pw3 = secrets.token_urlsafe(12)

    r_create = client.post(
        "/api/v1/users",
        json={
            "full_name": "Session Staff",
            "email": "session-staff@example.invalid",
            "password": pw1,
            "access_level_id": support_id,
        },
    )
    assert r_create.status_code == 201, r_create.text
    user_id = r_create.json()["id"]

    # Blank whitespace-only password rejected
    assert client.patch(f"/api/v1/users/{user_id}", json={"password": "        "}).status_code == 400

    # User session cookie #1 is valid
    assert _login(client, "session-staff@example.invalid", pw1).status_code == 200
    cookie_1 = client.cookies.get("myflo_help_token")
    assert cookie_1
    assert client.get("/api/v1/auth/me").json()["authenticated"] is True

    # Admin updates user password -> bumps token_version -> cookie_1 is revoked
    _login_super_admin(client)
    assert client.patch(f"/api/v1/users/{user_id}", json={"password": pw2}).status_code == 200

    client.cookies.clear()
    client.cookies.set("myflo_help_token", cookie_1)
    assert client.get("/api/v1/auth/me").json()["authenticated"] is False

    # User logs in with pw2 (cookie #2), then completes self-reset to pw3
    assert _login(client, "session-staff@example.invalid", pw2).status_code == 200
    cookie_2 = client.cookies.get("myflo_help_token")
    assert cookie_2

    _login_super_admin(client)
    link_res = client.post(f"/api/v1/users/{user_id}/create-reset-link")
    assert link_res.status_code == 200
    token = _extract_reset_token(link_res.json()["reset_url"])

    client.cookies.clear()
    # Rejects < 8 chars
    assert (
        client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": token, "password": "abc123"},
        ).status_code
        in (400, 422)
    )
    # Valid confirm bumps token_version again
    r_conf = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"token": token, "password": pw3},
    )
    assert r_conf.status_code == 200, r_conf.text

    client.cookies.clear()
    client.cookies.set("myflo_help_token", cookie_2)
    assert client.get("/api/v1/auth/me").json()["authenticated"] is False
    assert _login(client, "session-staff@example.invalid", pw3).status_code == 200


def test_per_provider_sender_isolation(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)

    r_smtp = client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "smtp",
            "smtp_host": "smtp.example.invalid",
            "smtp_port": 587,
            "smtp_from_email": "ops@example.invalid",
            "smtp_from_name": "Ops Sender",
        },
    )
    assert r_smtp.status_code == 200, r_smtp.text

    r_resend = client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "resend",
            "smtp_from_email": "onboarding@resend.dev",
            "smtp_from_name": "Resend Sandbox",
        },
    )
    assert r_resend.status_code == 200, r_resend.text
    data_resend = r_resend.json()
    assert data_resend["provider_senders"]["resend"]["from_email"] == "onboarding@resend.dev"
    assert data_resend["provider_senders"]["smtp"]["from_email"] == "ops@example.invalid"

    # Switching back to smtp keeps ops@example.invalid instead of @resend.dev
    r_back = client.patch("/api/v1/settings", json={"email_provider": "smtp"})
    assert r_back.status_code == 200, r_back.text
    assert r_back.json()["smtp_from_email"] == "ops@example.invalid"


def test_resend_webhook_signature_and_delivery_event_tracking(isolated_env, monkeypatch):
    from app.config import get_settings

    client, _ = isolated_env
    _install_fake_resend(monkeypatch, single_id="re_msg_webhook_1")

    # Fail closed (503) when webhook secret is unset
    monkeypatch.delenv("MYFLO_RESEND_WEBHOOK_SECRET", raising=False)
    get_settings.cache_clear()
    r_503 = client.post("/api/v1/webhooks/resend", json={"type": "email.delivered"})
    assert r_503.status_code == 503

    # Configure secret and trigger a test email so email_logs records provider_message_id
    raw_key = secrets.token_bytes(24)
    wh_secret = "whsec_" + base64.b64encode(raw_key).decode("ascii")
    monkeypatch.setenv("MYFLO_RESEND_WEBHOOK_SECRET", wh_secret)
    get_settings.cache_clear()

    _login_super_admin(client)
    _configure_resend(client, monkeypatch)
    r_send = client.post("/api/v1/settings/test-email", json={"to_email": "probe@example.invalid"})
    assert r_send.status_code == 200, r_send.text

    logs_before = client.get("/api/v1/email-logs").json()["items"]
    assert logs_before[0]["provider_message_id"] == "re_msg_webhook_1"

    payload_bytes = json.dumps(
        {
            "type": "email.bounced",
            "data": {
                "email_id": "re_msg_webhook_1",
                "bounce": {"message": "Mailbox full"},
            },
        }
    ).encode("utf-8")
    svix_id = f"msg_{secrets.token_hex(8)}"
    svix_ts = str(int(time.time()))

    # Invalid signature rejected with 400
    r_bad = client.post(
        "/api/v1/webhooks/resend",
        content=payload_bytes,
        headers={
            "Content-Type": "application/json",
            "svix-id": svix_id,
            "svix-timestamp": svix_ts,
            "svix-signature": "v1,invalidsig",
        },
    )
    assert r_bad.status_code == 400

    # Valid Svix HMAC-SHA256 updates matching email_logs row
    signed = f"{svix_id}.{svix_ts}.{payload_bytes.decode('utf-8')}".encode("utf-8")
    sig = "v1," + base64.b64encode(hmac.new(raw_key, signed, hashlib.sha256).digest()).decode("ascii")
    r_ok = client.post(
        "/api/v1/webhooks/resend",
        content=payload_bytes,
        headers={
            "Content-Type": "application/json",
            "svix-id": svix_id,
            "svix-timestamp": svix_ts,
            "svix-signature": sig,
        },
    )
    assert r_ok.status_code == 200, r_ok.text
    assert r_ok.json() == {"ok": True, "updated": 1}

    logs_after = client.get("/api/v1/email-logs").json()["items"]
    matched = [r for r in logs_after if r["provider_message_id"] == "re_msg_webhook_1"][0]
    assert matched["delivery_event"] == "bounced"


def test_email_logs_prune_permissions_and_cutoff(isolated_env):
    client, data_dir = isolated_env
    _login_super_admin(client)
    admin_level_id = _get_level_id(client, "admin")
    admin_pw = secrets.token_urlsafe(12)
    assert (
        client.post(
            "/api/v1/users",
            json={
                "full_name": "Regular Admin",
                "email": "reg-admin@example.invalid",
                "password": admin_pw,
                "access_level_id": admin_level_id,
            },
        ).status_code
        == 201
    )

    recent_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with sqlite3.connect(data_dir / "myflo_help.db") as conn:
        conn.execute(
            """
            INSERT INTO email_logs (created_at, status, template_key, recipient_email, subject)
            VALUES ('2020-01-01T00:00:00Z', 'sent', 'test_email', 'old@example.invalid', 'Old log')
            """
        )
        conn.execute(
            """
            INSERT INTO email_logs (created_at, status, template_key, recipient_email, subject)
            VALUES (?, 'sent', 'test_email', 'new@example.invalid', 'Recent log')
            """,
            (recent_iso,),
        )
        conn.commit()

    # Standard admin cannot prune email logs
    assert _login(client, "reg-admin@example.invalid", admin_pw).status_code == 200
    assert client.post("/api/v1/email-logs/prune", json={"older_than_days": 90}).status_code == 403

    # Super admin prunes only the old entry
    _login_super_admin(client)
    r_prune = client.post("/api/v1/email-logs/prune", json={"older_than_days": 90})
    assert r_prune.status_code == 200, r_prune.text
    assert r_prune.json()["deleted"] == 1

    with sqlite3.connect(data_dir / "myflo_help.db") as conn:
        emails = [r[0] for r in conn.execute("SELECT recipient_email FROM email_logs").fetchall()]
    assert "old@example.invalid" not in emails
    assert "new@example.invalid" in emails


def test_backup_scrubs_secrets_and_reset_tokens(isolated_env, tmp_path):
    client, data_dir = isolated_env
    super_admin = _login_super_admin(client)

    # Gene - Dec 18, 2026: Verify API rejects secret writes while backup still scrubs any legacy SQLite rows
    r_set = client.patch(
        "/api/v1/settings",
        json={
            "gemini_api_key": f"AIzaFake_{secrets.token_hex(8)}",
            "smtp_password": secrets.token_urlsafe(12),
            "resend_api_key": f"re_fake_{secrets.token_hex(8)}",
        },
    )
    assert r_set.status_code == 400, r_set.text
    with sqlite3.connect(data_dir / "myflo_help.db") as live_conn:
        live_conn.executemany(
            "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, ?, '2026-12-18T00:00:00Z')",
            [
                ("gemini_api_key", f"AIzaFake_{secrets.token_hex(8)}"),
                ("smtp_username", "legacy@example.invalid"),
                ("smtp_password", secrets.token_urlsafe(12)),
                ("resend_api_key", f"re_fake_{secrets.token_hex(8)}"),
            ],
        )
        live_conn.commit()
    assert client.post(f"/api/v1/users/{super_admin['id']}/create-reset-link").status_code == 200

    r_bak = client.get("/api/v1/studio/backup")
    assert r_bak.status_code == 200

    extracted_db = tmp_path / "extracted.db"
    with zipfile.ZipFile(io.BytesIO(r_bak.content), "r") as zf:
        extracted_db.write_bytes(zf.read("data/myflo_help.db"))

    with sqlite3.connect(extracted_db) as bak_conn:
        kv = dict(
            bak_conn.execute(
                "SELECT key, value FROM app_settings WHERE key IN ('gemini_api_key', 'smtp_username', 'smtp_password', 'resend_api_key')"
            ).fetchall()
        )
        tok_count = bak_conn.execute("SELECT COUNT(*) FROM password_reset_tokens").fetchone()[0]
    assert kv["gemini_api_key"] == ""
    assert kv["smtp_username"] == ""
    assert kv["smtp_password"] == ""
    assert kv["resend_api_key"] == ""
    assert tok_count == 0

    # Live DB keeps inserted rows untouched by backup download
    with sqlite3.connect(data_dir / "myflo_help.db") as live_conn:
        live_kv = dict(
            live_conn.execute(
                "SELECT key, value FROM app_settings WHERE key IN ('gemini_api_key', 'smtp_username', 'smtp_password', 'resend_api_key')"
            ).fetchall()
        )
        live_tok_count = live_conn.execute("SELECT COUNT(*) FROM password_reset_tokens").fetchone()[0]
    assert live_kv["gemini_api_key"] != ""
    assert live_kv["smtp_username"] != ""
    assert live_kv["smtp_password"] != ""
    assert live_kv["resend_api_key"] != ""
    assert live_tok_count == 1


def test_health_proxy_trust_and_cors_wildcard_credentials(isolated_env, monkeypatch):
    from app.config import get_settings
    from app.main import app
    from app.rate_limit import get_client_ip

    client, _ = isolated_env
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/api/health",
        "headers": [(b"x-forwarded-for", b"203.0.113.9")],
        "client": ("127.0.0.1", 50000),
    }
    req = Request(scope)

    monkeypatch.setenv("MYFLO_TRUST_PROXY_HEADERS", "false")
    get_settings.cache_clear()
    assert get_client_ip(req) == "127.0.0.1"

    monkeypatch.setenv("MYFLO_TRUST_PROXY_HEADERS", "true")
    get_settings.cache_clear()
    assert get_client_ip(req) == "203.0.113.9"

    cors_entries = [m for m in app.user_middleware if m.cls is CORSMiddleware]
    assert len(cors_entries) == 1
    if "*" in get_settings().allowed_origins_list:
        assert cors_entries[0].kwargs.get("allow_credentials") is False


def test_media_and_zip_upload_size_and_entry_limits(isolated_env):
    from app.routers.articles import MAX_MEDIA_UPLOAD_BYTES

    client, _ = isolated_env
    _login_super_admin(client)

    oversized_media = b"x" * (MAX_MEDIA_UPLOAD_BYTES + 1)
    r_media = client.post(
        "/api/v1/media/upload",
        files={"file": ("too-big.png", oversized_media, "image/png")},
    )
    assert r_media.status_code == 413

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for i in range(501):
            zf.writestr(f"doc_{i:03d}.md", f"# Note {i}\nBody {i}\n")
    buf.seek(0)

    r_zip = client.post(
        "/api/v1/imports/upload",
        files=[("files", ("many.zip", buf.getvalue(), "application/zip"))],
    )
    assert r_zip.status_code == 413


def test_markdown_workflow_and_chart_fts_indexing():
    from app.markdown_utils import render_markdown_to_html_and_toc

    md = """# Billing Overview

```workflow
{
  "version": 1,
  "title": "Invoice Approval Flow",
  "direction": "LR",
  "nodes": [
    {"id": "n1", "shape": "pill", "label": "Draft Invoice", "subtitle": "Staff creates quote", "color": "emerald", "x": 40, "y": 80, "w": 170, "h": 64},
    {"id": "n2", "shape": "diamond", "label": "Needs Manager Check", "subtitle": "Over limit", "color": "amber", "x": 280, "y": 80, "w": 170, "h": 80}
  ],
  "edges": [
    {"id": "e1", "from": "n1", "to": "n2", "label": "Submit Review", "color": "slate"}
  ]
}
```

```chart
{
  "version": 1,
  "type": "bar",
  "title": "Quarterly Onboarding Volume",
  "labels": ["Q1 Clinics", "Q2 Clinics"],
  "values": [18, 29]
}
```
"""
    html, _, plain_text = render_markdown_to_html_and_toc(md)
    assert '<pre class="workflow">' in html
    assert '<pre class="chart">' in html
    for expected in (
        "Invoice Approval Flow",
        "Draft Invoice",
        "Staff creates quote",
        "Needs Manager Check",
        "Submit Review",
        "Quarterly Onboarding Volume",
        "Q1 Clinics",
        "Q2 Clinics",
    ):
        assert expected in plain_text
    assert '"nodes"' not in plain_text
    assert '"edges"' not in plain_text


def test_cli_reset_admin_password_script(isolated_env):
    client, data_dir = isolated_env
    admin_email = os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"]
    old_pw = os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"]
    new_pw = secrets.token_urlsafe(14)

    # Confirm initial session cookie works and insert an unused reset token
    r_login = _login(client, admin_email, old_pw)
    assert r_login.status_code == 200
    old_cookie = client.cookies.get("myflo_help_token")
    assert old_cookie
    admin_id = r_login.json()["user"]["id"]
    assert client.post(f"/api/v1/users/{admin_id}/create-reset-link").status_code == 200

    env = os.environ.copy()
    env["MYFLO_HELP_DATA_DIR"] = str(data_dir)
    env["MYFLO_NEW_PASSWORD"] = new_pw
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    proc = subprocess.run(
        [sys.executable, "backend/scripts/reset_admin_password.py", admin_email],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "Password updated and active sessions revoked" in proc.stdout

    # Prior cookie fails /api/v1/auth/me after CLI bumped token_version
    client.cookies.clear()
    client.cookies.set("myflo_help_token", old_cookie)
    assert client.get("/api/v1/auth/me").json()["authenticated"] is False

    # Unused reset token was cleared
    with sqlite3.connect(data_dir / "myflo_help.db") as conn:
        pending = conn.execute(
            "SELECT COUNT(*) FROM password_reset_tokens WHERE user_id = ? AND used_at IS NULL",
            (admin_id,),
        ).fetchone()[0]
    assert pending == 0

    # Login succeeds with the new password
    assert _login(client, admin_email, new_pw).status_code == 200


# Gene - Dec, 17, 2026: Verify index.html avoids caching while only 200 /assets responses get immutable cache
def test_spa_index_no_cache_and_asset_headers(isolated_env, tmp_path, monkeypatch):
    import asyncio
    from starlette.responses import Response
    from app import main as app_main

    client, _ = isolated_env
    fake_dist = tmp_path / "dist"
    fake_dist.mkdir(parents=True, exist_ok=True)
    (fake_dist / "index.html").write_text("<!doctype html><html><body>ok</body></html>", encoding="utf-8")
    (fake_dist / "favicon.ico").write_bytes(b"ico")
    monkeypatch.setattr(app_main, "dist_dir", fake_dist)

    for spa_path in ("/", "/index.html", "/studio/dashboard"):
        res = client.get(spa_path)
        assert res.status_code == 200, f"{spa_path} -> {res.status_code}"
        cc = res.headers.get("cache-control", "").lower()
        assert "no-store" in cc and "no-cache" in cc, f"{spa_path} headers: {res.headers}"
        assert res.headers.get("pragma", "").lower() == "no-cache"

    res_fav = client.get("/favicon.ico")
    assert res_fav.status_code == 200
    assert "no-store" not in res_fav.headers.get("cache-control", "").lower()

    res_missing = client.get("/assets/missing-chunk-000.js")
    assert res_missing.status_code == 404
    assert "immutable" not in res_missing.headers.get("cache-control", "").lower()

    scope = {
        "type": "http",
        "method": "GET",
        "path": "/assets/app-abc123.js",
        "scheme": "https",
        "headers": [],
        "client": ("127.0.0.1", 50000),
    }
    req = Request(scope)

    async def _ok_next(_request):
        return Response(content=b"console.log(1);", media_type="application/javascript", status_code=200)

    async def _missing_next(_request):
        return Response(content=b"missing", media_type="text/plain", status_code=404)

    res_200 = asyncio.run(app_main.security_headers_and_prod_guards(req, _ok_next))
    assert res_200.headers.get("cache-control") == "public, max-age=31536000, immutable"

    res_404 = asyncio.run(app_main.security_headers_and_prod_guards(req, _missing_next))
    assert "immutable" not in res_404.headers.get("cache-control", "").lower()


# Gene - Dec, 17, 2026: Verify workflows RBAC backfill, is_workflow filtering, and duplicate behavior
def test_workflows_flag_filtering_duplicate_and_rbac_backfill(isolated_env):
    from app.init_db import initialize_database

    client, data_dir = isolated_env
    _login_super_admin(client)

    levels = {lvl["slug"]: lvl for lvl in client.get("/api/v1/access-levels").json()["items"]}
    for slug in ("super_admin", "admin", "editor", "developer", "support"):
        assert levels[slug]["menus"].get("workflows") is True, f"Missing workflows menu for {slug}"

    # Missing workflows key on an existing access level is backfilled to True
    with sqlite3.connect(data_dir / "myflo_help.db") as conn:
        ed_menus = json.loads(
            conn.execute("SELECT menus_json FROM access_levels WHERE slug = 'editor'").fetchone()[0]
        )
        ed_menus.pop("workflows", None)
        conn.execute(
            "UPDATE access_levels SET menus_json = ? WHERE slug = 'editor'",
            (json.dumps(ed_menus),),
        )
        conn.commit()
    initialize_database(seed_welcome=False)
    refreshed = {lvl["slug"]: lvl for lvl in client.get("/api/v1/access-levels").json()["items"]}
    assert refreshed["editor"]["menus"].get("workflows") is True

    # Explicit workflows=False override is kept intact across init_db runs
    with sqlite3.connect(data_dir / "myflo_help.db") as conn:
        ed_menus = json.loads(
            conn.execute("SELECT menus_json FROM access_levels WHERE slug = 'editor'").fetchone()[0]
        )
        ed_menus["workflows"] = False
        conn.execute(
            "UPDATE access_levels SET menus_json = ? WHERE slug = 'editor'",
            (json.dumps(ed_menus),),
        )
        conn.commit()
    initialize_database(seed_welcome=False)
    preserved = {lvl["slug"]: lvl for lvl in client.get("/api/v1/access-levels").json()["items"]}
    assert preserved["editor"]["menus"].get("workflows") is False

    wf_md = """Overview text.

```workflow
{
  "v": 1,
  "title": "Sample Dispatch",
  "background": "grid",
  "nodes": [
    {"id": "n1", "shape": "pill", "label": "Start", "subtitle": "Intake", "x": 40, "y": 80, "w": 160, "h": 60, "color": "emerald"},
    {"id": "n2", "shape": "rect", "label": "Assign", "subtitle": "Dispatch tech", "x": 260, "y": 74, "w": 176, "h": 72, "color": "blue"}
  ],
  "edges": [
    {"id": "e1", "from": "n1", "to": "n2", "label": "Route", "style": "solid", "arrow": "forward", "color": "emerald", "fromPort": "right", "toPort": "left"}
  ]
}
```
"""
    r_wf = client.post(
        "/api/v1/articles",
        json={
            "title": "Dispatch Workflow",
            "summary": "Tracks job intake through dispatch.",
            "audience": "public",
            "doc_type": "how_to",
            "status": "published",
            "is_workflow": True,
            "content_md": wf_md,
        },
    )
    assert r_wf.status_code == 201, r_wf.text
    wf_id = r_wf.json()["id"]
    assert r_wf.json()["is_workflow"] is True

    r_art = client.post(
        "/api/v1/articles",
        json={
            "title": "Standard FAQ Article",
            "summary": "Plain text guide.",
            "audience": "public",
            "doc_type": "user_guide",
            "status": "published",
            "is_workflow": False,
            "content_md": "# Standard FAQ\nRegular text.",
        },
    )
    assert r_art.status_code == 201, r_art.text
    art_id = r_art.json()["id"]
    assert r_art.json()["is_workflow"] is False

    res_wf = client.get("/api/v1/articles?is_workflow=true&status=all&include_content=true")
    assert res_wf.status_code == 200, res_wf.text
    wf_items = res_wf.json()["items"]
    assert [it["id"] for it in wf_items] == [wf_id]
    assert "```workflow" in wf_items[0]["content_md"]

    res_std = client.get("/api/v1/articles?is_workflow=false&status=all")
    assert res_std.status_code == 200
    std_ids = [it["id"] for it in res_std.json()["items"]]
    assert art_id in std_ids
    assert wf_id not in std_ids

    r_dup = client.post(f"/api/v1/articles/{wf_id}/duplicate")
    assert r_dup.status_code == 201, r_dup.text
    assert r_dup.json()["is_workflow"] is True
    assert r_dup.json()["status"] == "draft"

    # PATCH without is_workflow preserves True; explicit False turns it off
    r_keep = client.patch(f"/api/v1/articles/{wf_id}", json={"summary": "Updated desc"})
    assert r_keep.status_code == 200
    assert r_keep.json()["is_workflow"] is True

    r_unset = client.patch(f"/api/v1/articles/{wf_id}", json={"is_workflow": False})
    assert r_unset.status_code == 200
    assert r_unset.json()["is_workflow"] is False
