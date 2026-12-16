# Gene - Dec 12, 2026: Authentication and Admin User Management endpoints
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from ..auth import (
    clear_auth_cookie,
    create_access_token,
    get_current_user_optional,
    hash_password,
    require_roles,
    set_auth_cookie,
    verify_password,
)
from ..database import get_db, utc_now_iso
from ..models.schemas import LoginRequest, UserCreateRequest, UserUpdateRequest
from ..rate_limit import login_limiter

router = APIRouter(prefix="/api/v1", tags=["auth"])


@router.post("/auth/login")
def login(body: LoginRequest, request: Request, response: Response, conn=Depends(get_db)):
    # Gene - Dec 15, 2026: Rate-limit login attempts per client IP
    login_limiter.check(request)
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
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    now = utc_now_iso()
    conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, row["id"]))
    token = create_access_token(row["id"], row["email"], row["role"])
    set_auth_cookie(response, token, request)
    return {
        "user": {
            "id": row["id"],
            "email": row["email"],
            "full_name": row["full_name"],
            "role": row["role"],
        },
        "access_token": token,
    }


@router.post("/auth/logout")
def logout(request: Request, response: Response):
    clear_auth_cookie(response, request)
    return {"ok": True}


@router.get("/auth/me")
def me(user=Depends(get_current_user_optional)):
    if not user:
        return {"authenticated": False, "user": None}
    return {"authenticated": True, "user": user}


@router.get("/users")
def list_users(user=Depends(require_roles("admin")), conn=Depends(get_db)):
    rows = conn.execute(
        "SELECT id, email, full_name, role, is_active, created_at, last_login_at FROM users ORDER BY id ASC"
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/users", status_code=201)
def create_user(body: UserCreateRequest, user=Depends(require_roles("admin")), conn=Depends(get_db)):
    email = body.email.lower().strip()
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        raise HTTPException(status_code=400, detail="Email already exists")
    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO users (email, full_name, password_hash, role, is_active, created_at)
        VALUES (?, ?, ?, ?, 1, ?)
        """,
        (email, body.full_name.strip(), hash_password(body.password), body.role, now),
    )
    row = conn.execute(
        "SELECT id, email, full_name, role, is_active, created_at, last_login_at FROM users WHERE id = ?",
        (cur.lastrowid,),
    ).fetchone()
    return dict(row)


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserUpdateRequest, current_user=Depends(require_roles("admin")), conn=Depends(get_db)):
    existing = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="User not found")

    # Gene - Dec 15, 2026: Prevent active admin from accidentally locking out or demoting themselves
    if user_id == current_user["id"]:
        if body.is_active is False or (body.role is not None and body.role != "admin"):
            raise HTTPException(status_code=400, detail="Cannot deactivate or demote your own active admin account")

    full_name = body.full_name.strip() if body.full_name is not None else existing["full_name"]
    role = body.role if body.role is not None else existing["role"]
    is_active = int(body.is_active) if body.is_active is not None else existing["is_active"]
    pw_hash = hash_password(body.password) if body.password else existing["password_hash"]

    conn.execute(
        "UPDATE users SET full_name = ?, role = ?, is_active = ?, password_hash = ? WHERE id = ?",
        (full_name, role, is_active, pw_hash, user_id),
    )
    row = conn.execute(
        "SELECT id, email, full_name, role, is_active, created_at, last_login_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    return dict(row)


@router.delete("/users/{user_id}")
def delete_user(user_id: int, current_user=Depends(require_roles("admin")), conn=Depends(get_db)):
    if user_id == current_user["id"]:
        raise HTTPException(status_code=400, detail="Cannot delete your own active account")
    res = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    if res.rowcount == 0:
        raise HTTPException(status_code=404, detail="User not found")
    return {"ok": True}
