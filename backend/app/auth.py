# Gene - Dec 12, 2026: Authentication, password hashing (bcrypt), JWT cookies, and RBAC dependencies
# Gene - Dec, 16, 2026: Resolve per-user access levels, menu flags, and granular permissions
from datetime import datetime, timedelta, timezone
import hmac
import json
import re
import secrets
from typing import Any, Callable
from urllib.parse import urlsplit
import bcrypt
from fastapi import Depends, HTTPException, Request, Response, status
import jwt
from .config import get_settings
from .database import get_db
from .permissions import (
    DEFAULT_ACCESS_LEVELS,
    fallback_level_slug_for_role,
    normalize_audiences,
    normalize_menus,
    normalize_permissions,
)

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


# Gene - Dec, 17, 2026: Include token_version (tv) in JWT so password resets invalidate active sessions
# def create_access_token(user_id: int, email: str, role: str) -> str:
#     """Create a signed JWT token for a staff user."""
#     settings = get_settings()
#     now = datetime.now(timezone.utc)
#     exp = now + timedelta(hours=settings.myflo_jwt_expire_hours)
#     payload = {
#         "sub": str(user_id),
#         "email": email,
#         "role": role,
#         "iat": int(now.timestamp()),
#         "exp": int(exp.timestamp()),
#     }
#     return jwt.encode(payload, settings.myflo_jwt_secret, algorithm=settings.myflo_jwt_algorithm)
def create_access_token(user_id: int, email: str, role: str, token_version: int = 1) -> str:
    """Create a signed JWT token for a staff user."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(hours=settings.myflo_jwt_expire_hours)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "tv": int(token_version or 1),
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
    # """Detect HTTPS across direct TLS, Vercel proxies, and Windows IIS ARR headers."""
    # Gene - Dec, 22, 2026: drop Vercel mention from docstring
    """Detect HTTPS across direct TLS and Windows IIS ARR reverse proxy headers."""
    if request is None:
        return False
    # Gene - Dec 26, 2026: Only honor forwarded TLS headers when proxy headers are trusted
    if (request.url.scheme or "").lower() == "https":
        return True
    if not get_settings().myflo_trust_proxy_headers:
        return False
    proto = (request.headers.get("x-forwarded-proto") or "").split(",")[-1].strip().lower()
    if proto in ("https", "on"):
        return True
    # Gene - Dec, 16, 2026: Check extra IIS/proxy SSL headers so auth cookies mark Secure properly
    for header_name in ("x-forwarded-ssl", "front-end-https"):
        if (request.headers.get(header_name) or "").strip().lower() in ("on", "true", "1"):
            return True
    return False


# Gene - Dec, 25, 2026: helpers for double-submit CSRF cookie and origin checks
_CSRF_MUTATING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_CSRF_EXEMPT_EXACT_PATHS = {
    "/api/v1/auth/login",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/password-reset/verify",
    "/api/v1/auth/password-reset/confirm",
}
_CSRF_FEEDBACK_PATH_RE = re.compile(r"^/api/v1/articles/\d+/feedback$")


def set_csrf_cookie(response: Response, request: Request | None = None, token: str | None = None) -> str:
    """Set readable double-submit CSRF cookie paired with the HttpOnly session cookie."""
    settings = get_settings()
    csrf_token = token or secrets.token_urlsafe(32)
    is_https = _is_https_request(request)
    response.set_cookie(
        key=settings.myflo_csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=is_https,
        max_age=settings.myflo_jwt_expire_hours * 3600,
        path="/",
    )
    return csrf_token


def ensure_csrf_cookie(request: Request, response: Response) -> str:
    """Backfill the CSRF cookie on active cookie sessions that logged in before CSRF was added."""
    settings = get_settings()
    existing = request.cookies.get(settings.myflo_csrf_cookie_name)
    if existing:
        return existing
    if request.cookies.get(settings.myflo_cookie_name):
        return set_csrf_cookie(response, request)
    return ""


def is_csrf_exempt_path(path: str) -> bool:
    """Return True for public auth, webhook, and anonymous feedback routes exempt from CSRF."""
    if path in _CSRF_EXEMPT_EXACT_PATHS:
        return True
    if path.startswith("/api/v1/webhooks/"):
        return True
    if _CSRF_FEEDBACK_PATH_RE.match(path):
        return True
    return False


def _expected_request_hosts(request: Request) -> set[str]:
    settings = get_settings()
    hosts: set[str] = set()
    if request.url.netloc:
        hosts.add(request.url.netloc.lower())
    raw_host = (request.headers.get("host") or "").strip().lower()
    if raw_host:
        hosts.add(raw_host)
    if settings.myflo_trust_proxy_headers:
        # Gene - Dec 26, 2026: Use rightmost X-Forwarded-Host appended by IIS ARR so clients cannot spoof origin checks
        fwd_parts = [p.strip().lower() for p in (request.headers.get("x-forwarded-host") or "").split(",") if p.strip()]
        if fwd_parts:
            hosts.add(fwd_parts[-1])
    for origin in settings.allowed_origins_list:
        if origin and origin != "*":
            parsed = urlsplit(origin)
            if parsed.netloc:
                hosts.add(parsed.netloc.lower())
    return hosts


def validate_csrf_request(request: Request) -> None:
    """Enforce origin checks and double-submit CSRF token matching on cookie-auth mutations."""
    method = (request.method or "GET").upper()
    path = request.url.path or ""
    if method not in _CSRF_MUTATING_METHODS or not path.startswith("/api/"):
        return
    if is_csrf_exempt_path(path):
        return

    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return

    settings = get_settings()
    if not request.cookies.get(settings.myflo_cookie_name):
        return

    sec_fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()
    if sec_fetch_site == "cross-site":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cross-site request blocked")

    origin_or_referer = (request.headers.get("origin") or request.headers.get("referer") or "").strip()
    # Gene - Dec 26, 2026: Reject opaque Origin: null on cookie-authenticated mutations (sandboxed iframe CSRF)
    if origin_or_referer.lower() == "null":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Origin check failed")
    if origin_or_referer:
        parsed = urlsplit(origin_or_referer)
        if parsed.netloc and parsed.netloc.lower() not in _expected_request_hosts(request):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Origin check failed")

    cookie_csrf = (request.cookies.get(settings.myflo_csrf_cookie_name) or "").strip()
    header_csrf = (request.headers.get("x-csrf-token") or "").strip()
    if not cookie_csrf or not header_csrf or not hmac.compare_digest(cookie_csrf, header_csrf):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or missing CSRF token")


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
    # Gene - Dec, 25, 2026: issue matching double-submit CSRF cookie on sign-in
    set_csrf_cookie(response, request)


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
    # Gene - Dec, 25, 2026: clear double-submit CSRF cookie on logout
    response.delete_cookie(
        key=settings.myflo_csrf_cookie_name,
        path="/",
        httponly=False,
        samesite="lax",
        secure=is_https,
    )


def _extract_token(request: Request) -> str | None:
    # Gene - Dec 26, 2026: Treat an explicit Authorization: Bearer header as authoritative so bogus Bearer headers cannot bypass CSRF while falling back to the session cookie
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip() or None
    settings = get_settings()
    cookie_token = request.cookies.get(settings.myflo_cookie_name)
    if cookie_token:
        return cookie_token
    return None


def _find_default_level(slug: str) -> dict[str, Any]:
    for item in DEFAULT_ACCESS_LEVELS:
        if item["slug"] == slug:
            return item
    return DEFAULT_ACCESS_LEVELS[-1]


def enrich_user_with_access_level(conn, user_row: Any) -> dict[str, Any]:
    """Attach resolved access level menus, permissions, audiences, and super-admin flag to a user dict."""
    u = dict(user_row)
    u.pop("password_hash", None)
    level_row = None
    if u.get("access_level_id"):
        level_row = conn.execute(
            "SELECT * FROM access_levels WHERE id = ?",
            (u["access_level_id"],),
        ).fetchone()
    if level_row is None:
        slug = fallback_level_slug_for_role(u.get("role", "support"))
        level_row = conn.execute(
            "SELECT * FROM access_levels WHERE slug = ?",
            (slug,),
        ).fetchone()

    if level_row is not None:
        is_super = bool(level_row["is_super_admin"])
        try:
            raw_menus = json.loads(level_row["menus_json"] or "{}")
        except json.JSONDecodeError:
            raw_menus = {}
        try:
            raw_perms = json.loads(level_row["permissions_json"] or "{}")
        except json.JSONDecodeError:
            raw_perms = {}
        try:
            raw_aud = json.loads(level_row["audiences_json"] or '["public"]')
        except json.JSONDecodeError:
            raw_aud = ["public"]

        u["access_level_id"] = level_row["id"]
        u["access_level_slug"] = level_row["slug"]
        u["access_level_name"] = level_row["name"]
        u["is_super_admin"] = is_super
        u["menus"] = normalize_menus(raw_menus, is_super_admin=is_super)
        u["permissions"] = normalize_permissions(raw_perms, is_super_admin=is_super)
        u["audiences"] = normalize_audiences(raw_aud, is_super_admin=is_super)
    else:
        default_lvl = _find_default_level(fallback_level_slug_for_role(u.get("role", "support")))
        is_super = bool(default_lvl["is_super_admin"])
        u["access_level_id"] = None
        u["access_level_slug"] = default_lvl["slug"]
        u["access_level_name"] = default_lvl["name"]
        u["is_super_admin"] = is_super
        u["menus"] = normalize_menus(default_lvl["menus"], is_super_admin=is_super)
        u["permissions"] = normalize_permissions(default_lvl["permissions"], is_super_admin=is_super)
        u["audiences"] = normalize_audiences(default_lvl["audiences"], is_super_admin=is_super)

    return u


def has_permission(user: dict[str, Any] | None, perm_key: str) -> bool:
    if not user:
        return False
    if user.get("is_super_admin"):
        return True
    return bool((user.get("permissions") or {}).get(perm_key))


def has_menu(user: dict[str, Any] | None, menu_key: str) -> bool:
    if not user:
        return False
    if user.get("is_super_admin"):
        return True
    return bool((user.get("menus") or {}).get(menu_key))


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

    # row = conn.execute(
    #     "SELECT id, email, full_name, role, access_level_id, is_active, created_at, last_login_at FROM users WHERE id = ?",
    #     (user_id,),
    # ).fetchone()
    # if not row or not row["is_active"]:
    #     return None
    # Gene - Dec, 17, 2026: Reject tokens whose tv claim no longer matches user token_version
    row = conn.execute(
        "SELECT id, email, full_name, role, access_level_id, COALESCE(token_version, 1) AS token_version, is_active, created_at, last_login_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if not row or not row["is_active"]:
        return None
    try:
        token_tv = int(payload.get("tv", 1))
    except (TypeError, ValueError):
        return None
    if token_tv != int(row["token_version"] or 1):
        return None
    # return dict(row)
    return enrich_user_with_access_level(conn, row)


def require_staff(user: dict[str, Any] | None = Depends(get_current_user_optional)) -> dict[str, Any]:
    """Require any authenticated active staff user."""
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Staff authentication required",
        )
    return user


def require_super_admin(user: dict[str, Any] = Depends(require_staff)) -> dict[str, Any]:
    """Restrict sensitive user deletion and RBAC changes strictly to Super Admin."""
    if not user.get("is_super_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Admin access required",
        )
    return user


def require_permission(perm_key: str) -> Callable:
    """Dependency factory requiring a specific granular permission."""
    def _checker(user: dict[str, Any] = Depends(require_staff)) -> dict[str, Any]:
        if not has_permission(user, perm_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {perm_key}",
            )
        return user

    return _checker


def require_menu(menu_key: str) -> Callable:
    """Dependency factory requiring visibility access to a Studio menu area."""
    def _checker(user: dict[str, Any] = Depends(require_staff)) -> dict[str, Any]:
        if not has_menu(user, menu_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing menu access: {menu_key}",
            )
        return user

    return _checker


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
    """Return permitted article audiences based on caller access level or RBAC role."""
    if not user:
        return ["public"]
    # Gene - Dec, 16, 2026: Prefer access level audience toggles when available
    if isinstance(user.get("audiences"), list) and user["audiences"]:
        return user["audiences"]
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


# Gene - Dec 26, 2026: Enforce subset delegation so non-Super-Admin user managers cannot grant or reset higher-privileged levels
def _decode_level_capabilities(level_row: Any) -> tuple[bool, dict[str, bool], dict[str, bool], list[str]]:
    is_super = bool(level_row["is_super_admin"])
    try:
        raw_menus = json.loads(level_row["menus_json"] or "{}")
    except json.JSONDecodeError:
        raw_menus = {}
    try:
        raw_perms = json.loads(level_row["permissions_json"] or "{}")
    except json.JSONDecodeError:
        raw_perms = {}
    try:
        raw_aud = json.loads(level_row["audiences_json"] or '["public"]')
    except json.JSONDecodeError:
        raw_aud = ["public"]
    return (
        is_super,
        normalize_menus(raw_menus, is_super_admin=is_super),
        normalize_permissions(raw_perms, is_super_admin=is_super),
        normalize_audiences(raw_aud, is_super_admin=is_super),
    )


def ensure_can_manage_access_level(caller: dict[str, Any], level_row: Any) -> None:
    """Ensure a non-Super-Admin caller holds every menu, permission, and audience in level_row."""
    if caller.get("is_super_admin"):
        return
    is_super, target_menus, target_perms, target_auds = _decode_level_capabilities(level_row)
    if is_super:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Super Admin can assign the Super Admin access level",
        )
    caller_menus = caller.get("menus") or {}
    caller_perms = caller.get("permissions") or {}
    caller_auds = set(allowed_audiences_for_user(caller))
    for k, enabled in target_menus.items():
        if enabled and not caller_menus.get(k):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Cannot assign an access level granting menu '{k}' that you do not hold",
            )
    for k, enabled in target_perms.items():
        if enabled and not caller_perms.get(k):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Cannot assign an access level granting permission '{k}' that you do not hold",
            )
    for aud in target_auds:
        if aud not in caller_auds:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Cannot assign an access level granting audience '{aud}' that you do not hold",
            )


def ensure_can_manage_target_user(conn, caller: dict[str, Any], target_user_row: Any) -> None:
    """Ensure a non-Super-Admin caller does not modify or reset an account holding broader privileges."""
    if caller.get("is_super_admin"):
        return
    if int(target_user_row["id"]) == int(caller["id"]):
        return
    target = enrich_user_with_access_level(conn, target_user_row)
    if target.get("is_super_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Super Admin can modify a Super Admin account",
        )
    caller_menus = caller.get("menus") or {}
    caller_perms = caller.get("permissions") or {}
    caller_auds = set(allowed_audiences_for_user(caller))
    for k, enabled in (target.get("menus") or {}).items():
        if enabled and not caller_menus.get(k):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot modify or reset an account holding privileges above your access level",
            )
    for k, enabled in (target.get("permissions") or {}).items():
        if enabled and not caller_perms.get(k):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot modify or reset an account holding privileges above your access level",
            )
    for aud in target.get("audiences") or []:
        if aud not in caller_auds:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot modify or reset an account holding privileges above your access level",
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
