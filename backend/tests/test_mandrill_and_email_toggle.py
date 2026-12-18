# Gene - Dec 17, 2026: Tests for DB-driven Mandrill SMTP headers, ON/OFF toggle, provider switching, and key clearing
import os
import secrets
import smtplib
import sqlite3
import pytest


def _login_super_admin(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
            "password": os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


class _FakeSmtpRecorder:
    def __init__(self):
        self.sessions = []
        self.messages = []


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
        self._session["sent_count"] += 1
        self._rec.messages.append(msg)
        return {}


@pytest.fixture()
def fake_smtp(monkeypatch: pytest.MonkeyPatch):
    for var in (
        "GEMINI_API_KEY",
        "MYFLO_PUBLIC_BASE_URL",
        "MYFLO_SMTP_HOST",
        "MYFLO_SMTP_USERNAME",
        "MYFLO_SMTP_PASSWORD",
        "MYFLO_SMTP_FROM_EMAIL",
        "MYFLO_SMTP_FROM_NAME",
        "MYFLO_EMAIL_PROVIDER",
        "MYFLO_MANDRILL_SUBACCOUNT",
        # Gene - Dec, 17, 2026: Ensure ambient RESEND_API_KEY env does not override SMTP/Mandrill tests
        "RESEND_API_KEY",
    ):
        monkeypatch.setenv(var, "")
    monkeypatch.setenv("MYFLO_SMTP_PORT", "587")
    monkeypatch.setenv("MYFLO_SMTP_USE_TLS", "true")
    monkeypatch.setenv("MYFLO_SMTP_USE_SSL", "false")
    monkeypatch.setenv("MYFLO_EMAIL_ENABLED", "true")
    monkeypatch.setenv("MYFLO_MANDRILL_TAGS", "myflohelp")
    monkeypatch.setenv("MYFLO_MANDRILL_TRACK_OPENS", "false")
    monkeypatch.setenv("MYFLO_MANDRILL_TRACK_CLICKS", "false")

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


# Gene - Dec 18, 2026: Configure .env-only integration credentials in tests via environment variables
def _set_env_creds(
    monkeypatch: pytest.MonkeyPatch,
    username: str | None = None,
    password: str | None = None,
    gemini_key: str | None = None,
    resend_key: str | None = None,
) -> None:
    if username is not None:
        monkeypatch.setenv("MYFLO_SMTP_USERNAME", username)
    if password is not None:
        monkeypatch.setenv("MYFLO_SMTP_PASSWORD", password)
    if gemini_key is not None:
        monkeypatch.setenv("GEMINI_API_KEY", gemini_key)
    if resend_key is not None:
        monkeypatch.setenv("RESEND_API_KEY", resend_key)
    from app.config import get_settings

    get_settings.cache_clear()


def test_mandrill_db_config_masking_and_headers(isolated_env, fake_smtp, monkeypatch):
    client, _ = isolated_env
    _login_super_admin(client)

    # Gene - Dec 17, 2026: Selecting Mandrill without an API key defaults host but stays unconfigured
    r_no_key = client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "mandrill",
            "smtp_host": "",
            "smtp_port": 587,
            "smtp_use_tls": True,
            "smtp_use_ssl": False,
            "smtp_from_email": "noreply@myflo.com.au",
            "smtp_from_name": "myFLO Help Center",
        },
    )
    assert r_no_key.status_code == 200, r_no_key.text
    d_no_key = r_no_key.json()
    assert d_no_key["email_provider"] == "mandrill"
    assert d_no_key["smtp_host"] == "smtp.mandrillapp.com"
    assert d_no_key["smtp_configured"] is False
    assert d_no_key["email_ready"] is False
    assert d_no_key["smtp_password_set"] is False
    assert d_no_key["smtp_password_masked"] == ""
    assert "smtp_password" not in d_no_key

    r_blocked = client.post("/api/v1/settings/test-email", json={"to_email": "check@example.invalid"})
    assert r_blocked.status_code == 503
    assert "Mandrill API key" in r_blocked.json()["detail"]

    # Gene - Dec 17, 2026: Saving Mandrill API key enables sending and exposes only masked suffix
    # Gene - Dec 18, 2026: Supply Mandrill API key via .env/environment while saving non-secret settings in DB
    _set_env_creds(monkeypatch, username="", password="md-test-apikey-9876")
    r_saved = client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "mandrill",
            "smtp_from_email": "noreply@myflo.com.au",
            "mandrill_tags": "myflohelp, prod-kb",
            "mandrill_subaccount": "help-center",
            "mandrill_track_opens": True,
            "mandrill_track_clicks": True,
        },
    )
    assert r_saved.status_code == 200, r_saved.text
    saved = r_saved.json()
    assert saved["smtp_password_set"] is True
    assert saved["smtp_password_masked"] == "...9876"
    assert "smtp_password" not in saved
    assert saved["email_ready"] is True

    rt = client.get("/api/v1/runtime").json()
    assert rt["capabilities"]["email_configured"] is True
    assert rt["capabilities"]["email_enabled"] is True
    assert rt["capabilities"]["email_provider"] == "mandrill"

    # Gene - Dec 17, 2026: Password reset emails must force X-MC-Track=none even when tracking is enabled
    levels = {lvl["slug"]: lvl for lvl in client.get("/api/v1/access-levels").json()["items"]}
    staff = client.post(
        "/api/v1/users",
        json={
            "email": "staff-reset@example.invalid",
            "full_name": "Staff Reset",
            "password": f"Reset_{secrets.token_urlsafe(8)}!1",
            "role": "support",
            "access_level_id": levels["support"]["id"],
        },
    )
    assert staff.status_code in (200, 201), staff.text
    staff_id = staff.json()["id"]

    r_reset = client.post(f"/api/v1/users/{staff_id}/send-reset-email")
    assert r_reset.status_code == 200, r_reset.text
    assert fake_smtp.sessions[-1]["login"] == ("noreply@myflo.com.au", "md-test-apikey-9876")
    reset_msg = fake_smtp.messages[-1]
    assert reset_msg["X-MC-Tags"] == "myflohelp,prod-kb,user_reset"
    assert reset_msg["X-MC-Subaccount"] == "help-center"
    assert reset_msg["X-MC-PreserveRecipients"] == "false"
    assert reset_msg["X-MC-Track"] == "none"

    # Gene - Dec 17, 2026: Non-reset emails apply configured Mandrill open and click tracking headers
    art = client.post(
        "/api/v1/articles",
        json={
            "title": "Mandrill Share Guide",
            "audience": "public",
            "status": "published",
            "content_md": "Guide body",
        },
    )
    assert art.status_code in (200, 201), art.text
    slug = art.json()["slug"]

    r_share = client.post(
        f"/api/v1/articles/{slug}/email",
        json={"recipients": "reader@example.invalid"},
    )
    assert r_share.status_code == 200, r_share.text
    share_msg = fake_smtp.messages[-1]
    assert share_msg["X-MC-Tags"] == "myflohelp,prod-kb,document_share"
    assert share_msg["X-MC-Track"] == "opens,clicks_htmlonly"

    # Gene - Dec 17, 2026: Disabling tracking flags switches non-reset emails to X-MC-Track=none
    client.patch(
        "/api/v1/settings",
        json={"mandrill_track_opens": False, "mandrill_track_clicks": False},
    )
    r_test = client.post("/api/v1/settings/test-email", json={"to_email": "tester@example.invalid"})
    assert r_test.status_code == 200, r_test.text
    test_msg = fake_smtp.messages[-1]
    assert test_msg["X-MC-Tags"] == "myflohelp,prod-kb,test_email"
    assert test_msg["X-MC-Track"] == "none"


