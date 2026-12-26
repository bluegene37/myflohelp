# Gene - Dec 12, 2026: Authentication and Admin User Management endpoints
# Gene - Dec, 16, 2026: Restrict user deletion to Super Admin and link users to access levels
import secrets
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from ..auth import (
    clear_auth_cookie,
    create_access_token,
    enrich_user_with_access_level,
    # Gene - Dec 26, 2026: Enforce RBAC subset delegation on staff account creation and modification
    ensure_can_manage_access_level,
    ensure_can_manage_target_user,
    # Gene - Dec, 25, 2026: backfill CSRF cookie for existing active sessions on /auth/me
    ensure_csrf_cookie,
    get_current_user_optional,
    hash_password,
    require_permission,
    require_roles,
    require_super_admin,
    set_auth_cookie,
    verify_password,
)
from ..database import get_db, utc_now_iso
# from ..models.schemas import LoginRequest, UserCreateRequest, UserUpdateRequest
# Gene - Dec, 17, 2026: Enforce 8-char password floor and support optional invite link on user create
# from ..models.schemas import MIN_PASSWORD_LENGTH, LoginRequest, UserCreateRequest, UserUpdateRequest
# Gene - Dec, 25, 2026: validate UTF-8 byte length against bcrypt 72-byte ceiling
from ..models.schemas import MAX_PASSWORD_BYTES, MIN_PASSWORD_LENGTH, LoginRequest, UserCreateRequest, UserUpdateRequest
from ..rate_limit import login_account_limiter, login_limiter
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit
from ..services.email_service import (
    EmailDeliveryError,
    get_email_unavailable_reason,
    get_smtp_config,
    is_valid_email,
)

router = APIRouter(prefix="/api/v1", tags=["auth"])


def _fetch_user_detail(conn, user_id: int) -> dict:
    row = conn.execute(
        """
        SELECT u.id, u.email, u.full_name, u.role, u.access_level_id,
               COALESCE(l.slug, '') AS access_level_slug,
               COALESCE(l.name, u.role) AS access_level_name,
               COALESCE(l.is_super_admin, 0) AS is_super_admin,
               u.is_active, u.created_at, u.last_login_at
        FROM users u
        LEFT JOIN access_levels l ON l.id = u.access_level_id
        WHERE u.id = ?
        """,
        (user_id,),
    ).fetchone()
    if not row:
        return {}
    out = dict(row)
    out["is_super_admin"] = bool(out["is_super_admin"])
    return out


def _resolve_level_for_payload(conn, access_level_id: int | None, role: str):
    if access_level_id is not None:
        row = conn.execute("SELECT * FROM access_levels WHERE id = ?", (access_level_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=400, detail="Access level not found")
        return row
    slug = role if role in ("admin", "editor", "developer", "support") else "support"
    row = conn.execute("SELECT * FROM access_levels WHERE slug = ?", (slug,)).fetchone()
    if not row:
        raise HTTPException(status_code=400, detail="Default access level not initialized")
    return row


@router.post("/auth/login")
def login(body: LoginRequest, request: Request, response: Response, conn=Depends(get_db)):
    # Gene - Dec 15, 2026: Rate-limit login attempts per client IP
    login_limiter.check(request)
    # Gene - Dec 26, 2026: Also rate-limit login attempts per normalized target email/username
    login_account_limiter.check_key(body.email)
    # Gene - Dec, 16, 2026: Return a clear 503 hint when no active staff accounts exist yet
    active_count = conn.execute("SELECT COUNT(*) FROM users WHERE is_active = 1").fetchone()[0]
    if active_count == 0:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No active staff accounts exist yet. Set MYFLO_DEFAULT_ADMIN_EMAIL and MYFLO_DEFAULT_ADMIN_PASSWORD in .env and restart the server.",
        )
    email = body.email.lower().strip()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not row or not row["is_active"] or not verify_password(body.password, row["password_hash"]):
        # Gene - Dec 17, 2026: Commit failed login audit record before raising 401
        log_audit(
            conn,
            action="auth.login",
            entity_type="auth",
            target_label=email,
            summary="Failed login attempt",
            actor_email=email,
            status="failed",
            request=request,
            commit=True,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    now = utc_now_iso()
    conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, row["id"]))
    enriched_user = enrich_user_with_access_level(conn, row)
    # token = create_access_token(row["id"], row["email"], enriched_user["role"])
    # Gene - Dec, 17, 2026: Embed token_version into newly issued login JWTs
    token = create_access_token(
        row["id"],
        row["email"],
        enriched_user["role"],
        token_version=int(row["token_version"] if "token_version" in row.keys() and row["token_version"] else 1),
    )
    set_auth_cookie(response, token, request)
    log_audit(
        conn,
        action="auth.login",
        entity_type="auth",
        target_label=row["email"],
        summary="Signed in",
        user=enriched_user,
        request=request,
    )
    # return {
    #     "user": {"id": row["id"], "email": row["email"], "full_name": row["full_name"], "role": row["role"]},
    #     "access_token": token,
    # }
    return {
        "user": enriched_user,
        "access_token": token,
    }


