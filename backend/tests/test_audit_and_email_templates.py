# Gene - Dec 17, 2026: Automated tests for fast Audit Trail, Email Delivery Logs, and Email Templates
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import re
import secrets
import smtplib
import sqlite3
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


class _FakeSmtpRecorder:
    def __init__(self):
        self.sessions = []
        self.messages = []
        self.connect_error = None
        self.fail_recipients = set()


class _FakeSmtpClient:
    def __init__(self, recorder: _FakeSmtpRecorder, host: str, port: int, use_ssl: bool):
        self._rec = recorder
        self._session = {"host": host, "port": port, "use_ssl": use_ssl}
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
        return (220, b"ready")

    def login(self, user: str, password: str):
        return (235, b"authenticated")

    def send_message(self, msg):
        to_addr = str(msg["To"] or "").strip().lower()
        if to_addr in self._rec.fail_recipients:
            raise smtplib.SMTPRecipientsRefused({to_addr: (550, b"Mailbox unavailable")})
        self._rec.messages.append(msg)
        return {}


@pytest.fixture()
def fake_smtp(monkeypatch: pytest.MonkeyPatch):
    # for var in (
    #     "MYFLO_PUBLIC_BASE_URL",
    #     "MYFLO_SMTP_HOST",
    #     "MYFLO_SMTP_USERNAME",
    #     "MYFLO_SMTP_PASSWORD",
    #     "MYFLO_SMTP_FROM_EMAIL",
    #     "MYFLO_SMTP_FROM_NAME",
    # ):
    #     monkeypatch.setenv(var, "")
    # Gene - Dec, 17, 2026: Isolate provider and Resend env vars during SMTP template tests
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
def _configure_smtp(client, monkeypatch: pytest.MonkeyPatch, smtp_password: str = ""):
    pw = smtp_password or f"smtp_{secrets.token_urlsafe(10)}"
    monkeypatch.setenv("MYFLO_SMTP_USERNAME", "mailer@example.invalid")
    monkeypatch.setenv("MYFLO_SMTP_PASSWORD", pw)
    from app.config import get_settings

    get_settings.cache_clear()
    resp = client.patch(
        "/api/v1/settings",
        json={
            "smtp_host": "smtp.example.invalid",
            "smtp_port": 587,
            "smtp_use_tls": True,
            "smtp_use_ssl": False,
            "smtp_from_email": "noreply@example.invalid",
            "smtp_from_name": "myFLO Help Center",
            "public_base_url": "https://help.example.invalid",
        },
    )
    assert resp.status_code == 200, resp.text
    return pw