def test_email_enabled_toggle_preserves_credentials_and_blocks_all_endpoints(isolated_env, fake_smtp, monkeypatch):
    client, _ = isolated_env
    admin = _login_super_admin(client)

    _set_env_creds(monkeypatch, username="myflo-acct", password="md-keep-secret-4321")
    client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "mandrill",
            "smtp_from_email": "noreply@myflo.com.au",
        },
    )

    art = client.post(
        "/api/v1/articles",
        json={
            "title": "Toggle Guard Guide",
            "audience": "public",
            "status": "published",
            "content_md": "Hello",
        },
    ).json()
    templates = client.get("/api/v1/email-templates").json()["items"]
    tpl_id = templates[0]["id"]

    # Gene - Dec 17, 2026: Turning email OFF keeps credentials intact while reporting email_ready=False
    r_off = client.patch("/api/v1/settings", json={"email_enabled": False})
    assert r_off.status_code == 200, r_off.text
    off = r_off.json()
    assert off["email_enabled"] is False
    assert off["smtp_configured"] is True
    assert off["email_ready"] is False
    assert off["smtp_password_set"] is True
    assert off["smtp_password_masked"] == "...4321"
    assert off["smtp_username"] == "myflo-acct"

    rt_off = client.get("/api/v1/runtime").json()
    assert rt_off["capabilities"]["email_enabled"] is False
    assert rt_off["capabilities"]["email_configured"] is False

    # Gene - Dec 17, 2026: All 4 outgoing email endpoints must block with 503 before touching SMTP
    checks = [
        client.post(f"/api/v1/users/{admin['id']}/send-reset-email"),
        client.post(f"/api/v1/articles/{art['slug']}/email", json={"recipients": "a@example.invalid"}),
        client.post("/api/v1/settings/test-email", json={"to_email": "a@example.invalid"}),
        client.post(f"/api/v1/email-templates/{tpl_id}/test-send", json={"to_email": "a@example.invalid"}),
    ]
    for resp in checks:
        assert resp.status_code == 503
        assert "disabled" in resp.json()["detail"].lower()
    assert len(fake_smtp.sessions) == 0

    # Gene - Dec 17, 2026: Re-enabling email resumes sending immediately with preserved credentials
    r_on = client.patch("/api/v1/settings", json={"email_enabled": True})
    assert r_on.status_code == 200
    assert r_on.json()["email_ready"] is True

    r_ok = client.post("/api/v1/settings/test-email", json={"to_email": "a@example.invalid"})
    assert r_ok.status_code == 200, r_ok.text
    assert len(fake_smtp.sessions) == 1
    assert fake_smtp.sessions[0]["login"] == ("myflo-acct", "md-keep-secret-4321")


