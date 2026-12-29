# Gene - Dec 12, 2026: FastAPI application entrypoint serving API, media assets, and portable Vue SPA
from contextlib import asynccontextmanager
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sqlite3
import uuid
# from fastapi import Depends, FastAPI, HTTPException, Request
# Gene - Dec, 25, 2026: import Response and weak ETag helper for /api/v1/runtime caching
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from .http_cache import build_weak_etag, check_not_modified
from fastapi.middleware.cors import CORSMiddleware
# Gene - Dec 22, 2026: Enable HTTP gzip compression for JSON APIs and built assets >= 1 KB
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
# Gene - Dec, 25, 2026: reuse shared HTTPS proxy helper and CSRF validation middleware
# Gene - Dec 26, 2026: Import audience helpers for authenticated /media serving on restricted categories
from .auth import _is_https_request, allowed_audiences_for_user, get_current_user_optional, validate_csrf_request
from .config import Settings, get_settings
from .database import ensure_database_ready, get_db
from .init_db import initialize_database
# Gene - Dec 26, 2026: Gracefully stop background worker pool during app shutdown
from .services.job_runner import shutdown_job_executor
# Gene - Dec, 16, 2026: Mount templates and media routers and log ephemeral JWT warning
# Gene - Dec, 16, 2026: Mount access_levels router for RBAC menus and permissions
# Gene - Dec 22, 2026: Removed ai router and gemini_service imports
# from .routers import access_levels, articles, audit, auth, categories, context, email, email_templates, exports, feedback_settings, imports, media, release_notes, schema_map, search, templates
# Gene - Dec, 23, 2026: Import dev_playbook router for developer standards, flows, SQL, and snippets
# from .routers import access_levels, articles, audit, auth, categories, context, dev_playbook, email, email_templates, exports, feedback_settings, imports, media, release_notes, schema_map, search, templates
# Gene - Dec, 25, 2026: mount background jobs router
# Gene - Dec 26, 2026: Import broker_monitor router for live uniPaaS Broker Monitor proxy
# Gene - Dec 29, 2026: Import api_catalog router for developer API Reference endpoints
from .routers import access_levels, api_catalog, articles, audit, auth, broker_monitor, categories, context, dev_playbook, email, email_templates, exports, feedback_settings, imports, jobs, media, release_notes, schema_map, search, templates
from .services.email_service import get_smtp_config
from .services.exporter_pdf import find_browser_executable
# Gene - Dec 21, 2026: resolve DB-overridden staging banner and folder scan capability dynamically
from .services.runtime_config import resolve_folder_scan_enabled, resolve_staging_banner


def configure_file_logging(current_settings: Settings) -> None:
    """Attach rotating file logging under data/logs/app.log when running on persistent storage."""
    # Gene - Dec 15, 2026: Persist structured app and access logs for production troubleshooting
    # Gene - Dec, 22, 2026: always attach file logging after removing Vercel
    # if current_settings.is_vercel:
    #     return
    try:
        log_dir = current_settings.data_dir / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "app.log"
    except OSError:
        return

    # Gene - Dec 26, 2026: Use one shared RotatingFileHandler across loggers so Windows rollover never hits WinError 32 or duplicates lines
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    root_logger = logging.getLogger("")
    shared_handler = next(
        (h for h in root_logger.handlers if getattr(h, "_myflo_file_handler", False)),
        None,
    )
    if shared_handler is None:
        shared_handler = RotatingFileHandler(
            str(log_file),
            maxBytes=5 * 1024 * 1024,
            backupCount=5,
            encoding="utf-8",
        )
        shared_handler.setFormatter(formatter)
        shared_handler._myflo_file_handler = True  # type: ignore[attr-defined]
        root_logger.addHandler(shared_handler)
        if root_logger.level == logging.NOTSET:
            root_logger.setLevel(logging.INFO)

    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(logger_name)
        if not logger.propagate and not any(h is shared_handler for h in logger.handlers):
            logger.addHandler(shared_handler)
        if logger.level == logging.NOTSET:
            logger.setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    configure_file_logging(settings)
    if settings.jwt_secret_is_ephemeral:
        logging.getLogger(__name__).warning(
            "MYFLO_JWT_SECRET is unset; using an ephemeral random signing key (sessions reset on restart)."
        )
    # Gene - Dec, 17, 2026: Warn if production starts with wildcard CORS origin
    if settings.is_production and "*" in settings.allowed_origins_list:
        logging.getLogger(__name__).warning(
            "MYFLO_ALLOWED_ORIGINS includes '*' in production; set explicit origins to allow credentialed CORS."
        )
    # Gene - Dec, 25, 2026: warn if MYFLO_PUBLIC_BASE_URL is unset in production
    if settings.is_production and not settings.myflo_public_base_url.strip():
        logging.getLogger(__name__).warning(
            "MYFLO_PUBLIC_BASE_URL is unset in production; set it in .env or Studio Settings so email links use the exact canonical origin."
        )
    # Gene - Dec 26, 2026: Use ensure_database_ready so first live HTTP request does not re-run initialize_database
    ensure_database_ready()
    try:
        yield
    finally:
        shutdown_job_executor()