def test_audit_trail_captures_auth_crud_and_masks_secrets(isolated_env):
    client, data_dir = isolated_env

    # Gene - Dec 17, 2026: Failed login must commit an audit entry even though 401 is raised
    r_fail = _login(client, "intruder@example.invalid", "bad-pass")
    assert r_fail.status_code == 401

    _login_super_admin(client)

    # Gene - Dec 17, 2026: Create, update (with formula-like title for CSV safety test), transition, and delete article
    r_art = client.post(
        "/api/v1/articles",
        json={
            "title": "=CMD('calc')",
            "audience": "public",
            "status": "draft",
            "content_md": "Initial body",
        },
    )
    assert r_art.status_code == 201
    art_id = r_art.json()["id"]

    assert client.patch(f"/api/v1/articles/{art_id}", json={"summary": "Updated summary"}).status_code == 200
    assert client.post(f"/api/v1/articles/{art_id}/status", json={"status": "published"}).status_code == 200
    assert client.delete(f"/api/v1/articles/{art_id}").status_code == 200

    # Gene - Dec 17, 2026: Create and update staff user, and update settings with secrets
    user_pw = f"Usr_{secrets.token_urlsafe(8)}!1"
    r_usr = client.post(
        "/api/v1/users",
        json={"email": "auditee@example.invalid", "full_name": "Auditee", "password": user_pw, "role": "editor"},
    )
    assert r_usr.status_code == 201
    uid = r_usr.json()["id"]
    assert client.patch(f"/api/v1/users/{uid}", json={"full_name": "Auditee Renamed"}).status_code == 200

    # Gene - Dec 18, 2026: Reject credential writes via /api/v1/settings and ensure secrets are neither stored nor leaked
    smtp_secret = f"SmtpSec_{secrets.token_urlsafe(12)}"
    gemini_secret = f"GemSec_{secrets.token_urlsafe(12)}"
    r_reject = client.patch(
        "/api/v1/settings",
        json={"smtp_password": smtp_secret, "gemini_api_key": gemini_secret},
    )
    assert r_reject.status_code == 400
    assert smtp_secret not in r_reject.text
    assert gemini_secret not in r_reject.text

    # Gene - Dec 17, 2026: Verify secrets never appear anywhere in audit_logs or app_settings
    with sqlite3.connect(str(data_dir / "myflo_help.db")) as conn:
        dump = "\n".join(
            f"{r[0]} {r[1]} {r[2]}"
            for r in conn.execute("SELECT summary, target_label, details_json FROM audit_logs").fetchall()
        )
        secret_rows = conn.execute(
            "SELECT key FROM app_settings WHERE key IN ('gemini_api_key', 'resend_api_key', 'smtp_username', 'smtp_password')"
        ).fetchall()
    assert secret_rows == []
    assert smtp_secret not in dump
    assert gemini_secret not in dump
    assert user_pw not in dump

    # Gene - Dec 17, 2026: Filters: failed auth entry is present
    failed_res = client.get("/api/v1/audit-logs?entity_type=auth&status=failed").json()
    assert any(i["action"] == "auth.login" and i["target_label"] == "intruder@example.invalid" for i in failed_res["items"])

    # Gene - Dec 17, 2026: Search filter
    search_res = client.get("/api/v1/audit-logs?q=Auditee").json()
    assert len(search_res["items"]) >= 2

    # Gene - Dec 17, 2026: Keyset pagination yields disjoint ordered pages
    page1 = client.get("/api/v1/audit-logs?limit=2").json()
    assert len(page1["items"]) == 2
    assert page1["has_more"] is True
    assert page1["next_cursor"] == page1["items"][-1]["id"]
    assert isinstance(page1["query_ms"], (int, float))

    page2 = client.get(f"/api/v1/audit-logs?limit=2&before_id={page1['next_cursor']}").json()
    assert len(page2["items"]) == 2
    ids_p1 = {x["id"] for x in page1["items"]}
    ids_p2 = {x["id"] for x in page2["items"]}
    assert ids_p1.isdisjoint(ids_p2)
    assert max(ids_p2) < min(ids_p1)

    # Gene - Dec 17, 2026: CSV export includes formula neutralization for leading '='
    csv_resp = client.get("/api/v1/audit-logs/export")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers.get("content-type", "")
    assert "'=CMD('calc')" in csv_resp.text