def test_provider_switching_and_clear_password_without_audit_leak(isolated_env, fake_smtp, monkeypatch):
    client, data_dir = isolated_env
    _login_super_admin(client)

    secret_key = "md-rotate-key-7777"
    _set_env_creds(monkeypatch, password=secret_key)
    client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "mandrill",
            "smtp_from_email": "noreply@myflo.com.au",
        },
    )

    # Gene - Dec 17, 2026: Switching to generic SMTP stops attaching X-MC-* Mandrill headers
    _set_env_creds(monkeypatch, username="")
    client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "smtp",
            "smtp_host": "relay.example.invalid",
            "smtp_port": 25,
            "smtp_use_tls": False,
            "smtp_use_ssl": False,
        },
    )
    r_smtp = client.post("/api/v1/settings/test-email", json={"to_email": "relay@example.invalid"})
    assert r_smtp.status_code == 200, r_smtp.text
    assert fake_smtp.sessions[-1]["host"] == "relay.example.invalid"
    relay_msg = fake_smtp.messages[-1]
    for hdr in ("X-MC-Tags", "X-MC-Subaccount", "X-MC-PreserveRecipients", "X-MC-Track"):
        assert hdr not in relay_msg

    # Gene - Dec 17, 2026: Switching to MailChannels with blank host fills default MailChannels host
    r_mc = client.patch(
        "/api/v1/settings",
        json={"email_provider": "mailchannels", "smtp_host": ""},
    )
    assert r_mc.status_code == 200, r_mc.text
    assert r_mc.json()["email_provider"] == "mailchannels"
    assert r_mc.json()["smtp_host"] == "smtp.mailchannels.net"

    # Gene - Dec 18, 2026: Removing MYFLO_SMTP_PASSWORD from env marks Mandrill unconfigured
    _set_env_creds(monkeypatch, password="")
    r_cleared = client.patch(
        "/api/v1/settings",
        json={"email_provider": "mandrill", "smtp_host": ""},
    )
    assert r_cleared.status_code == 200, r_cleared.text
    cleared = r_cleared.json()
    assert cleared["smtp_password_set"] is False
    assert cleared["smtp_password_masked"] == ""
    assert cleared["smtp_configured"] is False
    assert cleared["email_ready"] is False

    with sqlite3.connect(str(data_dir / "myflo_help.db")) as conn:
        rows = conn.execute("SELECT summary, target_label, details_json FROM audit_logs").fetchall()
    combined = "\n".join(" ".join(str(col or "") for col in row) for row in rows)
    assert secret_key not in combined


