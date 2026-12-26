# Gene - Dec, 17, 2026: Endpoints for staff password reset emails, document sharing emails, and SMTP test emails
from datetime import datetime, timedelta, timezone
import hashlib
# Gene - Dec, 17, 2026: Parse webhook JSON payloads and check webhook secret settings
import json
import secrets
import time
from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from ..auth import (
    can_view_article,
    clear_auth_cookie,
    # Gene - Dec 26, 2026: Prevent non-Super-Admin users.manage callers from resetting higher-privileged accounts
    ensure_can_manage_target_user,
    hash_password,
    require_permission,
    require_staff,
)
from ..config import get_settings
from ..database import get_db, utc_now_iso
# from ..models.schemas import (
#     EmailArticleRequest,
#     PasswordResetConfirmRequest,
#     PasswordResetVerifyRequest,
#     SendUserResetEmailRequest,
#     TestEmailRequest,
# )
# from ..rate_limit import email_send_limiter, password_reset_limiter
from ..models.schemas import (
    # Gene - Dec, 25, 2026: enforce 72-byte ceiling on password reset confirmation
    MAX_PASSWORD_BYTES,
    MIN_PASSWORD_LENGTH,
    EmailArticleRequest,
    ForgotPasswordRequest,
    PasswordResetConfirmRequest,
    PasswordResetVerifyRequest,
    SendUserResetEmailRequest,
    TestEmailRequest,
)
from ..rate_limit import email_send_limiter, forgot_password_limiter, password_reset_limiter, webhook_limiter
from ..services.audit_service import log_audit, log_email_delivery
from ..services.email_service import (
    MAX_RECIPIENTS,
    EmailDeliveryError,
    build_document_share_email,
    build_test_email,
    build_user_reset_email,
    extract_plain_preview,
    get_email_template_for_send,
    get_email_unavailable_reason,
    get_smtp_config,
    is_valid_email,
    parse_recipient_emails,
    resolve_public_base_url,
    # send_smtp_messages,
    # Gene - Dec, 17, 2026: Dispatch via Resend API or SMTP depending on active provider
    send_email_messages,
    verify_resend_webhook_signature,
)
from .articles import get_article_row

router = APIRouter(prefix="/api/v1", tags=["email"])

_INVALID_RESET_MSG = "This password link is invalid, expired, or has already been used."


# Gene - Dec, 17, 2026: Format active provider and sender email for error messages
def _sender_desc(cfg: dict) -> str:
    label = cfg.get("provider_label") or "SMTP"
    from_addr = (cfg.get("from_email") or "").strip()
    return f"{label} ({from_addr})" if from_addr else label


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


# Gene - Dec, 17, 2026: Shared reset token creation and email dispatch for admin links, invites, and forgot-password
def create_password_reset_token(
    conn,
    user_id: int,
    expire_hours: int,
    created_by: int | None = None,
    revoke_existing: bool = False,
) -> tuple[str, str, str]:
    """Create and persist a one-time hashed password reset token."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    now_dt = datetime.now(timezone.utc)
    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    expires_iso = (now_dt + timedelta(hours=expire_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    if revoke_existing:
        conn.execute(
            "DELETE FROM password_reset_tokens WHERE user_id = ? AND used_at IS NULL",
            (user_id,),
        )
        conn.execute("DELETE FROM password_reset_tokens WHERE expires_at <= ?", (now_iso,))
    conn.execute(
        """
        INSERT INTO password_reset_tokens (user_id, token_hash, created_by, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, token_hash, created_by, expires_iso, now_iso),
    )
    conn.commit()
    return raw_token, token_hash, expires_iso