@router.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    if user:
        log_audit(
            conn,
            action="auth.logout",
            entity_type="auth",
            target_label=user.get("email", ""),
            summary="Signed out",
            user=user,
            request=request,
        )
    clear_auth_cookie(response, request)
    return {"ok": True}


# @router.get("/auth/me")
# def me(user=Depends(get_current_user_optional)):
#     if not user:
#         return {"authenticated": False, "user": None}
#     return {"authenticated": True, "user": user}
# Gene - Dec, 25, 2026: backfill CSRF cookie when an active cookie session lacks it
@router.get("/auth/me")
def me(request: Request, response: Response, user=Depends(get_current_user_optional)):
    if not user:
        return {"authenticated": False, "user": None}
    ensure_csrf_cookie(request, response)
    return {"authenticated": True, "user": user}


@router.get("/users")
# def list_users(user=Depends(require_roles("admin")), conn=Depends(get_db)):
def list_users(user=Depends(require_permission("users.view")), conn=Depends(get_db)):
    rows = conn.execute(
        """
        SELECT u.id, u.email, u.full_name, u.role, u.access_level_id,
               COALESCE(l.slug, '') AS access_level_slug,
               COALESCE(l.name, u.role) AS access_level_name,
               COALESCE(l.is_super_admin, 0) AS is_super_admin,
               u.is_active, u.created_at, u.last_login_at
        FROM users u
        LEFT JOIN access_levels l ON l.id = u.access_level_id
        ORDER BY u.id ASC
        """
    ).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        d["is_super_admin"] = bool(d["is_super_admin"])
        items.append(d)
    return {"items": items}