settings = get_settings()
configure_file_logging(settings)

app = FastAPI(
    title="myFLO Help Center API",
    # Gene - Dec, 16, 2026: Read release version from version.json instead of hardcoding 1.0.0
    # version="1.0.0",
    version=str(settings.release_info["version"]),
    # Gene - Dec 15, 2026: Disable Swagger/ReDoc/OpenAPI schema endpoints in production
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
    lifespan=lifespan,
)


@app.middleware("http")
async def security_headers_and_prod_guards(request: Request, call_next):
    """Apply HTTP security headers and block API schema routes in production."""
    # Gene - Dec 15, 2026: Enforce production OpenAPI block and security headers across API, SPA, and /media
    # Gene - Dec 26, 2026: Attach correlation request ID to every HTTP response for diagnostics
    request_id = (request.headers.get("x-request-id") or "").strip()[:64] or uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    current = get_settings()
    if current.is_production and request.url.path in (
        "/docs",
        "/redoc",
        "/openapi.json",
        "/docs/oauth2-redirect",
    ):
        return JSONResponse({"detail": "Not found"}, status_code=404, headers={"X-Request-ID": request_id})

    # Gene - Dec, 25, 2026: check CSRF token and origin before running cookie-authenticated mutations
    try:
        validate_csrf_request(request)
    except HTTPException as exc:
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers={"X-Request-ID": request_id})

    response = await call_next(request)
    response.headers.setdefault("X-Request-ID", request_id)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")

    if request.url.path.startswith("/media/"):
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; sandbox")
    # Gene - Dec, 25, 2026: add a baseline CSP on HTML pages to block external scripts and object embeds
    elif "text/html" in (response.headers.get("content-type") or "").lower():
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; img-src 'self' data: blob:; font-src 'self' data: https://fonts.gstatic.com; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'",
        )
    # Gene - Dec, 17, 2026: Cache hashed Vite bundles long-term only on 200 responses
    if request.url.path.startswith("/assets/") and response.status_code == 200:
        response.headers.setdefault("Cache-Control", "public, max-age=31536000, immutable")
    if not request.url.path.startswith("/embed"):
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")

    # proto = (request.headers.get("x-forwarded-proto") or request.url.scheme).lower()
    # if proto in ("https", "on"):
    #     response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    # Gene - Dec, 25, 2026: match auth cookie HTTPS detection across IIS/proxy headers
    if _is_https_request(request):
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


# Gene - Dec, 17, 2026: Never pair wildcard CORS origins with allow_credentials=True
has_wildcard_origin = "*" in settings.allowed_origins_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    # allow_credentials=True,
    allow_credentials=not has_wildcard_origin,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Gene - Dec 22, 2026: Compress JSON and static asset responses >= 1 KB while keeping security headers intact
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)

# Gene - Dec 12, 2026: Mount all API routers
app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(articles.router)
app.include_router(search.router)
app.include_router(imports.router)
app.include_router(exports.router)
app.include_router(context.router)
app.include_router(feedback_settings.router)
app.include_router(templates.router)
app.include_router(media.router)
app.include_router(access_levels.router)
# Gene - Dec, 17, 2026: Register outgoing email and password reset routes
app.include_router(email.router)
# Gene - Dec 17, 2026: Register audit trail, email delivery logs, and email templates routes
app.include_router(audit.router)
app.include_router(email_templates.router)
# Gene - Dec 19, 2026: Register Database Map routes
app.include_router(schema_map.router)
# Gene - Dec, 23, 2026: Register developer/admin Dev Playbook routes
app.include_router(dev_playbook.router)
# Gene - Dec 22, 2026: Register developer/admin Release Notes & Changelog routes
app.include_router(release_notes.router)
# Gene - Dec, 25, 2026: Register background jobs polling routes
app.include_router(jobs.router)
# Gene - Dec 26, 2026: Register live Broker Monitor proxy routes
app.include_router(broker_monitor.router)
# Gene - Dec 29, 2026: Register developer/admin API Reference routes
app.include_router(api_catalog.router)


