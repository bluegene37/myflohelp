# Gene - Dec 12, 2026: FastAPI application entrypoint serving API, media assets, and portable Vue SPA
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .config import get_settings
from .database import get_db
from .init_db import initialize_database
from .routers import ai, articles, auth, categories, context, exports, feedback_settings, imports, search
from .services.exporter_pdf import find_browser_executable
from .services.gemini_service import is_ai_configured


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    initialize_database(seed_welcome=True)
    yield


app = FastAPI(
    title="myFLO Help Center API",
    version="1.0.0",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Gene - Dec 12, 2026: Mount all API routers
app.include_router(auth.router)
app.include_router(categories.router)
app.include_router(articles.router)
app.include_router(search.router)
app.include_router(imports.router)
app.include_router(ai.router)
app.include_router(exports.router)
app.include_router(context.router)
app.include_router(feedback_settings.router)


@app.get("/api/health")
def health_check():
    current = get_settings()
    return {
        "status": "ok",
        "service": "myflo-help-center",
        "environment": current.resolved_app_env,
        "is_serverless": current.is_vercel,
        "ephemeral_storage": current.is_vercel,
    }


# Gene - Dec 14, 2026: Expose runtime environment metadata and staging banner config to the SPA
@app.get("/api/v1/runtime")
def runtime_info(conn=Depends(get_db)):
    current = get_settings()
    label_map = {
        "preview": "PREVIEW ENVIRONMENT",
        "staging": "STAGING ENVIRONMENT",
        "development": "STAGING / TEST MODE",
        "production": "PRODUCTION",
    }
    return {
        "service": "myflo-help-center",
        "environment": current.resolved_app_env,
        "is_vercel": current.is_vercel,
        "is_serverless": current.is_vercel,
        "ephemeral_storage": current.is_vercel,
        "git_branch": current.git_branch,
        "git_sha": current.git_sha,
        "staging_banner": {
            "enabled": current.staging_banner_enabled,
            "label": label_map.get(current.resolved_app_env, "STAGING ENVIRONMENT"),
            "message": current.staging_banner_message,
        },
        "capabilities": {
            "pdf_export": find_browser_executable() is not None,
            "folder_scan": not current.is_vercel,
            "docx_export": True,
            "ai_configured": is_ai_configured(conn),
        },
    }


# Gene - Dec 12, 2026: Serve deduplicated media uploads portably
settings.ensure_directories()
app.mount("/media", StaticFiles(directory=str(settings.media_dir)), name="media")

# Gene - Dec 12, 2026: Serve built Vue 3 SPA from frontend/dist when available (single-port portable mode)
dist_dir = settings.frontend_dist_dir
if (dist_dir / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(dist_dir / "assets")), name="spa-assets")


@app.get("/{full_path:path}", include_in_schema=False)
def spa_fallback(full_path: str):
    if full_path.startswith("api/") or full_path == "api" or full_path.startswith("media/"):
        raise HTTPException(status_code=404, detail="Not found")

    if dist_dir.exists():
        candidate = (dist_dir / full_path).resolve()
        if full_path and str(candidate).startswith(str(dist_dir.resolve())) and candidate.is_file():
            return FileResponse(str(candidate))
        index_html = dist_dir / "index.html"
        if index_html.exists():
            return FileResponse(str(index_html))

    return {
        "message": "myFLO Help Center API is running. Build frontend/dist or run Vite dev server for UI.",
        "health": "/api/health",
    }