@router.post("/users", status_code=201)
# def create_user(body: UserCreateRequest, user=Depends(require_roles("admin")), conn=Depends(get_db)):
def create_user(
    body: UserCreateRequest,
    request: Request,
    user=Depends(require_permission("users.manage")),
    conn=Depends(get_db),
):
    email = body.email.lower().strip()
    # Gene - Dec, 25, 2026: reject blank or whitespace-only email and full_name on user create
    full_name = body.full_name.strip()
    if not email:
        raise HTTPException(status_code=400, detail="Username or email is required.")
    if not full_name:
        raise HTTPException(status_code=400, detail="Full name is required.")
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        raise HTTPException(status_code=400, detail="Email already exists")

    level = _resolve_level_for_payload(conn, body.access_level_id, body.role)
    # Gene - Dec 26, 2026: Enforce full subset delegation so non-Super-Admins cannot escalate privileges via user creation
    ensure_can_manage_access_level(user, level)

    # Gene - Dec, 17, 2026: Allow invite-link onboarding without typing a temp password
    invite_cfg = None
    if body.send_invite:
        if not is_valid_email(email):
            raise HTTPException(status_code=400, detail="Enter a valid email address to send a password setup link.")
        invite_cfg = get_smtp_config(conn)
        if not invite_cfg["ready"]:
            raise HTTPException(
                status_code=503,
                detail=get_email_unavailable_reason(invite_cfg, "Set it up in Studio Settings first."),
            )
        raw_pw = (body.password or "").strip() or secrets.token_urlsafe(24)
        # Gene - Dec 26, 2026: Enforce bcrypt 72-byte ceiling on explicit invite passwords too
        if len(raw_pw.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise HTTPException(
                status_code=400,
                detail=f"Password must be {MAX_PASSWORD_BYTES} bytes or fewer.",
            )
    else:
        raw_pw = body.password or ""
        if len(raw_pw) < MIN_PASSWORD_LENGTH or not raw_pw.strip():
            raise HTTPException(
                status_code=400,
                detail=f"Password must be at least {MIN_PASSWORD_LENGTH} characters.",
            )
        # Gene - Dec, 25, 2026: reject passwords over 72 UTF-8 bytes so bcrypt never truncates them
        if len(raw_pw.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise HTTPException(
                status_code=400,
                detail=f"Password must be {MAX_PASSWORD_BYTES} bytes or fewer.",
            )

    now = utc_now_iso()
    # cur = conn.execute(
    #     """
    #     INSERT INTO users (email, full_name, password_hash, role, access_level_id, is_active, created_at)
    #     VALUES (?, ?, ?, ?, ?, 1, ?)
    #     """,
    #     (email, body.full_name.strip(), hash_password(body.password), level["base_role"], level["id"], now),
    # )
    cur = conn.execute(
        """
        INSERT INTO users (email, full_name, password_hash, role, access_level_id, is_active, created_at)
        VALUES (?, ?, ?, ?, ?, 1, ?)
        """,
        (email, body.full_name.strip(), hash_password(raw_pw), level["base_role"], level["id"], now),
    )
    new_user_id = cur.lastrowid
    # Gene - Dec 22, 2026: Log initial user snapshot excluding password/hash values
    create_changes = compute_field_changes(
        None,
        {
            "email": email,
            "full_name": body.full_name.strip(),
            "role": level["base_role"],
            "access_level_id": level["id"],
            "is_active": True,
        },
        fields=("email", "full_name", "role", "access_level_id", "is_active"),
        labels={"full_name": "Full Name", "access_level_id": "Access Level ID", "is_active": "Active"},
    )
    log_audit(
        conn,
        action="user.create",
        entity_type="user",
        entity_id=new_user_id,
        target_label=email,
        summary=f"Created staff user {email}",
        user=user,
        request=request,
        details={"role": level["base_role"], "access_level": level["slug"], "send_invite": bool(body.send_invite), "changes": create_changes},
    )
    if body.send_invite and invite_cfg is not None:
        conn.commit()
        target_row = conn.execute("SELECT * FROM users WHERE id = ?", (new_user_id,)).fetchone()
        from .email import send_reset_email_for_user

        invite_sent = False
        invite_error = ""
        try:
            send_reset_email_for_user(
                conn,
                request,
                target_row,
                email,
                invite_cfg,
                actor_user=user,
                sender_name=(user.get("full_name") or user.get("email") or "myFLO Admin").strip(),
                audit_action="email.invite_send",
            )
            invite_sent = True
        except EmailDeliveryError as exc:
            invite_error = str(exc)
        detail = _fetch_user_detail(conn, new_user_id)
        detail["invite_sent"] = invite_sent
        detail["invite_error"] = invite_error
        return detail
    return _fetch_user_detail(conn, new_user_id)


@router.patch("/users/{user_id}")
# def update_user(user_id: int, body: UserUpdateRequest, current_user=Depends(require_roles("admin")), conn=Depends(get_db)):
def update_user(
    user_id: int,
    body: UserUpdateRequest,
    request: Request,
    # Gene - Dec, 17, 2026: Accept response so self-password update refreshes auth cookie with bumped token_version
    response: Response,
    current_user=Depends(require_permission("users.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute(
        """
        SELECT u.*, COALESCE(l.is_super_admin, 0) AS current_is_super
        FROM users u
        LEFT JOIN access_levels l ON l.id = u.access_level_id
        WHERE u.id = ?
        """,
        (user_id,),
    ).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="User not found")

    # Gene - Dec 26, 2026: Enforce subset delegation on both existing target account and target access level
    ensure_can_manage_target_user(conn, current_user, existing)

    target_level = None
    if body.access_level_id is not None:
        target_level = _resolve_level_for_payload(conn, body.access_level_id, existing["role"])
    elif body.role is not None and body.role != existing["role"]:
        target_level = _resolve_level_for_payload(conn, None, body.role)
    elif existing["access_level_id"]:
        target_level = conn.execute(
            "SELECT * FROM access_levels WHERE id = ?",
            (existing["access_level_id"],),
        ).fetchone()

    if target_level is not None:
        ensure_can_manage_access_level(current_user, target_level)

    next_role = target_level["base_role"] if target_level is not None else (body.role if body.role is not None else existing["role"])
    next_level_id = target_level["id"] if target_level is not None else existing["access_level_id"]
    next_is_super = bool(target_level["is_super_admin"]) if target_level is not None else bool(existing["current_is_super"])

    # Gene - Dec 15, 2026: Prevent active admin from accidentally locking out or demoting themselves
    # Gene - Dec 26, 2026: Only enforce admin role retention when the caller already holds the admin role
    if user_id == current_user["id"]:
        if (
            body.is_active is False
            or (existing["role"] == "admin" and next_role != "admin")
            or (existing["current_is_super"] and not next_is_super)
        ):
            raise HTTPException(status_code=400, detail="Cannot deactivate or demote your own active admin account")

    full_name = body.full_name.strip() if body.full_name is not None else existing["full_name"]
    # Gene - Dec, 25, 2026: reject clearing full_name to whitespace on user update
    if not full_name:
        raise HTTPException(status_code=400, detail="Full name cannot be blank.")
    is_active = int(body.is_active) if body.is_active is not None else existing["is_active"]
    # Gene - Dec, 17, 2026: Reject whitespace-only passwords and bump token_version on password change or disable
    if body.password is not None and not body.password.strip():
        raise HTTPException(status_code=400, detail="Password cannot be blank.")
    # Gene - Dec, 25, 2026: reject passwords over 72 UTF-8 bytes so bcrypt never truncates them
    if body.password is not None and len(body.password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise HTTPException(status_code=400, detail=f"Password must be {MAX_PASSWORD_BYTES} bytes or fewer.")
    pw_hash = hash_password(body.password) if body.password else existing["password_hash"]

    if existing["current_is_super"] and existing["is_active"] and (not is_active or not next_is_super):
        other_super = conn.execute(
            """
            SELECT COUNT(*) FROM users u
            JOIN access_levels l ON l.id = u.access_level_id
            WHERE l.is_super_admin = 1 AND u.is_active = 1 AND u.id != ?
            """,
            (user_id,),
        ).fetchone()[0]
        if other_super == 0:
            raise HTTPException(status_code=400, detail="Cannot deactivate or demote the last active Super Admin")

    bump_tv = bool(body.password) or is_active == 0
    # conn.execute(
    #     "UPDATE users SET full_name = ?, role = ?, access_level_id = ?, is_active = ?, password_hash = ? WHERE id = ?",
    #     (full_name, next_role, next_level_id, is_active, pw_hash, user_id),
    # )
    if bump_tv:
        conn.execute(
            "UPDATE users SET full_name = ?, role = ?, access_level_id = ?, is_active = ?, password_hash = ?, token_version = COALESCE(token_version, 1) + 1 WHERE id = ?",
            (full_name, next_role, next_level_id, is_active, pw_hash, user_id),
        )
    else:
        conn.execute(
            "UPDATE users SET full_name = ?, role = ?, access_level_id = ?, is_active = ?, password_hash = ? WHERE id = ?",
            (full_name, next_role, next_level_id, is_active, pw_hash, user_id),
        )
    if user_id == current_user["id"] and body.password and is_active == 1:
        tv_row = conn.execute("SELECT COALESCE(token_version, 1) AS tv FROM users WHERE id = ?", (user_id,)).fetchone()
        fresh_tv = int(tv_row["tv"]) if tv_row else 1
        fresh_token = create_access_token(user_id, existing["email"], next_role, token_version=fresh_tv)
        set_auth_cookie(response, fresh_token, request)
    # Gene - Dec, 17, 2026: Drop unused reset links when an admin resets a password or disables an account
    if body.password or is_active == 0:
        conn.execute(
            "DELETE FROM password_reset_tokens WHERE user_id = ? AND used_at IS NULL",
            (user_id,),
        )
    changed_fields = []
    if body.full_name is not None:
        changed_fields.append("full_name")
    if body.role is not None:
        changed_fields.append("role")
    if body.access_level_id is not None:
        changed_fields.append("access_level_id")
    if body.is_active is not None:
        changed_fields.append("is_active")
    if body.password:
        changed_fields.append("password")
    # Gene - Dec 22, 2026: Capture structured user diffs while redacting password values strictly
    field_changes = compute_field_changes(
        {
            "full_name": existing["full_name"],
            "role": existing["role"],
            "access_level_id": existing["access_level_id"],
            "is_active": bool(existing["is_active"]),
        },
        {
            "full_name": full_name,
            "role": next_role,
            "access_level_id": next_level_id,
            "is_active": bool(is_active),
            "password": bool(body.password),
        },
        fields=("full_name", "role", "access_level_id", "is_active", "password"),
        labels={"full_name": "Full Name", "access_level_id": "Access Level ID", "is_active": "Active", "password": "Password"},
        redacted_fields={"password"},
    )
    log_audit(
        conn,
        action="user.update",
        entity_type="user",
        entity_id=user_id,
        target_label=existing["email"],
        summary=format_changes_summary(f"Updated staff user {existing['email']}", field_changes),
        user=current_user,
        request=request,
        details={
            "changed_fields": changed_fields,
            "is_active": bool(is_active),
            "role": next_role,
            "changes": field_changes,
        },
    )
    return _fetch_user_detail(conn, user_id)


@router.delete("/users/{user_id}")
# def delete_user(user_id: int, current_user=Depends(require_roles("admin")), conn=Depends(get_db)):
def delete_user(user_id: int, request: Request, current_user=Depends(require_super_admin), conn=Depends(get_db)):
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete your own active account")
    existing = conn.execute(
        """
        SELECT u.id, u.email, u.is_active, COALESCE(l.is_super_admin, 0) AS is_super
        FROM users u
        LEFT JOIN access_levels l ON l.id = u.access_level_id
        WHERE u.id = ?
        """,
        (user_id,),
    ).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="User not found")
    if existing["is_super"] and existing["is_active"]:
        other_super = conn.execute(
            """
            SELECT COUNT(*) FROM users u
            JOIN access_levels l ON l.id = u.access_level_id
            WHERE l.is_super_admin = 1 AND u.is_active = 1 AND u.id != ?
            """,
            (user_id,),
        ).fetchone()[0]
        if other_super == 0:
            raise HTTPException(status_code=400, detail="Cannot delete the last active Super Admin")

    res = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    if res.rowcount == 0:
        raise HTTPException(status_code=404, detail="User not found")
    log_audit(
        conn,
        action="user.delete",
        entity_type="user",
        entity_id=user_id,
        target_label=existing["email"],
        summary=f"Deleted staff user {existing['email']}",
        user=current_user,
        request=request,
    )
    return {"ok": True}
