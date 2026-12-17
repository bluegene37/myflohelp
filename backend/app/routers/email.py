# Gene - Dec, 17, 2026: Endpoints for staff password reset emails, document sharing emails, and SMTP test emails
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from ..auth import (
    can_view_article,
    clear_auth_cookie,
    hash_password,
    require_permission,
    require_staff,
)
from ..database import get_db, utc_now_iso
from ..models.schemas import (
    EmailArticleRequest,
    PasswordResetConfirmRequest,
    PasswordResetVerifyRequest,
    SendUserResetEmailRequest,
    TestEmailRequest,
)
from ..rate_limit import email_send_limiter, password_reset_limiter
from ..services.email_service import (
    MAX_RECIPIENTS,
    EmailDeliveryError,
    build_document_share_email,
    build_test_email,
    build_user_reset_email,
    get_smtp_config,
    is_valid_email,
    parse_recipient_emails,
    resolve_public_base_url,
    send_smtp_messages,
)
from .articles import get_article_row

router = APIRouter(prefix="/api/v1", tags=["email"])

_INVALID_RESET_MSG = "This password link is invalid, expired, or has already been used."


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _lookup_valid_reset_token(conn, raw_token: str):
    if not raw_token:
        return None
    token_hash = _hash_token(raw_token)
    now_iso = utc_now_iso()
    return conn.execute(
        """
        SELECT t.id AS token_id, t.user_id, t.expires_at,
               u.email, u.full_name, u.is_active
        FROM password_reset_tokens t
        JOIN users u ON u.id = t.user_id
        WHERE t.token_hash = ?
          AND t.used_at IS NULL
          AND t.expires_at > ?
          AND u.is_active = 1
        """,
        (token_hash, now_iso),
    ).fetchone()