# Gene - Dec 26, 2026: Translate SQLite lock and constraint exceptions into clean HTTP 503/409 JSON responses
@app.exception_handler(sqlite3.OperationalError)
async def sqlite_operational_error_handler(request: Request, exc: sqlite3.OperationalError):
    msg = str(exc).lower()
    req_id = getattr(request.state, "request_id", "")
    logging.getLogger(__name__).warning("SQLite operational error (req=%s): %s", req_id, exc)
    if "locked" in msg or "busy" in msg:
        return JSONResponse(
            status_code=503,
            content={"detail": "Database is temporarily busy. Please retry in a moment.", "request_id": req_id},
            headers={"Retry-After": "2", "X-Request-ID": req_id},
        )
    return JSONResponse(
        status_code=500,
        content={"detail": "A database error occurred.", "request_id": req_id},
        headers={"X-Request-ID": req_id},
    )


@app.exception_handler(sqlite3.IntegrityError)
async def sqlite_integrity_error_handler(request: Request, exc: sqlite3.IntegrityError):
    req_id = getattr(request.state, "request_id", "")
    logging.getLogger(__name__).warning("SQLite integrity error (req=%s): %s", req_id, exc)
    return JSONResponse(
        status_code=409,
        content={"detail": "The requested change conflicts with an existing record or reference.", "request_id": req_id},
        headers={"X-Request-ID": req_id},
    )


# Gene - Dec, 17, 2026: Verify SQLite connectivity inside /api/health
# @app.get("/api/health")
# def health_check():
#     current = get_settings()
#     return {
#         "status": "ok",
#         "service": "myflo-help-center",
#         "environment": current.resolved_app_env,
#         "is_serverless": current.is_vercel,
#         "ephemeral_storage": current.is_vercel,
#         "release": current.release_info,
#     }
@app.get("/api/health")
def health_check(conn=Depends(get_db)):
    try:
        conn.execute("SELECT 1").fetchone()
    except Exception:
        raise HTTPException(status_code=503, detail="Database check failed")
    current = get_settings()
    return {
        "status": "ok",
        "database": "ok",
        "service": "myflo-help-center",
        "environment": current.resolved_app_env,
        # Gene - Dec, 22, 2026: drop Vercel serverless fields from health check
        # "is_serverless": current.is_vercel,
        # "ephemeral_storage": current.is_vercel,
        "release": current.release_info,
    }


# Gene - Dec 14, 2026: Expose runtime environment metadata and staging banner config to the SPA
# @app.get("/api/v1/runtime")
# def runtime_info(conn=Depends(get_db)):
# Gene - Dec, 25, 2026: attach weak ETag and 304 Not Modified on runtime metadata
@app.get("/api/v1/runtime")
def runtime_info(request: Request, response: Response, conn=Depends(get_db)):
    current = get_settings()
    active_users = conn.execute("SELECT COUNT(*) FROM users WHERE is_active = 1").fetchone()[0]
    # Gene - Dec 17, 2026: Load resolved email readiness, enable flag, and active provider once for runtime capabilities
    smtp_cfg = get_smtp_config(conn)
    banner_enabled, banner_message = resolve_staging_banner(conn, current)
    label_map = {
        "preview": "PREVIEW ENVIRONMENT",
        "staging": "STAGING ENVIRONMENT",
        "development": "STAGING / TEST MODE",
        "production": "PRODUCTION",
    }
    # Gene - Dec 26, 2026: Load configurable support contact info for public footer and Chips embed fallback
    support_rows = conn.execute(
        "SELECT key, value FROM app_settings WHERE key IN ('support_email', 'support_phone')"
    ).fetchall()
    support_kv = {r["key"]: (r["value"] or "").strip() for r in support_rows}
    payload = {
        "service": "myflo-help-center",
        "environment": current.resolved_app_env,
        # Gene - Dec, 22, 2026: drop Vercel-only fields from runtime metadata
        # "is_vercel": current.is_vercel,
        # "is_serverless": current.is_vercel,
        # "ephemeral_storage": current.is_vercel,
        # "git_branch": current.git_branch,
        # "git_sha": current.git_sha,
        # Gene - Dec, 16, 2026: Expose release info and auth diagnostics to the UI
        "release": current.release_info,
        "auth_status": {
            "has_users": active_users > 0,
            "ephemeral_jwt_secret": current.jwt_secret_is_ephemeral,
        },
        "staging_banner": {
            "enabled": banner_enabled,
            "label": label_map.get(current.resolved_app_env, "STAGING ENVIRONMENT"),
            "message": banner_message,
        },
        "capabilities": {
            "pdf_export": find_browser_executable() is not None,
            # Gene - Dec 15, 2026: Reflect production folder_scan policy in runtime capabilities
            "folder_scan": resolve_folder_scan_enabled(conn, current),
            "docx_export": True,
            "email_configured": bool(smtp_cfg["ready"]),
            "email_enabled": bool(smtp_cfg["enabled"]),
            "email_provider": smtp_cfg["provider"],
            # Gene - Dec, 17, 2026: Expose Resend sandbox flag and public site info without leaking sender email
            "email_sandbox": bool(smtp_cfg["resend_sandbox"]),
        },
        "site": {
            "name": smtp_cfg["site_name"],
            "public_base_url": smtp_cfg["public_base_url"],
        },
        # Gene - Dec 26, 2026: Expose configurable support contact separately so existing site contract stays unchanged
        "support": {
            "email": support_kv.get("support_email") or "support@myflo.com.au",
            "phone": support_kv.get("support_phone") or "02 9146 6210",
        },
    }
    # Gene - Dec, 25, 2026: return 304 when runtime metadata matches If-None-Match
    etag = build_weak_etag("runtime", payload)
    not_modified = check_not_modified(request, response, etag, vary="Accept-Encoding")
    if not_modified is not None:
        return not_modified
    return payload