def test_audit_prune_and_rbac_enforcement(isolated_env):
    client, data_dir = isolated_env
    _login_super_admin(client)

    levels = {l["slug"]: l for l in client.get("/api/v1/access-levels").json()["items"]}
    sup_pw = f"Sup_{secrets.token_urlsafe(8)}!1"
    adm_pw = f"Adm_{secrets.token_urlsafe(8)}!1"
    client.post(
        "/api/v1/users",
        json={
            "email": "sup-audit@example.invalid",
            "full_name": "Support User",
            "password": sup_pw,
            "role": "support",
            "access_level_id": levels["support"]["id"],
        },
    )
    client.post(
        "/api/v1/users",
        json={
            "email": "adm-audit@example.invalid",
            "full_name": "Ops Admin",
            "password": adm_pw,
            "role": "admin",
            "access_level_id": levels["admin"]["id"],
        },
    )

    # Gene - Dec 17, 2026: Support user cannot view logs or manage email templates, but CAN list active document_share templates
    client.post("/api/v1/auth/logout")
    assert _login(client, "sup-audit@example.invalid", sup_pw).status_code == 200
    assert client.get("/api/v1/audit-logs").status_code == 403
    assert client.get("/api/v1/email-logs").status_code == 403
    assert client.get("/api/v1/email-templates").status_code == 403
    assert (
        client.post(
            "/api/v1/email-templates",
            json={"name": "X", "subject_template": "S", "body_text": "B"},
        ).status_code
        == 403
    )
    assert client.get("/api/v1/email-templates?category=document_share&active_only=true").status_code == 200

    # Gene - Dec 17, 2026: Standard Admin can view logs and manage email templates, but CANNOT prune audit logs
    client.post("/api/v1/auth/logout")
    assert _login(client, "adm-audit@example.invalid", adm_pw).status_code == 200
    assert client.get("/api/v1/audit-logs").status_code == 200
    assert client.get("/api/v1/email-logs").status_code == 200
    assert client.post("/api/v1/audit-logs/prune", json={"older_than_days": 30}).status_code == 403

    # Gene - Dec 17, 2026: Insert an aged audit record and prune it as Super Admin
    old_iso = (datetime.now(timezone.utc) - timedelta(days=45)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with sqlite3.connect(str(data_dir / "myflo_help.db")) as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (action, entity_type, target_label, summary, status, created_at)
            VALUES ('legacy.event', 'article', 'Old Doc', 'Aged entry', 'success', ?)
            """,
            (old_iso,),
        )
        conn.commit()

    client.post("/api/v1/auth/logout")
    _login_super_admin(client)
    prune_resp = client.post("/api/v1/audit-logs/prune", json={"older_than_days": 30})
    assert prune_resp.status_code == 200
    assert prune_resp.json()["deleted"] == 1

    logs_after = client.get("/api/v1/audit-logs?action=audit.prune").json()["items"]
    assert len(logs_after) == 1
    assert logs_after[0]["details"]["deleted"] == 1


def test_email_logs_record_sent_failed_partial_and_redact_reset_tokens(isolated_env, fake_smtp, monkeypatch):
    client, _ = isolated_env
    _login_super_admin(client)
    smtp_pw = _configure_smtp(client, monkeypatch)

    levels = {l["slug"]: l for l in client.get("/api/v1/access-levels").json()["items"]}
    usr_pw = f"Usr_{secrets.token_urlsafe(8)}!1"
    staff = client.post(
        "/api/v1/users",
        json={
            "email": "reset-target@example.invalid",
            "full_name": "Reset Target",
            "password": usr_pw,
            "role": "editor",
            "access_level_id": levels["editor"]["id"],
        },
    ).json()

    # Gene - Dec 17, 2026: 1. Password reset email logs sent entry with raw token redacted from body_preview
    r_reset = client.post(f"/api/v1/users/{staff['id']}/send-reset-email")
    assert r_reset.status_code == 200
    plain_reset = fake_smtp.messages[-1].get_body(preferencelist=("plain",)).get_content()
    m = re.search(r"/reset-password\?token=([A-Za-z0-9_-]+)", plain_reset)
    assert m
    raw_token = m.group(1)

    reset_logs = client.get("/api/v1/email-logs?template_key=user_reset").json()["items"]
    assert len(reset_logs) == 1
    assert reset_logs[0]["status"] == "sent"
    assert reset_logs[0]["recipient_email"] == "reset-target@example.invalid"
    assert "[REDACTED]" in reset_logs[0]["body_preview"]
    assert raw_token not in reset_logs[0]["body_preview"]

    # Gene - Dec 17, 2026: 2. Partial delivery failure logs 1 sent + 1 failed row
    art = client.post(
        "/api/v1/articles",
        json={"title": "Share Guide", "audience": "public", "status": "published", "content_md": "Guide text"},
    ).json()

    fake_smtp.fail_recipients = {"bad@example.invalid"}
    r_partial = client.post(
        f"/api/v1/articles/{art['slug']}/email",
        json={"recipients": "good@example.invalid, bad@example.invalid"},
    )
    assert r_partial.status_code == 200

    # Gene - Dec 17, 2026: 3. Connection error logs failed row and scrubs SMTP password
    fake_smtp.fail_recipients = set()
    fake_smtp.connect_error = smtplib.SMTPAuthenticationError(535, f"Invalid login {smtp_pw}".encode("utf-8"))
    r_err = client.post(
        f"/api/v1/articles/{art['slug']}/email",
        json={"recipients": "down@example.invalid"},
    )
    assert r_err.status_code == 502
    fake_smtp.connect_error = None

    logs_resp = client.get("/api/v1/email-logs").json()
    assert logs_resp["summary"]["sent_24h"] == 2
    assert logs_resp["summary"]["failed_24h"] == 2
    assert logs_resp["summary"]["sent_30d"] == 2
    assert logs_resp["summary"]["failed_30d"] == 2

    failed_only = client.get("/api/v1/email-logs?status=failed").json()["items"]
    assert len(failed_only) == 2
    assert all(smtp_pw not in (item["error_message"] or "") for item in failed_only)

    p1 = client.get("/api/v1/email-logs?limit=2").json()
    p2 = client.get(f"/api/v1/email-logs?limit=2&before_id={p1['next_cursor']}").json()
    assert {x["id"] for x in p1["items"]}.isdisjoint({x["id"] for x in p2["items"]})

    csv_resp = client.get("/api/v1/email-logs/export")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers.get("content-type", "")
    assert "good@example.invalid" in csv_resp.text


def test_email_templates_crud_preview_reset_test_send_and_xss_safety(isolated_env, fake_smtp, monkeypatch):
    client, _ = isolated_env
    _login_super_admin(client)
    _configure_smtp(client, monkeypatch)

    # Gene - Dec 17, 2026: All 3 built-ins seeded and protected from deletion
    list_res = client.get("/api/v1/email-templates")
    assert list_res.status_code == 200
    by_key = {t["template_key"]: t for t in list_res.json()["items"]}
    assert {"user_reset", "document_share", "test_email"} <= set(by_key.keys())
    assert client.delete(f"/api/v1/email-templates/{by_key['document_share']['id']}").status_code == 400

    # Gene - Dec 17, 2026: Variables endpoint works
    vars_res = client.get("/api/v1/email-templates/variables")
    assert vars_res.status_code == 200
    assert "document_share" in vars_res.json()["variables"]

    # Gene - Dec 17, 2026: Preview escapes XSS and rejects invalid accent hex
    bad_prev = client.post(
        "/api/v1/email-templates/preview",
        json={"category": "document_share", "accent_color": "red"},
    )
    assert bad_prev.status_code == 400

    prev = client.post(
        "/api/v1/email-templates/preview",
        json={
            "category": "document_share",
            "subject_template": "Update: {{article_title}}",
            "heading_template": "Guide Shared",
            "body_text": "Hello <script>alert(1)</script> from {{sender_name}}",
            "cta_label": "Read Now",
            "accent_color": "#0A8F5C",
        },
    )
    assert prev.status_code == 200
    assert "<script>" not in prev.json()["html"]
    assert "&lt;script&gt;" in prev.json()["html"]

    # Gene - Dec 17, 2026: Create custom document_share template and send using its template_key
    created = client.post(
        "/api/v1/email-templates",
        json={
            "name": "Customer Release Bulletin",
            "category": "document_share",
            "subject_template": "[Release] {{article_title}}",
            "heading_template": "Release Highlight",
            "body_text": "Hi team,\n\n{{sender_name}} shared an important update.",
            "cta_label": "View Release Notes",
            "accent_color": "#1D4ED8",
            "footer_text": "myFLO Customer Success",
        },
    )
    assert created.status_code == 201, created.text
    custom_tpl = created.json()

    art = client.post(
        "/api/v1/articles",
        json={"title": "November Release", "audience": "public", "status": "published", "content_md": "Highlights"},
    ).json()
    r_share = client.post(
        f"/api/v1/articles/{art['slug']}/email",
        json={"recipients": "customer@example.invalid", "template_key": custom_tpl["template_key"]},
    )
    assert r_share.status_code == 200
    sent_msg = fake_smtp.messages[-1]
    assert sent_msg["Subject"] == "[Release] November Release"
    sent_html = sent_msg.get_body(preferencelist=("html",)).get_content()
    assert "#1D4ED8" in sent_html
    assert "View Release Notes" in sent_html
    assert "myFLO Customer Success" in sent_html

    share_logs = client.get(f"/api/v1/email-logs?template_key={custom_tpl['template_key']}").json()["items"]
    assert len(share_logs) == 1
    assert share_logs[0]["status"] == "sent"

    # Gene - Dec 17, 2026: Edit built-in template then reset to default
    doc_tpl_id = by_key["document_share"]["id"]
    orig_subject = by_key["document_share"]["subject_template"]
    upd = client.patch(
        f"/api/v1/email-templates/{doc_tpl_id}",
        json={"subject_template": "Custom Builtin {{article_title}}"},
    )
    assert upd.status_code == 200
    assert upd.json()["subject_template"] == "Custom Builtin {{article_title}}"

    reset = client.post(f"/api/v1/email-templates/{doc_tpl_id}/reset")
    assert reset.status_code == 200
    assert reset.json()["subject_template"] == orig_subject

    # Gene - Dec 17, 2026: Test-send template preview and delete custom template
    ts = client.post(
        f"/api/v1/email-templates/{custom_tpl['id']}/test-send",
        json={"to_email": "tester@example.invalid"},
    )
    assert ts.status_code == 200
    assert ts.json()["sent_to"] == "tester@example.invalid"

    assert client.delete(f"/api/v1/email-templates/{custom_tpl['id']}").status_code == 200


def test_existing_admin_access_level_backfills_new_audit_and_template_keys(tmp_path: Path, monkeypatch):
    data_dir = tmp_path / "upgrade_admin"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_file = data_dir / "myflo_help.db"

    monkeypatch.setenv("MYFLO_HELP_DATA_DIR", str(data_dir))
    monkeypatch.setenv("MYFLO_JWT_SECRET", secrets.token_hex(32))
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_EMAIL", "admin@example.invalid")
    monkeypatch.setenv("MYFLO_DEFAULT_ADMIN_PASSWORD", secrets.token_urlsafe(14))

    from app.config import get_settings
    from app.init_db import initialize_database

    get_settings.cache_clear()
    initialize_database(seed_welcome=False)

    # Gene - Dec 17, 2026: Simulate an existing admin row missing new keys while keeping an explicit audit_logs=False override
    with sqlite3.connect(str(db_file)) as conn:
        conn.execute(
            """
            UPDATE access_levels
            SET menus_json = '{"dashboard": true, "audit_logs": false}',
                permissions_json = '{"settings.manage": true}'
            WHERE slug = 'admin'
            """
        )
        conn.commit()

    initialize_database(seed_welcome=False)

    import json

    with sqlite3.connect(str(db_file)) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT menus_json, permissions_json FROM access_levels WHERE slug = 'admin'").fetchone()
    menus = json.loads(row["menus_json"])
    perms = json.loads(row["permissions_json"])
    get_settings.cache_clear()

    assert menus["email_templates"] is True
    assert menus["audit_logs"] is False
    assert perms["email_templates.manage"] is True
    assert perms["audit.view"] is True
    assert perms["email_logs.view"] is True