def send_reset_email_for_user(
    conn,
    request: Request,
    target,
    to_email: str,
    cfg: dict,
    *,
    actor_user: dict | None = None,
    sender_name: str = "",
    audit_action: str = "email.reset_send",
) -> dict:
    """Create a reset token, send the user_reset template, and log email + audit status."""
    user_id = target["id"]
    stored_login = (target["email"] or "").strip()
    actor_email = to_email if actor_user is None else ""
    raw_token, token_hash, expires_iso = create_password_reset_token(
        conn,
        user_id,
        cfg["reset_expire_hours"],
        created_by=actor_user["id"] if actor_user else None,
        revoke_existing=False,
    )
    now_iso = utc_now_iso()
    base_url = resolve_public_base_url(request, cfg)
    reset_url = f"{base_url}/reset-password?token={raw_token}"
    login_url = f"{base_url}/login"
    resolved_sender = (
        sender_name
        or ((actor_user.get("full_name") or actor_user.get("email")) if actor_user else "")
        or cfg.get("site_name")
        or "myFLO Admin"
    ).strip()
    tpl = get_email_template_for_send(conn, "user_reset")
    tpl_key = (tpl or {}).get("template_key") or "user_reset"
    msg = build_user_reset_email(
        cfg=cfg,
        to_email=to_email,
        full_name=target["full_name"] or stored_login,
        login_id=stored_login,
        sender_name=resolved_sender,
        reset_url=reset_url,
        login_url=login_url,
        template=tpl,
    )
    preview_text = extract_plain_preview(msg, redact_tokens=True)

    t0 = time.perf_counter()
    try:
        result = send_email_messages(cfg, [msg], template_category="user_reset")
    except EmailDeliveryError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        conn.execute("DELETE FROM password_reset_tokens WHERE token_hash = ?", (token_hash,))
        log_email_delivery(
            conn,
            template_key=tpl_key,
            recipient_email=to_email,
            subject=msg["Subject"],
            status="failed",
            error_message=str(exc),
            smtp_host=cfg["delivery_host"],
            smtp_port=cfg["delivery_port"],
            from_email=cfg["from_email"],
            user=actor_user,
            related_entity_type="user",
            related_entity_id=user_id,
            related_label=stored_login,
            body_preview=preview_text,
            duration_ms=duration_ms,
            request=request,
        )
        log_audit(
            conn,
            action=audit_action,
            entity_type="user",
            entity_id=user_id,
            target_label=to_email,
            summary=f"Failed sending password reset email to {to_email}",
            user=actor_user,
            actor_email=actor_email,
            status="failed",
            request=request,
            details={"template_key": tpl_key, "error": str(exc)},
            commit=True,
        )
        raise

    duration_ms = int((time.perf_counter() - t0) * 1000)
    if not result["sent_to"]:
        conn.execute("DELETE FROM password_reset_tokens WHERE token_hash = ?", (token_hash,))
        err_msg = result["failed"][0]["error"] if result["failed"] else f"{cfg['provider_label']} rejected recipient"
        log_email_delivery(
            conn,
            template_key=tpl_key,
            recipient_email=to_email,
            subject=msg["Subject"],
            status="failed",
            error_message=err_msg,
            smtp_host=cfg["delivery_host"],
            smtp_port=cfg["delivery_port"],
            from_email=cfg["from_email"],
            user=actor_user,
            related_entity_type="user",
            related_entity_id=user_id,
            related_label=stored_login,
            body_preview=preview_text,
            duration_ms=duration_ms,
            request=request,
        )
        log_audit(
            conn,
            action=audit_action,
            entity_type="user",
            entity_id=user_id,
            target_label=to_email,
            summary=f"{cfg['provider_label']} rejected password reset email to {to_email}",
            user=actor_user,
            actor_email=actor_email,
            status="failed",
            request=request,
            details={"template_key": tpl_key, "error": err_msg},
            commit=True,
        )
        raise EmailDeliveryError(err_msg)

    msg_id = (result.get("message_ids") or {}).get(to_email, "")
    log_email_delivery(
        conn,
        template_key=tpl_key,
        recipient_email=to_email,
        subject=msg["Subject"],
        status="sent",
        smtp_host=cfg["delivery_host"],
        smtp_port=cfg["delivery_port"],
        from_email=cfg["from_email"],
        provider_message_id=msg_id,
        user=actor_user,
        related_entity_type="user",
        related_entity_id=user_id,
        related_label=stored_login,
        body_preview=preview_text,
        duration_ms=duration_ms,
        request=request,
    )
    log_audit(
        conn,
        action=audit_action,
        entity_type="user",
        entity_id=user_id,
        target_label=to_email,
        summary=f"Sent password reset email to {to_email}",
        user=actor_user,
        actor_email=actor_email,
        request=request,
        details={"template_key": tpl_key},
    )
    conn.execute(
        "DELETE FROM password_reset_tokens WHERE user_id = ? AND token_hash != ? AND used_at IS NULL",
        (user_id, token_hash),
    )
    conn.execute("DELETE FROM password_reset_tokens WHERE expires_at <= ?", (now_iso,))
    conn.commit()
    return {
        "ok": True,
        "sent_to": to_email,
        "expires_at": expires_iso,
        "provider": cfg["provider"],
        "from_email": cfg["from_email"],
    }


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
    # Gene - Dec 26, 2026: Enforce subset delegation before dispatching reset emails
    ensure_can_manage_target_user(conn, current_user, target)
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
    if not cfg["ready"]:
        raise HTTPException(
            status_code=503,
            detail=get_email_unavailable_reason(cfg, "Set it up in Studio Settings or .env."),
        )

    # Gene - Dec, 17, 2026: Delegate token creation, template sending, and logging to shared helper
    # raw_token = secrets.token_urlsafe(32)
    # ...
    # return {"ok": True, "sent_to": to_email, "expires_at": expires_iso, "provider": cfg["provider"], "from_email": cfg["from_email"]}
    try:
        return send_reset_email_for_user(
            conn,
            request,
            target,
            to_email,
            cfg,
            actor_user=current_user,
            sender_name=(current_user.get("full_name") or current_user.get("email") or "myFLO Admin").strip(),
            audit_action="email.reset_send",
        )
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=502, detail=f"Failed to send email via {_sender_desc(cfg)}: {exc}")


