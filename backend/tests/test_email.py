# Gene - Dec, 17, 2026: Automated tests for SMTP settings, user password reset emails, and multi-recipient document sharing
from datetime import datetime, timedelta, timezone
import hashlib
import os
import re
import secrets
import smtplib
import pytest


def _login(client, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def _login_super_admin(client):
    resp = _login(
        client,
        os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
        os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def _extract_reset_token(msg) -> str:
    body = msg.get_body(preferencelist=("plain",)).get_content()
    m = re.search(r"/reset-password\?token=([A-Za-z0-9_-]+)", body)
    assert m, f"Reset URL missing from email body:\n{body}"
    return m.group(1)


class _FakeSmtpRecorder:
    def __init__(self):
        self.sessions = []
        self.messages = []
        self.connect_error = None
        self.fail_recipients = set()


class _FakeSmtpClient:
    def __init__(self, recorder: _FakeSmtpRecorder, host: str, port: int, use_ssl: bool):
        self._rec = recorder
        self._session = {
            "host": host,
            "port": port,
            "use_ssl": use_ssl,
            "starttls": False,
            "login": None,
            "sent_count": 0,
        }
        if recorder.connect_error is not None:
            raise recorder.connect_error
        recorder.sessions.append(self._session)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def ehlo(self):
        return (250, b"ok")

    def starttls(self, context=None):
        self._session["starttls"] = True
        return (220, b"ready")

    def login(self, user: str, password: str):
        self._session["login"] = (user, password)
        return (235, b"authenticated")

    def send_message(self, msg):
        to_addr = str(msg["To"] or "").strip().lower()
        if to_addr in self._rec.fail_recipients:
            raise smtplib.SMTPRecipientsRefused({to_addr: (550, b"Mailbox unavailable")})
        self._session["sent_count"] += 1
        self._rec.messages.append(msg)
        return {}


@pytest.fixture()
def fake_smtp(monkeypatch: pytest.MonkeyPatch):
    for var in (
        "MYFLO_PUBLIC_BASE_URL",
        "MYFLO_SMTP_HOST",
        "MYFLO_SMTP_USERNAME",
        "MYFLO_SMTP_PASSWORD",
        "MYFLO_SMTP_FROM_EMAIL",
        "MYFLO_SMTP_FROM_NAME",
        # Gene - Dec, 17, 2026: Isolate provider and Resend env vars during SMTP tests
        "MYFLO_EMAIL_PROVIDER",
        "RESEND_API_KEY",
    ):
        monkeypatch.setenv(var, "")
    monkeypatch.setenv("MYFLO_SMTP_PORT", "587")
    monkeypatch.setenv("MYFLO_SMTP_USE_TLS", "true")
    monkeypatch.setenv("MYFLO_SMTP_USE_SSL", "false")
    monkeypatch.setenv("MYFLO_EMAIL_ENABLED", "true")

    from app.config import get_settings

    get_settings.cache_clear()

    rec = _FakeSmtpRecorder()

    def _smtp_factory(host, port=25, timeout=15, **kwargs):
        return _FakeSmtpClient(rec, host, port, use_ssl=False)

    def _smtp_ssl_factory(host, port=465, timeout=15, context=None, **kwargs):
        return _FakeSmtpClient(rec, host, port, use_ssl=True)

    monkeypatch.setattr(smtplib, "SMTP", _smtp_factory)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _smtp_ssl_factory)
    yield rec
    get_settings.cache_clear()


# Gene - Dec 18, 2026: Configure non-secret SMTP settings via API and credentials via .env/env vars
def _configure_smtp(client, monkeypatch: pytest.MonkeyPatch, **overrides):
    username = overrides.pop("smtp_username", "mailer@example.invalid")
    password = overrides.pop("smtp_password", "example_smtp_password")
    monkeypatch.setenv("MYFLO_SMTP_USERNAME", username)
    monkeypatch.setenv("MYFLO_SMTP_PASSWORD", password)
    from app.config import get_settings

    get_settings.cache_clear()
    payload = {
        "smtp_host": "smtp.example.invalid",
        "smtp_port": 587,
        "smtp_use_tls": True,
        "smtp_use_ssl": False,
        "smtp_from_email": "noreply@example.invalid",
        "smtp_from_name": "myFLO Help Center",
        "public_base_url": "",
    }
    payload.update(overrides)
    resp = client.patch("/api/v1/settings", json=payload)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_smtp_settings_masking_validation_and_unconfigured_guards(isolated_env, fake_smtp, monkeypatch):
    client, _ = isolated_env
    admin = _login_super_admin(client)

    rt = client.get("/api/v1/runtime")
    assert rt.status_code == 200
    assert rt.json()["capabilities"]["email_configured"] is False

    s_before = client.get("/api/v1/settings")
    assert s_before.status_code == 200
    assert s_before.json()["smtp_configured"] is False
    assert s_before.json()["smtp_password_set"] is False
    assert "smtp_password" not in s_before.json()

    # Create a public article so we can verify 503 guards on all send endpoints
    art = client.post(
        "/api/v1/articles",
        json={"title": "SMTP Guard Guide", "audience": "public", "status": "published", "content_md": "Hello"},
    ).json()

    assert client.post(f"/api/v1/users/{admin['id']}/send-reset-email").status_code == 503
    assert client.post(f"/api/v1/articles/{art['slug']}/email", json={"recipients": "reader@example.invalid"}).status_code == 503
    assert client.post("/api/v1/settings/test-email", json={"to_email": "reader@example.invalid"}).status_code == 503

    # Validation checks
    assert client.patch("/api/v1/settings", json={"smtp_port": 70000}).status_code == 400
    assert client.patch("/api/v1/settings", json={"public_base_url": "ftp://bad.example.invalid"}).status_code == 400
    assert client.patch("/api/v1/settings", json={"smtp_from_email": "not-an-email"}).status_code == 400

    # Save valid SMTP settings and confirm password stays masked while updates preserve it
    saved = _configure_smtp(client, monkeypatch)
    assert saved["smtp_configured"] is True
    assert saved["smtp_password_set"] is True
    assert "smtp_password" not in saved

    updated = client.patch("/api/v1/settings", json={"smtp_from_name": "myFLO Docs"}).json()
    assert updated["smtp_password_set"] is True
    assert "smtp_password" not in updated

    rt_after = client.get("/api/v1/runtime")
    assert rt_after.json()["capabilities"]["email_configured"] is True

    r_test = client.post("/api/v1/settings/test-email", json={"to_email": "check@example.invalid"})
    assert r_test.status_code == 200, r_test.text
    assert r_test.json()["sent_to"] == "check@example.invalid"
    assert len(fake_smtp.sessions) == 1
    assert fake_smtp.sessions[0]["starttls"] is True
    assert fake_smtp.sessions[0]["login"] == ("mailer@example.invalid", "example_smtp_password")

    # SSL mode uses SMTP_SSL
    _configure_smtp(client, monkeypatch, smtp_port=465, smtp_use_ssl=True, smtp_use_tls=False)
    r_ssl = client.post("/api/v1/settings/test-email", json={"to_email": "ssl@example.invalid"})
    assert r_ssl.status_code == 200
    assert fake_smtp.sessions[-1]["use_ssl"] is True
    assert fake_smtp.sessions[-1]["starttls"] is False


def test_user_reset_email_rbac_tokens_and_password_change_flow(isolated_env, fake_smtp, monkeypatch):
    client, _ = isolated_env
    super_admin = _login_super_admin(client)
    _configure_smtp(client, monkeypatch)

    levels = {l["slug"]: l for l in client.get("/api/v1/access-levels").json()["items"]}
    sup_pw = f"Sup_{secrets.token_urlsafe(8)}!1"
    adm_pw = f"Adm_{secrets.token_urlsafe(8)}!1"
    usr_pw = f"Usr_{secrets.token_urlsafe(8)}!1"
    name_pw = f"Nam_{secrets.token_urlsafe(8)}!1"

    sup_user = client.post(
        "/api/v1/users",
        json={
            "email": "support@example.invalid",
            "full_name": "Support Member",
            "password": sup_pw,
            "role": "support",
            "access_level_id": levels["support"]["id"],
        },
    ).json()
    std_admin = client.post(
        "/api/v1/users",
        json={
            "email": "admin2@example.invalid",
            "full_name": "Standard Admin",
            "password": adm_pw,
            "role": "admin",
            "access_level_id": levels["admin"]["id"],
        },
    ).json()
    target_user = client.post(
        "/api/v1/users",
        json={
            "email": "alice@example.invalid",
            "full_name": "Alice <script>alert(1)</script>",
            "password": usr_pw,
            "role": "editor",
            "access_level_id": levels["editor"]["id"],
        },
    ).json()
    username_user = client.post(
        "/api/v1/users",
        json={
            "email": "example_staff_user",
            "full_name": "Username Staff",
            "password": name_pw,
            "role": "support",
            "access_level_id": levels["support"]["id"],
        },
    ).json()

    # Standard admin cannot send reset links to Super Admin; support cannot send at all
    client.post("/api/v1/auth/logout")
    assert _login(client, "support@example.invalid", sup_pw).status_code == 200
    assert client.post(f"/api/v1/users/{target_user['id']}/send-reset-email").status_code == 403
    assert client.post("/api/v1/settings/test-email", json={"to_email": "x@example.invalid"}).status_code == 403

    client.post("/api/v1/auth/logout")
    assert _login(client, "admin2@example.invalid", adm_pw).status_code == 200
    assert client.post(f"/api/v1/users/{super_admin['id']}/send-reset-email").status_code == 403

    # Email user rejects mismatched recipient_email; username account requires recipient_email
    assert (
        client.post(
            f"/api/v1/users/{target_user['id']}/send-reset-email",
            json={"recipient_email": "other@example.invalid"},
        ).status_code
        == 400
    )
    assert client.post(f"/api/v1/users/{username_user['id']}/send-reset-email").status_code == 400

    r_username_send = client.post(
        f"/api/v1/users/{username_user['id']}/send-reset-email",
        json={"recipient_email": "staff.inbox@example.invalid"},
    )
    assert r_username_send.status_code == 200, r_username_send.text
    msg_username = fake_smtp.messages[-1]
    assert msg_username["To"] == "staff.inbox@example.invalid"
    assert "example_staff_user" in msg_username.get_body(preferencelist=("plain",)).get_content()

    # Send link for email user behind IIS ARR proxy headers and check HTML escaping
    r_send_1 = client.post(
        f"/api/v1/users/{target_user['id']}/send-reset-email",
        headers={"X-Forwarded-Proto": "on", "X-Forwarded-Host": "help.example.invalid"},
    )
    assert r_send_1.status_code == 200, r_send_1.text
    msg_1 = fake_smtp.messages[-1]
    token_1 = _extract_reset_token(msg_1)
    assert "https://help.example.invalid/reset-password?token=" in msg_1.get_body(preferencelist=("plain",)).get_content()
    html_1 = msg_1.get_body(preferencelist=("html",)).get_content()
    assert "<script>" not in html_1
    assert "&lt;script&gt;" in html_1

    # DB stores only SHA-256 hash of raw token
    from app.database import open_connection

    conn = open_connection()
    try:
        rows = conn.execute(
            "SELECT token_hash FROM password_reset_tokens WHERE user_id = ? AND used_at IS NULL",
            (target_user["id"],),
        ).fetchall()
        assert len(rows) == 1
        assert rows[0]["token_hash"] == hashlib.sha256(token_1.encode("utf-8")).hexdigest()
    finally:
        conn.close()

    # SMTP failure during a resend returns 502 and leaves prior valid token intact
    fake_smtp.connect_error = smtplib.SMTPConnectError(421, b"Temporary outage")
    assert client.post(f"/api/v1/users/{target_user['id']}/send-reset-email").status_code == 502
    fake_smtp.connect_error = None

    v_still = client.post("/api/v1/auth/password-reset/verify", json={"token": token_1})
    assert v_still.status_code == 200, v_still.text
    assert v_still.json()["email"] == "alice@example.invalid"

    # Successful second send invalidates first token and obeys public_base_url override
    _configure_smtp(client, monkeypatch, public_base_url="https://docs.example.invalid")
    r_send_2 = client.post(f"/api/v1/users/{target_user['id']}/send-reset-email")
    assert r_send_2.status_code == 200
    token_2 = _extract_reset_token(fake_smtp.messages[-1])
    assert token_2 != token_1
    assert "https://docs.example.invalid/reset-password?token=" in fake_smtp.messages[-1].get_body(preferencelist=("plain",)).get_content()
    assert client.post("/api/v1/auth/password-reset/verify", json={"token": token_1}).status_code == 400
    assert client.post("/api/v1/auth/password-reset/verify", json={"token": token_2}).status_code == 200

    # Manual admin password update clears unused tokens
    new_admin_set_pw = f"Man_{secrets.token_urlsafe(8)}!1"
    assert client.patch(f"/api/v1/users/{target_user['id']}", json={"password": new_admin_set_pw}).status_code == 200
    assert client.post("/api/v1/auth/password-reset/verify", json={"token": token_2}).status_code == 400

    # Send fresh token, test expired rejection, then valid confirm + cookie clear + single-use check
    r_send_3 = client.post(f"/api/v1/users/{target_user['id']}/send-reset-email")
    assert r_send_3.status_code == 200
    token_3 = _extract_reset_token(fake_smtp.messages[-1])

    # Short password rejected without consuming token
    assert client.post("/api/v1/auth/password-reset/confirm", json={"token": token_3, "password": "123"}).status_code == 400
    assert client.post("/api/v1/auth/password-reset/verify", json={"token": token_3}).status_code == 200

    final_pw = f"Fin_{secrets.token_urlsafe(8)}!1"
    r_confirm = client.post("/api/v1/auth/password-reset/confirm", json={"token": token_3, "password": final_pw})
    assert r_confirm.status_code == 200, r_confirm.text
    assert r_confirm.json()["email"] == "alice@example.invalid"

    # Confirming clears active admin session cookie and blocks token reuse
    assert client.get("/api/v1/auth/me").json()["authenticated"] is False
    assert client.post("/api/v1/auth/password-reset/confirm", json={"token": token_3, "password": final_pw}).status_code == 400
    assert _login(client, "alice@example.invalid", new_admin_set_pw).status_code == 401
    assert _login(client, "alice@example.invalid", final_pw).status_code == 200

    # Expired token cannot be verified
    exp_raw = secrets.token_urlsafe(24)
    exp_hash = hashlib.sha256(exp_raw.encode("utf-8")).hexdigest()
    past_iso = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn = open_connection()
    try:
        conn.execute(
            "INSERT INTO password_reset_tokens (user_id, token_hash, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (target_user["id"], exp_hash, past_iso, now_iso),
        )
        conn.commit()
    finally:
        conn.close()
    assert client.post("/api/v1/auth/password-reset/verify", json={"token": exp_raw}).status_code == 400

    # Disabled user cannot receive reset email
    client.post("/api/v1/auth/logout")
    _login_super_admin(client)
    assert client.patch(f"/api/v1/users/{sup_user['id']}", json={"is_active": False}).status_code == 200
    assert client.post(f"/api/v1/users/{sup_user['id']}/send-reset-email").status_code == 400


def test_email_document_link_comma_separated_rbac_and_partial_failures(isolated_env, fake_smtp, monkeypatch):
    client, _ = isolated_env
    _login_super_admin(client)
    _configure_smtp(client, monkeypatch, public_base_url="https://help.example.invalid")

    pub_art = client.post(
        "/api/v1/articles",
        json={
            "title": "Public Job Guide",
            "summary": "Step-by-step instructions.",
            "audience": "public",
            "status": "published",
            "content_md": "## Intro\n\nGuide body.",
        },
    ).json()
    dev_art = client.post(
        "/api/v1/articles",
        json={
            "title": "Developer API Guide",
            "audience": "developer",
            "doc_type": "dev_doc",
            "status": "published",
            "content_md": "## Internal\n\nAPI details.",
        },
    ).json()

    # Unauthenticated users cannot trigger email sends
    client.post("/api/v1/auth/logout")
    assert (
        client.post(f"/api/v1/articles/{pub_art['slug']}/email", json={"recipients": "one@example.invalid"}).status_code
        == 401
    )

    # Support user cannot email a developer-only document
    _login_super_admin(client)
    levels = {l["slug"]: l for l in client.get("/api/v1/access-levels").json()["items"]}
    sup_pw = f"Sup_{secrets.token_urlsafe(8)}!1"
    client.post(
        "/api/v1/users",
        json={
            "email": "sup-doc@example.invalid",
            "full_name": "Support Doc",
            "password": sup_pw,
            "role": "support",
            "access_level_id": levels["support"]["id"],
        },
    )
    client.post("/api/v1/auth/logout")
    assert _login(client, "sup-doc@example.invalid", sup_pw).status_code == 200
    assert (
        client.post(f"/api/v1/articles/{dev_art['slug']}/email", json={"recipients": "one@example.invalid"}).status_code
        == 403
    )
    assert client.post("/api/v1/articles/does-not-exist/email", json={"recipients": "one@example.invalid"}).status_code == 404

    # Validation checks before SMTP is touched
    assert client.post(f"/api/v1/articles/{pub_art['slug']}/email", json={"recipients": " , , "}).status_code == 400
    assert (
        client.post(
            f"/api/v1/articles/{pub_art['slug']}/email",
            json={"recipients": "good@example.invalid, bad-email"},
        ).status_code
        == 400
    )
    too_many = ", ".join(f"user{i}@example.invalid" for i in range(21))
    assert client.post(f"/api/v1/articles/{pub_art['slug']}/email", json={"recipients": too_many}).status_code == 400
    assert len(fake_smtp.sessions) == 0

    # Comma-separated deduplicated multi-recipient send uses 1 SMTP connection and individual To headers
    r_send = client.post(
        f"/api/v1/articles/{pub_art['slug']}/email",
        json={
            "recipients": "alice@example.invalid, bob@example.invalid, ALICE@example.invalid, ",
            "subject": "Custom Share Subject",
            "message": "Please read <script>alert(1)</script> carefully.",
        },
    )
    assert r_send.status_code == 200, r_send.text
    body = r_send.json()
    assert body["count"] == 2
    assert body["sent_to"] == ["alice@example.invalid", "bob@example.invalid"]
    assert body["failed"] == []
    assert body["url"] == f"https://help.example.invalid/docs/{pub_art['slug']}"
    assert len(fake_smtp.sessions) == 1
    assert len(fake_smtp.messages) == 2

    for msg, expected_to in zip(fake_smtp.messages, ["alice@example.invalid", "bob@example.invalid"]):
        assert msg["To"] == expected_to
        assert msg["Reply-To"] == "sup-doc@example.invalid"
        assert msg["Subject"] == "Custom Share Subject"
        html_part = msg.get_body(preferencelist=("html",)).get_content()
        assert "<script>" not in html_part
        assert "&lt;script&gt;" in html_part
        assert f"https://help.example.invalid/docs/{pub_art['slug']}" in html_part

    # Numeric article ID also works and partial SMTP rejection reports sent_to + failed
    fake_smtp.fail_recipients = {"badbox@example.invalid"}
    r_partial = client.post(
        f"/api/v1/articles/{pub_art['id']}/email",
        json={"recipients": "okbox@example.invalid, badbox@example.invalid"},
    )
    assert r_partial.status_code == 200, r_partial.text
    p_json = r_partial.json()
    assert p_json["sent_to"] == ["okbox@example.invalid"]
    assert len(p_json["failed"]) == 1
    assert p_json["failed"][0]["email"] == "badbox@example.invalid"

    # Total failure returns 502
    r_all_fail = client.post(
        f"/api/v1/articles/{pub_art['id']}/email",
        json={"recipients": "badbox@example.invalid"},
    )
    assert r_all_fail.status_code == 502


# Gene - Dec, 17, 2026: Verify Resend REST API provider, batching, masking, toggle, clear, and error redaction
def test_resend_provider_single_batch_toggle_clear_and_errors(isolated_env, monkeypatch):
    import sqlite3
    import httpx

    for var in (
        "MYFLO_PUBLIC_BASE_URL",
        "MYFLO_SMTP_HOST",
        "MYFLO_SMTP_USERNAME",
        "MYFLO_SMTP_PASSWORD",
        "MYFLO_SMTP_FROM_EMAIL",
        "MYFLO_SMTP_FROM_NAME",
        "MYFLO_EMAIL_PROVIDER",
        "RESEND_API_KEY",
    ):
        monkeypatch.setenv(var, "")
    monkeypatch.setenv("MYFLO_EMAIL_ENABLED", "true")

    from app.config import get_settings

    get_settings.cache_clear()

    recorded_calls = []
    next_error_response = {"status_code": None, "json": None}

    class _FakeResp:
        def __init__(self, status_code: int, json_body: dict, text: str = ""):
            self.status_code = status_code
            self._json = json_body
            self.text = text

        def json(self):
            return self._json

    class _FakeHttpxClient:
        def __init__(self, timeout=20.0):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, headers=None, json=None):
            recorded_calls.append({"url": url, "headers": dict(headers or {}), "json": json})
            if next_error_response["status_code"] is not None:
                sc = next_error_response["status_code"]
                body = next_error_response["json"] or {"message": "Forbidden"}
                return _FakeResp(sc, body, str(body))
            if isinstance(json, list):
                return _FakeResp(200, {"data": [{"id": f"re_msg_{i}"} for i in range(len(json))]})
            return _FakeResp(200, {"id": "re_msg_single"})

    monkeypatch.setattr(httpx, "Client", _FakeHttpxClient)

    client, data_dir = isolated_env
    _login_super_admin(client)

    # Selecting Resend without an API key stays unconfigured and returns 503
    r_no_key = client.patch(
        "/api/v1/settings",
        json={"email_provider": "resend", "smtp_from_email": "noreply@example.invalid"},
    )
    assert r_no_key.status_code == 200, r_no_key.text
    d_no_key = r_no_key.json()
    assert d_no_key["email_provider"] == "resend"
    assert d_no_key["smtp_configured"] is False
    assert d_no_key["email_ready"] is False
    assert d_no_key["resend_api_key_set"] is False
    assert d_no_key["resend_api_key_masked"] == ""

    r_503 = client.post("/api/v1/settings/test-email", json={"to_email": "check@example.invalid"})
    assert r_503.status_code == 503
    assert "Resend API key" in r_503.json()["detail"]

    # Gene - Dec 18, 2026: Supply .env-only Resend API key via environment while saving non-secret settings
    resend_key = "re_test_key_6789"
    monkeypatch.setenv("RESEND_API_KEY", resend_key)
    get_settings.cache_clear()
    r_saved = client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "resend",
            "smtp_from_email": "noreply@example.invalid",
            "smtp_from_name": "myFLO Help Center",
            "public_base_url": "https://help.example.invalid",
        },
    )
    assert r_saved.status_code == 200, r_saved.text
    saved = r_saved.json()
    assert saved["email_ready"] is True
    assert saved["smtp_configured"] is True
    assert saved["resend_api_key_set"] is True
    assert saved["resend_api_key_masked"] == "...6789"
    assert "resend_api_key" not in saved

    # Subsequent PATCH without resend_api_key preserves saved key
    r_keep = client.patch("/api/v1/settings", json={"smtp_from_name": "myFLO Support"})
    assert r_keep.status_code == 200
    assert r_keep.json()["resend_api_key_set"] is True
    assert r_keep.json()["resend_api_key_masked"] == "...6789"
    assert "resend_api_key" not in client.get("/api/v1/settings").json()

    # Single-recipient endpoints post to /emails and log api.resend.com:443
    r_test = client.post("/api/v1/settings/test-email", json={"to_email": "tester@example.invalid"})
    assert r_test.status_code == 200, r_test.text
    assert recorded_calls[-1]["url"] == "https://api.resend.com/emails"
    assert recorded_calls[-1]["headers"]["Authorization"] == f"Bearer {resend_key}"
    assert recorded_calls[-1]["json"]["to"] == ["tester@example.invalid"]
    assert "html" in recorded_calls[-1]["json"] and "text" in recorded_calls[-1]["json"]

    levels = {l["slug"]: l for l in client.get("/api/v1/access-levels").json()["items"]}
    staff = client.post(
        "/api/v1/users",
        json={
            "email": "resend-staff@example.invalid",
            "full_name": "Resend Staff",
            "password": f"Res_{secrets.token_urlsafe(8)}!1",
            "role": "support",
            "access_level_id": levels["support"]["id"],
        },
    ).json()
    r_reset = client.post(f"/api/v1/users/{staff['id']}/send-reset-email")
    assert r_reset.status_code == 200, r_reset.text
    assert recorded_calls[-1]["url"] == "https://api.resend.com/emails"
    assert recorded_calls[-1]["json"]["to"] == ["resend-staff@example.invalid"]

    tpl_id = client.get("/api/v1/email-templates").json()["items"][0]["id"]
    r_tpl = client.post(f"/api/v1/email-templates/{tpl_id}/test-send", json={"to_email": "tpl@example.invalid"})
    assert r_tpl.status_code == 200, r_tpl.text
    assert recorded_calls[-1]["url"] == "https://api.resend.com/emails"

    logs = client.get("/api/v1/email-logs").json()["items"]
    assert any(item["smtp_host"] == "api.resend.com" and item["smtp_port"] == 443 for item in logs)

    # Multi-recipient document share posts once to /emails/batch
    art = client.post(
        "/api/v1/articles",
        json={"title": "Resend Batch Guide", "audience": "public", "status": "published", "content_md": "Body"},
    ).json()
    r_batch = client.post(
        f"/api/v1/articles/{art['slug']}/email",
        json={"recipients": "one@example.invalid, two@example.invalid"},
    )
    assert r_batch.status_code == 200, r_batch.text
    assert r_batch.json()["count"] == 2
    batch_call = recorded_calls[-1]
    assert batch_call["url"] == "https://api.resend.com/emails/batch"
    assert isinstance(batch_call["json"], list) and len(batch_call["json"]) == 2
    assert batch_call["json"][0]["to"] == ["one@example.invalid"]
    assert batch_call["json"][1]["to"] == ["two@example.invalid"]

    # email_enabled=False blocks sends before touching httpx.Client
    calls_before_off = len(recorded_calls)
    assert client.patch("/api/v1/settings", json={"email_enabled": False}).status_code == 200
    assert client.post("/api/v1/settings/test-email", json={"to_email": "x@example.invalid"}).status_code == 503
    assert len(recorded_calls) == calls_before_off
    assert client.patch("/api/v1/settings", json={"email_enabled": True}).status_code == 200

    # Switching to SMTP and back preserves both credentials independently
    smtp_pw = "smtp_pw_keep_1111"
    monkeypatch.setenv("MYFLO_SMTP_PASSWORD", smtp_pw)
    get_settings.cache_clear()
    client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "smtp",
            "smtp_host": "smtp.example.invalid",
        },
    )
    r_back = client.patch("/api/v1/settings", json={"email_provider": "resend"}).json()
    assert r_back["resend_api_key_set"] is True
    assert r_back["smtp_password_set"] is True
    assert r_back["email_ready"] is True

    # Resend HTTP error returns 502 and scrubs the API key
    next_error_response["status_code"] = 403
    next_error_response["json"] = {"message": f"Invalid key {resend_key} for domain"}
    r_err = client.post("/api/v1/settings/test-email", json={"to_email": "fail@example.invalid"})
    assert r_err.status_code == 502
    assert "Invalid key" in r_err.json()["detail"]
    assert resend_key not in r_err.json()["detail"]
    assert "***" in r_err.json()["detail"]
    next_error_response["status_code"] = None
    next_error_response["json"] = None

    # Audit logs must not contain raw resend_api_key
    with sqlite3.connect(str(data_dir / "myflo_help.db")) as db:
        audit_rows = db.execute("SELECT summary, target_label, details_json FROM audit_logs").fetchall()
    assert resend_key not in "\n".join(" ".join(str(c or "") for c in row) for row in audit_rows)

    # Gene - Dec 18, 2026: clear_resend_api_key via API is rejected; clearing RESEND_API_KEY in env disables Resend
    assert client.patch("/api/v1/settings", json={"clear_resend_api_key": True}).status_code == 400
    monkeypatch.setenv("RESEND_API_KEY", "")
    get_settings.cache_clear()
    r_cleared = client.get("/api/v1/settings").json()
    assert r_cleared["resend_api_key_set"] is False
    assert r_cleared["email_ready"] is False

    # Removing DB provider overrides lets RESEND_API_KEY env var auto-detect Resend
    monkeypatch.setenv("RESEND_API_KEY", "re_env_fallback_9999")
    get_settings.cache_clear()
    with sqlite3.connect(str(data_dir / "myflo_help.db")) as db:
        db.execute("DELETE FROM app_settings WHERE key = 'email_provider'")
        db.commit()
    r_auto = client.get("/api/v1/settings").json()
    assert r_auto["email_provider"] == "resend"
    assert r_auto["resend_api_key_set"] is True
    assert r_auto["resend_api_key_masked"] == "...9999"
    assert r_auto["email_ready"] is True
    get_settings.cache_clear()