# Gene - Dec 12, 2026: Serve deduplicated media uploads portably
settings.ensure_directories()


@app.get("/media/{file_path:path}", include_in_schema=False)
def serve_media_file(
    file_path: str,
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    """Serve deduplicated media assets dynamically from the active data/media directory."""
    # Gene - Dec 15, 2026: Resolve active media_dir per request so dynamic data_dir overrides work safely
    media_root = get_settings().media_dir.resolve()
    candidate = (media_root / file_path).resolve()
    if not file_path or not candidate.is_relative_to(media_root) or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Media file not found")
    # Gene - Dec 26, 2026: Enforce category and referencing-article audience RBAC on restricted screenshots
    rel_storage = candidate.relative_to(media_root).as_posix()
    meta_row = conn.execute(
        """
        SELECT c.default_audience AS aud
        FROM media_assets m
        LEFT JOIN categories c ON c.id = m.category_id
        WHERE m.storage_path = ?
        """,
        (rel_storage,),
    ).fetchone()
    allowed = allowed_audiences_for_user(user)
    required_aud = (meta_row["aud"] if meta_row and meta_row["aud"] else "public")
    if required_aud != "public":
        if required_aud not in allowed:
            raise HTTPException(status_code=404, detail="Media file not found")
        return FileResponse(
            str(candidate),
            headers={"Cache-Control": "private, max-age=300", "Vary": "Cookie, Authorization"},
        )
    media_ref = f"/media/{rel_storage}"
    ref_rows = conn.execute(
        "SELECT DISTINCT audience FROM articles WHERE INSTR(content_md, ?) > 0",
        (media_ref,),
    ).fetchall()
    ref_audiences = {str(r["audience"] or "public") for r in ref_rows}
    if ref_audiences and "public" not in ref_audiences:
        if not (ref_audiences & set(allowed)):
            raise HTTPException(status_code=404, detail="Media file not found")
        return FileResponse(
            str(candidate),
            headers={"Cache-Control": "private, max-age=300", "Vary": "Cookie, Authorization"},
        )
    return FileResponse(str(candidate), headers={"Cache-Control": "public, max-age=86400"})

# Gene - Dec 12, 2026: Serve built Vue 3 SPA from frontend/dist when available (single-port portable mode)
dist_dir = settings.frontend_dist_dir
if (dist_dir / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(dist_dir / "assets")), name="spa-assets")


# Gene - Dec, 17, 2026: Stop browsers and IIS ARR from caching index.html across deploys
SPA_INDEX_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
}


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    # Gene - Dec, 17, 2026: Return 404 for missing /assets files instead of serving index.html
    # if full_path.startswith("api/") or full_path == "api" or full_path.startswith("media/"):
    if (
        full_path.startswith("api/")
        or full_path == "api"
        or full_path.startswith("media/")
        or full_path.startswith("assets/")
    ):
        raise HTTPException(status_code=404, detail="Not found")

    # Gene - Dec 26, 2026: Honor monkeypatched dist_dir in tests while resolving frontend_dist_dir dynamically at runtime
    active_dist_dir = dist_dir if dist_dir != settings.frontend_dist_dir else get_settings().frontend_dist_dir
    if active_dist_dir.exists():
        candidate = (active_dist_dir / full_path).resolve()
        # Gene - Dec, 17, 2026: Use is_relative_to instead of string prefix check for path traversal safety
        # if full_path and str(candidate).startswith(str(dist_dir.resolve())) and candidate.is_file():
        if full_path and candidate.is_relative_to(active_dist_dir.resolve()) and candidate.is_file():
            # return FileResponse(str(candidate))
            file_headers = SPA_INDEX_HEADERS if candidate.name == "index.html" else None
            return FileResponse(str(candidate), headers=file_headers)
        index_html = active_dist_dir / "index.html"
        if index_html.exists():
            # return FileResponse(str(index_html))
            return FileResponse(str(index_html), headers=SPA_INDEX_HEADERS)

    return {
        "message": "myFLO Help Center API is running. Build frontend/dist or run Vite dev server for UI.",
        "health": "/api/health",
    }