# Gene - Dec, 17, 2026: Admin endpoint to generate a one-time reset URL without sending email
@router.post("/users/{user_id}/create-reset-link")
def create_user_reset_link(
    user_id: int,
    request: Request,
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
        raise HTTPException(status_code=403, detail="Only Super Admin can create a reset link for a Super Admin account")
    # Gene - Dec 26, 2026: Enforce subset delegation before generating one-time takeover reset links
    ensure_can_manage_target_user(conn, current_user, target)
    if not target["is_active"]:
        raise HTTPException(status_code=400, detail="Cannot create a reset link for an inactive user")

    cfg = get_smtp_config(conn)
    raw_token, _, expires_iso = create_password_reset_token(
        conn,
        user_id,
        cfg["reset_expire_hours"],
        created_by=current_user["id"],
        revoke_existing=True,
    )
    base_url = resolve_public_base_url(request, cfg)
    reset_url = f"{base_url}/reset-password?token={raw_token}"
    log_audit(
        conn,
        action="auth.reset_link_created",
        entity_type="user",
        entity_id=user_id,
        target_label=target["email"],
        summary=f"Generated one-time password reset link for {target['email']}",
        user=current_user,
        request=request,
        details={"expires_at": expires_iso},
        commit=True,
    )
    return {
        "ok": True,
        "reset_url": reset_url,
        "expires_at": expires_iso,
        "email": target["email"],
    }


# Gene - Dec, 17, 2026: Public self-service forgot-password endpoint with generic 200 response
@router.post("/auth/forgot-password")
def forgot_password(
    body: ForgotPasswordRequest,
    request: Request,
    conn=Depends(get_db),
):
    forgot_password_limiter.check(request)
    cfg = get_smtp_config(conn)
    if not cfg["ready"]:
        raise HTTPException(
            status_code=503,
            detail=get_email_unavailable_reason(cfg, "Ask an administrator to reset your password."),
        )

    generic = {
        "ok": True,
        "message": "If an active account matches that email, a password reset link has been sent.",
    }
    email = (body.email or "").strip().lower()
    if is_valid_email(email):
        target = conn.execute(
            "SELECT id, email, full_name, is_active FROM users WHERE LOWER(email) = ? AND is_active = 1",
            (email,),
        ).fetchone()
        if target:
            try:
                send_reset_email_for_user(
                    conn,
                    request,
                    target,
                    email,
                    cfg,
                    actor_user=None,
                    sender_name=cfg["site_name"],
                    audit_action="auth.forgot_password_send",
                )
            except EmailDeliveryError:
                pass
    return generic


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
    # if len(new_password) < 6 or not new_password.strip():
    #     raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    # Gene - Dec, 17, 2026: Enforce minimum 8-char password on reset confirmation
    if len(new_password) < MIN_PASSWORD_LENGTH or not new_password.strip():
        raise HTTPException(status_code=400, detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    # if len(new_password) > 128:
    #     raise HTTPException(status_code=400, detail="Password must be 128 characters or fewer.")
    # Gene - Dec, 25, 2026: enforce bcrypt 72-byte ceiling on reset confirmation
    if len(new_password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise HTTPException(status_code=400, detail=f"Password must be {MAX_PASSWORD_BYTES} bytes or fewer.")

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

    # conn.execute(
    #     "UPDATE users SET password_hash = ? WHERE id = ?",
    #     (hash_password(new_password), row["user_id"]),
    # )
    # Gene - Dec, 17, 2026: Bump token_version on reset so existing JWT sessions expire immediately
    conn.execute(
        "UPDATE users SET password_hash = ?, token_version = COALESCE(token_version, 1) + 1 WHERE id = ?",
        (hash_password(new_password), row["user_id"]),
    )
    conn.execute(
        "DELETE FROM password_reset_tokens WHERE user_id = ? AND used_at IS NULL",
        (row["user_id"],),
    )
    # Gene - Dec 17, 2026: Record completed password reset in audit trail without token or password
    log_audit(
        conn,
        action="auth.password_reset",
        entity_type="user",
        entity_id=row["user_id"],
        target_label=row["email"],
        summary=f"Password reset completed via link for {row['email']}",
        actor_email=row["email"],
        actor_name=row["full_name"] or row["email"],
        request=request,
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
    if not cfg["ready"]:
        raise HTTPException(
            status_code=503,
            detail=get_email_unavailable_reason(cfg, "Ask an admin to set it up in Studio Settings."),
        )

    # Gene - Dec 17, 2026: Resolve requested or default document_share template before building messages
    tpl = get_email_template_for_send(conn, "document_share", body.template_key)
    if body.template_key and body.template_key.strip() and not tpl:
        raise HTTPException(status_code=400, detail="Email template not found")
    tpl_key = (tpl or {}).get("template_key") or "document_share"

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
            template=tpl,
        )
        for addr in valid_emails
    ]
    msg_by_recipient = {addr: m for addr, m in zip(valid_emails, messages)}

    t0 = time.perf_counter()
    try:
        # result = send_smtp_messages(cfg, messages, template_category="document_share")
        result = send_email_messages(cfg, messages, template_category="document_share")
    except EmailDeliveryError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        for addr in valid_emails:
            m = msg_by_recipient[addr]
            log_email_delivery(
                conn,
                template_key=tpl_key,
                recipient_email=addr,
                subject=m["Subject"],
                status="failed",
                error_message=str(exc),
                # smtp_host=cfg["host"],
                # smtp_port=cfg["port"],
                smtp_host=cfg["delivery_host"],
                smtp_port=cfg["delivery_port"],
                from_email=cfg["from_email"],
                user=user,
                related_entity_type="article",
                related_entity_id=row["id"],
                related_label=row["title"] or "",
                body_preview=extract_plain_preview(m),
                duration_ms=duration_ms,
                request=request,
            )
        log_audit(
            conn,
            action="email.document_share",
            entity_type="article",
            entity_id=row["id"],
            target_label=row["title"] or "",
            summary=f"Failed emailing guide '{row['title']}' to {len(valid_emails)} recipient(s)",
            user=user,
            status="failed",
            request=request,
            details={"sent_count": 0, "failed_count": len(valid_emails), "template_key": tpl_key, "error": str(exc)},
            commit=True,
        )
        # raise HTTPException(status_code=502, detail=f"Failed to send email: {exc}")
        # Gene - Dec, 17, 2026: Include active provider and sender address in share delivery errors
        raise HTTPException(status_code=502, detail=f"Failed to send email via {_sender_desc(cfg)}: {exc}")

    duration_ms = int((time.perf_counter() - t0) * 1000)
    # Gene - Dec, 17, 2026: Record provider message ID for webhook delivery updates
    share_msg_ids = result.get("message_ids") or {}
    for addr in result["sent_to"]:
        m = msg_by_recipient.get(addr)
        log_email_delivery(
            conn,
            template_key=tpl_key,
            recipient_email=addr,
            subject=m["Subject"] if m else "",
            status="sent",
            # smtp_host=cfg["host"],
            # smtp_port=cfg["port"],
            smtp_host=cfg["delivery_host"],
            smtp_port=cfg["delivery_port"],
            from_email=cfg["from_email"],
            provider_message_id=share_msg_ids.get(addr, ""),
            user=user,
            related_entity_type="article",
            related_entity_id=row["id"],
            related_label=row["title"] or "",
            body_preview=extract_plain_preview(m) if m else "",
            duration_ms=duration_ms,
            request=request,
        )
    for item in result["failed"]:
        addr = item["email"]
        m = msg_by_recipient.get(addr)
        log_email_delivery(
            conn,
            template_key=tpl_key,
            recipient_email=addr,
            subject=m["Subject"] if m else "",
            status="failed",
            error_message=item["error"],
            # smtp_host=cfg["host"],
            # smtp_port=cfg["port"],
            smtp_host=cfg["delivery_host"],
            smtp_port=cfg["delivery_port"],
            from_email=cfg["from_email"],
            user=user,
            related_entity_type="article",
            related_entity_id=row["id"],
            related_label=row["title"] or "",
            body_preview=extract_plain_preview(m) if m else "",
            duration_ms=duration_ms,
            request=request,
        )

    if not result["sent_to"]:
        # err_msg = result["failed"][0]["error"] if result["failed"] else "SMTP server rejected all recipients"
        err_msg = result["failed"][0]["error"] if result["failed"] else f"{cfg['provider_label']} rejected all recipients"
        log_audit(
            conn,
            action="email.document_share",
            entity_type="article",
            entity_id=row["id"],
            target_label=row["title"] or "",
            # summary=f"SMTP rejected sharing guide '{row['title']}'",
            summary=f"{cfg['provider_label']} rejected sharing guide '{row['title']}'",
            user=user,
            status="failed",
            request=request,
            details={"sent_count": 0, "failed_count": len(result["failed"]), "template_key": tpl_key, "error": err_msg},
            commit=True,
        )
        # raise HTTPException(status_code=502, detail=f"Failed to send email: {err_msg}")
        raise HTTPException(status_code=502, detail=f"Failed to send email via {_sender_desc(cfg)}: {err_msg}")

    log_audit(
        conn,
        action="email.document_share",
        entity_type="article",
        entity_id=row["id"],
        target_label=row["title"] or "",
        summary=f"Shared guide '{row['title']}' with {len(result['sent_to'])} recipient(s)",
        user=user,
        request=request,
        details={"sent_count": len(result['sent_to']), "failed_count": len(result['failed']), "template_key": tpl_key},
    )

    # return {
    #     "ok": True,
    #     "sent_to": result["sent_to"],
    #     "failed": result["failed"],
    #     "count": len(result["sent_to"]),
    #     "url": doc_url,
    # }
    # Gene - Dec, 17, 2026: Return active provider and sender email with document share response
    return {
        "ok": True,
        "sent_to": result["sent_to"],
        "failed": result["failed"],
        "count": len(result["sent_to"]),
        "url": doc_url,
        "provider": cfg["provider"],
        "from_email": cfg["from_email"],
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
    if not cfg["ready"]:
        raise HTTPException(
            status_code=503,
            # detail=get_email_unavailable_reason(cfg, "Save SMTP Host and From Email first."),
            detail=get_email_unavailable_reason(cfg, "Save Email Settings first."),
        )

    sender_name = (user.get("full_name") or user.get("email") or "Admin").strip()
    tpl = get_email_template_for_send(conn, "test_email")
    tpl_key = (tpl or {}).get("template_key") or "test_email"
    msg = build_test_email(cfg, to_email, sender_name, template=tpl)
    preview_text = extract_plain_preview(msg)

    t0 = time.perf_counter()
    try:
        # result = send_smtp_messages(cfg, [msg], template_category="test_email")
        result = send_email_messages(cfg, [msg], template_category="test_email")
    except EmailDeliveryError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log_email_delivery(
            conn,
            template_key=tpl_key,
            recipient_email=to_email,
            subject=msg["Subject"],
            status="failed",
            error_message=str(exc),
            # smtp_host=cfg["host"],
            # smtp_port=cfg["port"],
            smtp_host=cfg["delivery_host"],
            smtp_port=cfg["delivery_port"],
            from_email=cfg["from_email"],
            user=user,
            related_entity_type="settings",
            # related_label="SMTP Test Email",
            related_label=f"{cfg['provider_label']} Test Email",
            body_preview=preview_text,
            duration_ms=duration_ms,
            request=request,
        )
        log_audit(
            conn,
            action="email.test_send",
            entity_type="settings",
            target_label=to_email,
            # summary=f"SMTP test email failed to {to_email}",
            summary=f"{cfg['provider_label']} test email failed to {to_email}",
            user=user,
            status="failed",
            request=request,
            details={"template_key": tpl_key, "error": str(exc)},
            commit=True,
        )
        # raise HTTPException(status_code=502, detail=f"Failed to send test email: {exc}")
        raise HTTPException(status_code=502, detail=f"Failed to send test email via {_sender_desc(cfg)}: {exc}")

    duration_ms = int((time.perf_counter() - t0) * 1000)
    if not result["sent_to"]:
        # err_msg = result["failed"][0]["error"] if result["failed"] else "SMTP server rejected recipient"
        err_msg = result["failed"][0]["error"] if result["failed"] else f"{cfg['provider_label']} rejected recipient"
        log_email_delivery(
            conn,
            template_key=tpl_key,
            recipient_email=to_email,
            subject=msg["Subject"],
            status="failed",
            error_message=err_msg,
            # smtp_host=cfg["host"],
            # smtp_port=cfg["port"],
            smtp_host=cfg["delivery_host"],
            smtp_port=cfg["delivery_port"],
            from_email=cfg["from_email"],
            user=user,
            related_entity_type="settings",
            # related_label="SMTP Test Email",
            related_label=f"{cfg['provider_label']} Test Email",
            body_preview=preview_text,
            duration_ms=duration_ms,
            request=request,
        )
        log_audit(
            conn,
            action="email.test_send",
            entity_type="settings",
            target_label=to_email,
            # summary=f"SMTP test email rejected for {to_email}",
            summary=f"{cfg['provider_label']} test email rejected for {to_email}",
            user=user,
            status="failed",
            request=request,
            details={"template_key": tpl_key, "error": err_msg},
            commit=True,
        )
        # raise HTTPException(status_code=502, detail=f"Failed to send test email: {err_msg}")
        raise HTTPException(status_code=502, detail=f"Failed to send test email via {_sender_desc(cfg)}: {err_msg}")

    # Gene - Dec, 17, 2026: Store returned provider message ID on test email log row
    test_msg_ids = result.get("message_ids") or {}
    log_email_delivery(
        conn,
        template_key=tpl_key,
        recipient_email=to_email,
        subject=msg["Subject"],
        status="sent",
        # smtp_host=cfg["host"],
        # smtp_port=cfg["port"],
        smtp_host=cfg["delivery_host"],
        smtp_port=cfg["delivery_port"],
        from_email=cfg["from_email"],
        provider_message_id=test_msg_ids.get(to_email, ""),
        user=user,
        related_entity_type="settings",
        # related_label="SMTP Test Email",
        related_label=f"{cfg['provider_label']} Test Email",
        body_preview=preview_text,
        duration_ms=duration_ms,
        request=request,
    )
    log_audit(
        conn,
        action="email.test_send",
        entity_type="settings",
        target_label=to_email,
        # summary=f"Sent SMTP test email to {to_email}",
        summary=f"Sent {cfg['provider_label']} test email to {to_email}",
        user=user,
        request=request,
        details={"template_key": tpl_key},
    )

    # return {"ok": True, "sent_to": to_email}
    return {"ok": True, "sent_to": to_email, "provider": cfg["provider"], "from_email": cfg["from_email"]}


# Gene - Dec, 17, 2026: Signed Resend delivery webhook to update email_logs delivery status
_RESEND_WEBHOOK_EVENT_MAP = {
    "email.sent": "sent",
    "email.delivered": "delivered",
    "email.delivery_delayed": "delayed",
    "email.bounced": "bounced",
    "email.complained": "complained",
}
# Gene - Dec 26, 2026: Monotonic event rank and bounded Svix replay cache so late events cannot downgrade terminal statuses
_RESEND_EVENT_RANK = {
    "": 0,
    "sent": 1,
    "delayed": 2,
    "delivered": 3,
    "bounced": 4,
    "complained": 5,
}
_SEEN_SVIX_IDS: dict[str, float] = {}


def _record_svix_id(svix_id: str) -> bool:
    """Return False if svix_id was already processed recently; otherwise record it."""
    clean = (svix_id or "").strip()
    if not clean:
        return True
    now = time.monotonic()
    if len(_SEEN_SVIX_IDS) > 2000:
        cutoff = now - 600.0
        for k in [k for k, ts in _SEEN_SVIX_IDS.items() if ts < cutoff]:
            del _SEEN_SVIX_IDS[k]
    if clean in _SEEN_SVIX_IDS and (now - _SEEN_SVIX_IDS[clean]) < 600.0:
        return False
    _SEEN_SVIX_IDS[clean] = now
    return True


@router.post("/webhooks/resend")
async def resend_webhook(request: Request, conn=Depends(get_db)):
    # Gene - Dec 26, 2026: Rate-limit incoming Resend webhook bursts
    webhook_limiter.check(request)
    secret = (get_settings().myflo_resend_webhook_secret or "").strip()
    if not secret:
        raise HTTPException(status_code=503, detail="Resend webhook secret is not configured.")

    raw_body = await request.body()
    if len(raw_body) > 262144:
        raise HTTPException(status_code=413, detail="Webhook payload too large.")

    svix_id = request.headers.get("svix-id", "")
    valid = verify_resend_webhook_signature(
        raw_body=raw_body,
        svix_id=svix_id,
        svix_timestamp=request.headers.get("svix-timestamp", ""),
        svix_signature=request.headers.get("svix-signature", ""),
        secret=secret,
    )
    if not valid:
        raise HTTPException(status_code=400, detail="Invalid webhook signature.")

    if not _record_svix_id(svix_id):
        return {"ok": True, "updated": 0, "duplicate": True}

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid webhook JSON.")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Invalid webhook payload.")

    event_type = str(payload.get("type") or "").strip()
    delivery_event = _RESEND_WEBHOOK_EVENT_MAP.get(event_type, "")
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    msg_id = str(data.get("email_id") or "").strip()[:120]

    updated = 0
    if delivery_event and msg_id:
        incoming_rank = _RESEND_EVENT_RANK.get(delivery_event, 0)
        matching_rows = conn.execute(
            "SELECT id, delivery_event FROM email_logs WHERE provider_message_id = ?",
            (msg_id,),
        ).fetchall()
        eligible_ids = [
            int(r["id"])
            for r in matching_rows
            if _RESEND_EVENT_RANK.get((r["delivery_event"] or "").strip().lower(), 0) <= incoming_rank
        ]
        if eligible_ids:
            ph = ",".join("?" for _ in eligible_ids)
            if delivery_event in ("bounced", "complained"):
                bounce_obj = data.get("bounce") if isinstance(data.get("bounce"), dict) else {}
                reason = str(bounce_obj.get("message") or data.get("reason") or delivery_event)[:500]
                cur = conn.execute(
                    f"""
                    UPDATE email_logs
                    SET delivery_event = ?,
                        error_message = CASE WHEN error_message = '' THEN ? ELSE error_message END
                    WHERE id IN ({ph})
                    """,
                    (delivery_event, reason, *eligible_ids),
                )
            else:
                cur = conn.execute(
                    f"UPDATE email_logs SET delivery_event = ? WHERE id IN ({ph})",
                    (delivery_event, *eligible_ids),
                )
            updated = int(cur.rowcount or 0)
    return {"ok": True, "updated": updated}