# Gene - Dec 18, 2026: Verify Gmail preset defaults, required .env credentials, and App Password space stripping
def test_gmail_provider_defaults_validation_and_app_password_spaces(isolated_env, fake_smtp, monkeypatch):
    client, data_dir = isolated_env
    _login_super_admin(client)

    r_no_user = client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "gmail",
            "smtp_host": "",
            "smtp_port": 587,
            "smtp_use_tls": True,
            "smtp_use_ssl": False,
        },
    )
    assert r_no_user.status_code == 200, r_no_user.text
    d_no_user = r_no_user.json()
    assert d_no_user["email_provider"] == "gmail"
    assert d_no_user["smtp_host"] == "smtp.gmail.com"
    assert d_no_user["smtp_configured"] is False
    assert d_no_user["email_ready"] is False

    r_block_user = client.post("/api/v1/settings/test-email", json={"to_email": "check@example.invalid"})
    assert r_block_user.status_code == 503
    assert "MYFLO_SMTP_USERNAME" in r_block_user.json()["detail"]

    _set_env_creds(monkeypatch, username="docs@gmail.com")
    r_no_pw = client.get("/api/v1/settings")
    assert r_no_pw.status_code == 200, r_no_pw.text
    assert r_no_pw.json()["email_ready"] is False

    r_block_pw = client.post("/api/v1/settings/test-email", json={"to_email": "check@example.invalid"})
    assert r_block_pw.status_code == 503
    assert "MYFLO_SMTP_PASSWORD" in r_block_pw.json()["detail"]

    _set_env_creds(monkeypatch, username="docs@gmail.com", password="abcd efgh ijkl mnop")
    r_ready = client.get("/api/v1/settings")
    assert r_ready.status_code == 200, r_ready.text
    ready_data = r_ready.json()
    assert ready_data["smtp_password_set"] is True
    assert ready_data["smtp_password_masked"] == "...mnop"
    assert "smtp_password" not in ready_data
    assert ready_data["smtp_from_email"] == "docs@gmail.com"
    assert ready_data["email_ready"] is True

    rt = client.get("/api/v1/runtime").json()
    assert rt["capabilities"]["email_provider"] == "gmail"
    assert rt["capabilities"]["email_configured"] is True

    r_test = client.post("/api/v1/settings/test-email", json={"to_email": "tester@example.invalid"})
    assert r_test.status_code == 200, r_test.text
    assert fake_smtp.sessions[-1]["starttls"] is True
    assert fake_smtp.sessions[-1]["login"] == ("docs@gmail.com", "abcdefghijklmnop")
    sent_msg = fake_smtp.messages[-1]
    for hdr in ("X-MC-Tags", "X-MC-Subaccount", "X-MC-PreserveRecipients", "X-MC-Track"):
        assert hdr not in sent_msg

    with sqlite3.connect(str(data_dir / "myflo_help.db")) as conn:
        secret_rows = conn.execute(
            "SELECT key FROM app_settings WHERE key IN ('gemini_api_key', 'smtp_username', 'smtp_password')"
        ).fetchall()
    assert secret_rows == []

    # Gene - Dec 18, 2026: Generic SMTP passwords must preserve internal spaces
    _set_env_creds(monkeypatch, username="relay-user", password="keep internal space")
    r_generic = client.patch(
        "/api/v1/settings",
        json={
            "email_provider": "smtp",
            "smtp_host": "relay.example.invalid",
            "smtp_from_email": "noreply@example.invalid",
        },
    )
    assert r_generic.status_code == 200, r_generic.text
    r_generic_test = client.post("/api/v1/settings/test-email", json={"to_email": "relay@example.invalid"})
    assert r_generic_test.status_code == 200, r_generic_test.text
    assert fake_smtp.sessions[-1]["login"] == ("relay-user", "keep internal space")