@router.post("/users/{user_id}/send-reset-email")
def send_user_reset_email(
    user_id: int,
    request: Request,
    body: SendUserResetEmailRequest = Body(default_factory=SendUserResetEmailRequest),
    current_user=Depends(require_permission("users.manage")),
    conn=Depends(get_db),
):
    email_send_limiter.check(request)
    target = conn.execute(
        """
        SELECT u.*, COALESCE(l.is_super_admin, 0) AS is_super
        FROM users u
        LEFT JOIN access_levels l ON l.id = u.access_level_id
        WHERE u.id = ?
        """,
        (user_id,),
    ).fetchone()
    if not target:
        raise HTTPException(status_code=404, detail="User not found")
    if target["is_super"] and not current_user.get("is_super_admin"):
        raise HTTPException(status_code=403, detail="Only Super Admin can send a reset link for a Super Admin account")
    if not target["is_active"]:
        raise HTTPException(status_code=400, detail="Cannot send a login link to an inactive user")

    stored_login = (target["email"] or "").strip()
    requested_recipient = (body.recipient_email or "").strip()
    if is_valid_email(stored_login):
        if requested_recipient and requested_recipient.lower() != stored_login.lower():
            raise HTTPException(
                status_code=400,
                detail="This account uses an email address; reset links must go to its stored email.",
            )
        to_email = stored_login.lower()
    else:
        if not is_valid_email(requested_recipient):
            raise HTTPException(
                status_code=400,
                detail="Enter a valid recipient email address for this username account.",
            )
        to_email = requested_recipient.lower()

    cfg = get_smtp_config(conn)
    if not cfg["configured"]:
        raise HTTPException(
            status_code=503,
            detail="Email (SMTP) is not configured yet. Set it up in Studio Settings or .env.",
        )

    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires_iso = (now_dt + timedelta(hours=cfg["reset_expire_hours"])).strftime("%Y-%m-%dT%H:%M:%SZ")

    conn.execute(
        """
        INSERT INTO password_reset_tokens (user_id, token_hash, created_by, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, token_hash, current_user["id"], expires_iso, now_iso),
    )
    # Commit before SMTP network I/O so SQLite never holds a write lock while sending
    conn.commit()

    base_url = resolve_public_base_url(request, cfg)
    reset_url = f"{base_url}/reset-password?token={raw_token}"
    login_url = f"{base_url}/login"
    sender_name = (current_user.get("full_name") or current_user.get("email") or "myFLO Admin").strip()
    msg = build_user_reset_email(
        cfg=cfg,
        to_email=to_email,
        full_name=target["full_name"] or stored_login,
        login_id=stored_login,
        sender_name=sender_name,
        reset_url=reset_url,
        login_url=login_url,
    )

    try:
        result = send_smtp_messages(cfg, [msg])
    except EmailDeliveryError as exc:
        conn.execute("DELETE FROM password_reset_tokens WHERE token_hash = ?", (token_hash,))
        conn.commit()
        raise HTTPException(status_code=502, detail=f"Failed to send email: {exc}")

    if not result["sent_to"]:
        conn.execute("DELETE FROM password_reset_tokens WHERE token_hash = ?", (token_hash,))
        conn.commit()
        err_msg = result["failed"][0]["error"] if result["failed"] else "SMTP server rejected recipient"
        raise HTTPException(status_code=502, detail=f"Failed to send email: {err_msg}")

    conn.execute(
        "DELETE FROM password_reset_tokens WHERE user_id = ? AND token_hash != ? AND used_at IS NULL",
        (user_id, token_hash),
    )
    conn.execute("DELETE FROM password_reset_tokens WHERE expires_at <= ?", (now_iso,))
    conn.commit()

    return {"ok": True, "sent_to": to_email, "expires_at": expires_iso}


@router.post("/auth/password-reset/verify")
def verify_password_reset_token(
    body: PasswordResetVerifyRequest,
    request: Request,
    conn=Depends(get_db),
):
    password_reset_limiter.check(request)
    row = _lookup_valid_reset_token(conn, (body.token or "").strip())
    if not row:
        raise HTTPException(status_code=400, detail=_INVALID_RESET_MSG)
    return {
        "valid": True,
        "email": row["email"],
        "full_name": row["full_name"],
        "expires_at": row["expires_at"],
    }


@router.post("/auth/password-reset/confirm")
def confirm_password_reset(
    body: PasswordResetConfirmRequest,
    request: Request,
    response: Response,
    conn=Depends(get_db),
):
    password_reset_limiter.check(request)
    raw_token = (body.token or "").strip()
    new_password = body.password or ""
    if len(new_password) < 6 or not new_password.strip():
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    if len(new_password) > 128:
        raise HTTPException(status_code=400, detail="Password must be 128 characters or fewer.")

    row = _lookup_valid_reset_token(conn, raw_token)
    if not row:
        raise HTTPException(status_code=400, detail=_INVALID_RESET_MSG)

    now_iso = utc_now_iso()
    cur = conn.execute(
        """
        UPDATE password_reset_tokens
        SET used_at = ?
        WHERE id = ? AND used_at IS NULL AND expires_at > ?
        """,
        (now_iso, row["token_id"], now_iso),
    )
    if cur.rowcount != 1:
        raise HTTPException(status_code=400, detail=_INVALID_RESET_MSG)

    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (hash_password(new_password), row["user_id"]),
    )
    conn.execute(
        "DELETE FROM password_reset_tokens WHERE user_id = ? AND used_at IS NULL",
        (row["user_id"],),
    )
    clear_auth_cookie(response, request)
    return {"ok": True, "email": row["email"]}


@router.post("/articles/{slug_or_id}/email")
def email_article_link(
    slug_or_id: str,
    body: EmailArticleRequest,
    request: Request,
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    email_send_limiter.check(request)
    row = get_article_row(conn, slug_or_id)
    if not row:
        raise HTTPException(status_code=404, detail="Article not found")
    if not can_view_article(user, row):
        raise HTTPException(status_code=403, detail="You do not have access to this document")

    valid_emails, invalid_tokens = parse_recipient_emails(body.recipients)
    if invalid_tokens:
        raise HTTPException(status_code=400, detail=f"Invalid email address(es): {', '.join(invalid_tokens[:5])}")
    if not valid_emails:
        raise HTTPException(status_code=400, detail="Enter at least one recipient email address.")
    if len(valid_emails) > MAX_RECIPIENTS:
        raise HTTPException(status_code=400, detail=f"You can send to at most {MAX_RECIPIENTS} recipients at once.")

    cfg = get_smtp_config(conn)
    if not cfg["configured"]:
        raise HTTPException(
            status_code=503,
            detail="Email (SMTP) is not configured yet. Ask an admin to set it up in Studio Settings.",
        )

    note = (body.message or "").strip()[:2000]
    base_url = resolve_public_base_url(request, cfg)
    doc_url = f"{base_url}/docs/{row['slug']}"
    is_restricted = row["audience"] != "public" or row["status"] != "published"
    sender_name = (user.get("full_name") or user.get("email") or "myFLO Staff").strip()
    reply_to = (user.get("email") or "").strip()

    messages = [
        build_document_share_email(
            cfg=cfg,
            to_email=addr,
            article_title=row["title"] or "Help Guide",
            article_summary=row["summary"] or "",
            doc_url=doc_url,
            sender_name=sender_name,
            reply_to_email=reply_to,
            subject=body.subject,
            note=note,
            is_restricted=is_restricted,
        )
        for addr in valid_emails
    ]

    try:
        result = send_smtp_messages(cfg, messages)
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=502, detail=f"Failed to send email: {exc}")

    if not result["sent_to"]:
        err_msg = result["failed"][0]["error"] if result["failed"] else "SMTP server rejected all recipients"
        raise HTTPException(status_code=502, detail=f"Failed to send email: {err_msg}")

    return {
        "ok": True,
        "sent_to": result["sent_to"],
        "failed": result["failed"],
        "count": len(result["sent_to"]),
        "url": doc_url,
    }


@router.post("/settings/test-email")
def send_settings_test_email(
    body: TestEmailRequest,
    request: Request,
    user=Depends(require_permission("settings.manage")),
    conn=Depends(get_db),
):
    email_send_limiter.check(request)
    to_email = (body.to_email or "").strip().lower()
    if not is_valid_email(to_email):
        raise HTTPException(status_code=400, detail="Enter a valid recipient email address.")

    cfg = get_smtp_config(conn)
    if not cfg["configured"]:
        raise HTTPException(
            status_code=503,
            detail="Email (SMTP) is not configured yet. Save SMTP Host and From Email first.",
        )

    sender_name = (user.get("full_name") or user.get("email") or "Admin").strip()
    msg = build_test_email(cfg, to_email, sender_name)

    try:
        result = send_smtp_messages(cfg, [msg])
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=502, detail=f"Failed to send test email: {exc}")

    if not result["sent_to"]:
        err_msg = result["failed"][0]["error"] if result["failed"] else "SMTP server rejected recipient"
        raise HTTPException(status_code=502, detail=f"Failed to send test email: {err_msg}")

    return {"ok": True, "sent_to": to_email}
