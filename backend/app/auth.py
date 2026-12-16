# Gene - Dec 12, 2026: Authentication, password hashing (bcrypt), JWT cookies, and RBAC dependencies
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
import bcrypt
from fastapi import Depends, HTTPException, Request, Response, status
import jwt
from .config import get_settings
from .database import get_db

ALL_ROLES = ("admin", "editor", "developer", "support")


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt (Python 3.12 safe)."""
    # Gene - Dec, 16, 2026: Use 10 rounds so logins and cold-start seeding stay fast on small VMs
    # salt = bcrypt.gensalt(rounds=12)
    salt = bcrypt.gensalt(rounds=10)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: int, email: str, role: str) -> str:
    """Create a signed JWT token for a staff user."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(hours=settings.myflo_jwt_expire_hours)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.myflo_jwt_secret, algorithm=settings.myflo_jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decode and validate a JWT token, returning payload or None if invalid/expired."""
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.myflo_jwt_secret,
            algorithms=[settings.myflo_jwt_algorithm],
        )
    except jwt.PyJWTError:
        return None


def _is_https_request(request: Request | None) -> bool:
    """Detect HTTPS across direct TLS, Vercel proxies, and Windows IIS ARR headers."""
    if request is None:
        return False
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    if proto in ("https", "on"):
        return True
    # Gene - Dec, 16, 2026: Check extra IIS/proxy SSL headers so auth cookies mark Secure properly
    for header_name in ("x-forwarded-ssl", "front-end-https"):
        if (request.headers.get(header_name) or "").strip().lower() in ("on", "true", "1"):
            return True
    return False


def set_auth_cookie(response: Response, token: str, request: Request | None = None) -> None:
    """Set HttpOnly auth cookie, marking Secure only when served over HTTPS."""
    settings = get_settings()
    # Gene - Dec, 16, 2026: Use shared proxy-aware HTTPS helper
    # is_https = False
    # if request is not None:
    #     proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    #     # Gene - Dec 12, 2026: IIS ARR {HTTPS} passes "on"/"off" in X-Forwarded-Proto
    #     is_https = proto.lower() in ("https", "on")
    is_https = _is_https_request(request)
    response.set_cookie(
        key=settings.myflo_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_https,
        max_age=settings.myflo_jwt_expire_hours * 3600,
        path="/",
    )


def clear_auth_cookie(response: Response, request: Request | None = None) -> None:
    """Clear the authentication cookie on logout."""
    settings = get_settings()
    # Gene - Dec, 16, 2026: Match proxy-aware HTTPS detection when clearing cookies
    # is_https = False
    # if request is not None:
    #     proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    #     # Gene - Dec 14, 2026: Match Secure attribute when clearing cookies behind HTTPS proxies like Vercel
    #     is_https = proto.lower() in ("https", "on")
    is_https = _is_https_request(request)
    response.delete_cookie(
        key=settings.myflo_cookie_name,
        path="/",
        httponly=True,
        samesite="lax",
        secure=is_https,
    )


def _extract_token(request: Request) -> str | None:
    settings = get_settings()
    cookie_token = request.cookies.get(settings.myflo_cookie_name)
    if cookie_token:
        return cookie_token
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def get_current_user_optional(request: Request, conn=Depends(get_db)) -> dict[str, Any] | None:
    """Return active staff user dict if authenticated, otherwise None (public visitor)."""
    token = _extract_token(request)
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        return None
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        return None

    row = conn.execute(
        "SELECT id, email, full_name, role, is_active, created_at, last_login_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if not row or not row["is_active"]:
        return None
    return dict(row)


def require_staff(user: dict[str, Any] | None = Depends(get_current_user_optional)) -> dict[str, Any]:
    """Require any authenticated active staff user."""
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff authentication required",
        )
    return user


def require_roles(*roles: str) -> Callable:
    """Dependency factory requiring the authenticated user to hold one of the given roles."""
    def _checker(user: dict[str, Any] = Depends(require_staff)) -> dict[str, Any]:
        if user["role"] not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action",
            )
        return user

    return _checker


def allowed_audiences_for_user(user: dict[str, Any] | None) -> list[str]:
    """Return permitted article audiences based on caller identity and RBAC role."""
    if not user:
        return ["public"]
    role = user.get("role", "")
    if role in ("admin", "editor", "developer"):
        return ["public", "internal", "developer"]
    if role == "support":
        return ["public", "internal"]
    return ["public"]


def ensure_can_access_audience(user: dict[str, Any], audience: str) -> None:
    """Enforce audience RBAC on staff mutations and non-public reads."""
    # Gene - Dec 15, 2026: Prevent lower-privileged staff roles (e.g. support) from editing/viewing restricted audiences
    if audience not in allowed_audiences_for_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions for this document audience",
        )


def can_view_article(user: dict[str, Any] | None, article_row: Any) -> bool:
    """Enforce strict audience and workflow status visibility rules."""
    audience = article_row["audience"]
    status_val = article_row["status"]
    allowed = allowed_audiences_for_user(user)
    if audience not in allowed:
        return False
    if status_val in ("published", "archived"):
        return True
    # Gene - Dec 12, 2026: Unpublished states (triage, draft, in_review) are visible to staff only
    return user is not None