# Gene - Dec 18, 2026: Verify env-based smtp.gmail.com auto-detection and App Password normalization
def test_gmail_env_autodetect_and_password_normalization(isolated_env, fake_smtp, monkeypatch):
    client, _ = isolated_env
    _login_super_admin(client)

    monkeypatch.setenv("MYFLO_EMAIL_PROVIDER", "")
    monkeypatch.setenv("MYFLO_SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("MYFLO_SMTP_USERNAME", "envdocs@gmail.com")
    monkeypatch.setenv("MYFLO_SMTP_PASSWORD", "wxyz 1234 qwer 5678")
    from app.config import get_settings

    get_settings.cache_clear()

    r_cfg = client.get("/api/v1/settings")
    assert r_cfg.status_code == 200, r_cfg.text
    cfg_data = r_cfg.json()
    assert cfg_data["email_provider"] == "gmail"
    assert cfg_data["smtp_configured"] is True
    assert cfg_data["email_ready"] is True
    assert cfg_data["smtp_password_masked"] == "...5678"
    assert cfg_data["smtp_from_email"] == "envdocs@gmail.com"

    r_send = client.post("/api/v1/settings/test-email", json={"to_email": "envcheck@example.invalid"})
    assert r_send.status_code == 200, r_send.text
    assert fake_smtp.sessions[-1]["login"] == ("envdocs@gmail.com", "wxyz1234qwer5678")


# Gene - Dec 18, 2026: Reject credential writes via API, ignore legacy DB rows, and purge them on init_db
def test_env_only_credentials_reject_api_writes_and_purge_legacy_db_rows(isolated_env, fake_smtp, monkeypatch, capsys):
    client, data_dir = isolated_env
    _login_super_admin(client)

    forbidden_payloads = [
        ({"smtp_password": "secret-smtp-value"}, "secret-smtp-value"),
        ({"smtp_username": "user@example.invalid"}, "user@example.invalid"),
        ({"clear_smtp_password": True}, None),
        ({"gemini_api_key": "AIzaSecretTestValue9999"}, "AIzaSecretTestValue9999"),
        ({"resend_api_key": "re_secret_test_value_8888"}, "re_secret_test_value_8888"),
        ({"clear_resend_api_key": True}, None),
    ]
    for payload, secret_val in forbidden_payloads:
        resp = client.patch("/api/v1/settings", json=payload)
        assert resp.status_code == 400, resp.text
        assert ".env" in resp.json()["detail"]
        if secret_val:
            assert secret_val not in resp.text

    with sqlite3.connect(str(data_dir / "myflo_help.db")) as conn:
        assert conn.execute(
            "SELECT key FROM app_settings WHERE key IN ('gemini_api_key', 'resend_api_key', 'smtp_username', 'smtp_password')"
        ).fetchall() == []
        audit_dump = "\n".join(
            f"{r[0]} {r[1]} {r[2]}"
            for r in conn.execute("SELECT summary, target_label, details_json FROM audit_logs").fetchall()
        )
    for _, secret_val in forbidden_payloads:
        if secret_val:
            assert secret_val not in audit_dump

    with sqlite3.connect(str(data_dir / "myflo_help.db")) as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, ?, '2026-12-18T00:00:00Z')",
            [
                ("gemini_api_key", "legacy-gem-1234"),
                ("resend_api_key", "re_legacy_4321"),
                ("smtp_username", "legacy@gmail.com"),
                ("smtp_password", "legacy-pw-9999"),
            ],
        )
        conn.commit()

    ignored = client.get("/api/v1/settings").json()
    assert ignored["gemini_configured"] is False
    assert ignored["gemini_key_masked"] == ""
    assert ignored["resend_api_key_set"] is False
    assert ignored["resend_api_key_masked"] == ""
    assert ignored["smtp_username"] == ""
    assert ignored["smtp_password_set"] is False
    assert ignored["smtp_password_masked"] == ""

    from app.init_db import initialize_database

    capsys.readouterr()
    initialize_database(seed_welcome=False)
    out = capsys.readouterr().out
    assert "WARNING: Removed legacy SQLite app_settings credentials" in out
    assert (
        "gemini_api_key" in out
        and "resend_api_key" in out
        and "smtp_password" in out
        and "smtp_username" in out
    )
    for leaked in ("legacy-gem-1234", "re_legacy_4321", "legacy@gmail.com", "legacy-pw-9999"):
        assert leaked not in out

    with sqlite3.connect(str(data_dir / "myflo_help.db")) as conn:
        assert conn.execute(
            "SELECT key FROM app_settings WHERE key IN ('gemini_api_key', 'resend_api_key', 'smtp_username', 'smtp_password')"
        ).fetchall() == []

    _set_env_creds(monkeypatch, gemini_key="AIzaTestKey5678", resend_key="re_env_live_2468")
    env_on = client.get("/api/v1/settings").json()
    assert env_on["gemini_configured"] is True
    assert env_on["gemini_key_masked"] == "...5678"
    assert env_on["resend_api_key_set"] is True
    assert env_on["resend_api_key_masked"] == "...2468"