# Gene - Dec, 17, 2026: Verify Resend sandbox flag, runtime site config, settings propagation, and 450-char errors
def test_resend_sandbox_flag_runtime_site_and_settings_used_across_endpoints(isolated_env, monkeypatch):
    import httpx

    for var in (
        "MYFLO_PUBLIC_BASE_URL",
        "MYFLO_SMTP_HOST",
        "MYFLO_SMTP_USERNAME",
        "MYFLO_SMTP_PASSWORD",
        "MYFLO_SMTP_FROM_EMAIL",
        "MYFLO_SMTP_FROM_NAME",
        "MYFLO_EMAIL_PROVIDER",
        "RESEND_API_KEY",
    ):
        monkeypatch.setenv(var, "")
    monkeypatch.setenv("MYFLO_EMAIL_ENABLED", "true")

    from app.config import get_settings

    get_settings.cache_clear()

    recorded_calls = []
    next_error_response = {"status_code": None, "json": None}

    class _FakeResp:
        def __init__(self, status_code: int, json_body: dict, text: str = ""):
            self.status_code = status_code
            self._json = json_body
            self.text = text

        def json(self):
            return self._json

    class _FakeHttpxClient:
        def __init__(self, timeout=20.0):
            self.timeout = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, headers=None, json=None):
            recorded_calls.append({"url": url, "headers": dict(headers or {}), "json": json})
            if next_error_response["status_code"] is not None:
                sc = next_error_response["status_code"]
                body = next_error_response["json"] or {"message": "Forbidden"}
                return _FakeResp(sc, body, str(body))
            if isinstance(json, list):
                return _FakeResp(200, {"data": [{"id": f"re_msg_{i}"} for i in range(len(json))]})
            return _FakeResp(200, {"id": "re_msg_single"})

    monkeypatch.setattr(httpx, "Client", _FakeHttpxClient)

    client, _ = isolated_env
    _login_super_admin(client)

    resend_key = "re_test_sandbox_1234"
    monkeypatch.setenv("RESEND_API_KEY", resend_key)
    get_settings.cache_clear()
    r_save = client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "resend",
            "smtp_from_email": "onboarding@resend.dev",
            "smtp_from_name": "Custom Help Desk",
            "site_name": "Acme Help",
            "public_base_url": "https://docs.example.invalid",
        },
    )
    assert r_save.status_code == 200, r_save.text

    s_data = client.get("/api/v1/settings").json()
    assert s_data["resend_sandbox"] is True
    assert s_data["smtp_from_email"] == "onboarding@resend.dev"
    assert s_data["reset_expire_hours"] == 24

    rt_resp = client.get("/api/v1/runtime")
    assert rt_resp.status_code == 200
    rt_data = rt_resp.json()
    assert rt_data["capabilities"]["email_sandbox"] is True
    assert rt_data["site"] == {"name": "Acme Help", "public_base_url": "https://docs.example.invalid"}
    assert "resend_api_key" not in rt_resp.text
    assert "onboarding@resend.dev" not in rt_resp.text

    r_test = client.post("/api/v1/settings/test-email", json={"to_email": "owner@example.invalid"})
    assert r_test.status_code == 200, r_test.text
    assert r_test.json()["provider"] == "resend"
    assert r_test.json()["from_email"] == "onboarding@resend.dev"

    levels = {l["slug"]: l for l in client.get("/api/v1/access-levels").json()["items"]}
    staff = client.post(
        "/api/v1/users",
        json={
            "email": "owner@example.invalid",
            "full_name": "Owner Staff",
            "password": f"Own_{secrets.token_urlsafe(8)}!1",
            "role": "support",
            "access_level_id": levels["support"]["id"],
        },
    ).json()
    r_reset = client.post(f"/api/v1/users/{staff['id']}/send-reset-email")
    assert r_reset.status_code == 200, r_reset.text
    assert r_reset.json()["provider"] == "resend"
    assert r_reset.json()["from_email"] == "onboarding@resend.dev"

    art = client.post(
        "/api/v1/articles",
        json={"title": "Sandbox Share Guide", "audience": "public", "status": "published", "content_md": "Body"},
    ).json()
    r_share = client.post(
        f"/api/v1/articles/{art['slug']}/email",
        json={"recipients": "reader@example.invalid", "subject": None},
    )
    assert r_share.status_code == 200, r_share.text
    share_json = r_share.json()
    assert share_json["provider"] == "resend"
    assert share_json["from_email"] == "onboarding@resend.dev"
    assert share_json["url"] == f"https://docs.example.invalid/docs/{art['slug']}"

    tpl_id = client.get("/api/v1/email-templates").json()["items"][0]["id"]
    r_tpl = client.post(f"/api/v1/email-templates/{tpl_id}/test-send", json={"to_email": "owner@example.invalid"})
    assert r_tpl.status_code == 200, r_tpl.text
    assert r_tpl.json()["provider"] == "resend"
    assert r_tpl.json()["from_email"] == "onboarding@resend.dev"

    assert len(recorded_calls) == 4
    for call in recorded_calls:
        assert call["json"]["from"] == "Custom Help Desk <onboarding@resend.dev>"
    assert recorded_calls[2]["json"]["subject"] == "Sandbox Share Guide - Acme Help"

    # Preview uses saved public_base_url, then falls back to proxy headers when cleared
    prev_saved = client.post(
        "/api/v1/email-templates/preview",
        json={"category": "document_share", "subject_template": "{{article_title}}", "body_text": "See {{doc_url}}"},
    )
    assert prev_saved.status_code == 200
    assert "https://docs.example.invalid/docs/" in prev_saved.json()["plain"]

    assert client.patch("/api/v1/settings", json={"public_base_url": ""}).status_code == 200
    prev_proxy = client.post(
        "/api/v1/email-templates/preview",
        json={"category": "document_share", "subject_template": "{{article_title}}", "body_text": "See {{doc_url}}"},
        headers={"X-Forwarded-Proto": "https", "X-Forwarded-Host": "preview.example.invalid"},
    )
    assert prev_proxy.status_code == 200
    assert "https://preview.example.invalid/docs/" in prev_proxy.json()["plain"]

    # Long (>320 char) Resend 403 sandbox error keeps context past 300 chars and scrubs key
    long_msg = (
        f"You can only send testing emails to your own email address (owner@example.invalid) using key {resend_key}. "
        "To send emails to other recipients, please verify a domain at resend.com/domains, "
        "and change the `from` address to an email using this domain before retrying production sends. "
        + ("x" * 120)
        + "TAIL_MARKER"
    )
    assert len(long_msg) > 320
    next_error_response["status_code"] = 403
    next_error_response["json"] = {"message": long_msg}
    r_err = client.post("/api/v1/settings/test-email", json={"to_email": "other@example.invalid"})
    assert r_err.status_code == 502
    detail = r_err.json()["detail"]
    assert "Resend (onboarding@resend.dev)" in detail
    assert "resend.com/domains" in detail
    assert len(detail) > 300
    assert resend_key not in detail
    assert "***" in detail
    next_error_response["status_code"] = None
    next_error_response["json"] = None

    # Verified domain sender clears sandbox flag; non-Resend provider also keeps sandbox false
    r_domain = client.patch("/api/v1/settings", json={"smtp_from_email": "noreply@example.invalid"}).json()
    assert r_domain["resend_sandbox"] is False
    assert client.get("/api/v1/runtime").json()["capabilities"]["email_sandbox"] is False

    r_smtp = client.patch(
        "/api/v1/settings",
        json={"email_provider": "smtp", "smtp_from_email": "onboarding@resend.dev"},
    ).json()
    assert r_smtp["resend_sandbox"] is False
    get_settings.cache_clear()
