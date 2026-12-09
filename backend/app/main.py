from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import models  # noqa: F401  (registers tables with Base.metadata)
from .cache import cache
from .config import get_settings
from .db import ensure_initialized, reset_initialized
from .logging_config import configure_logging, get_logger
from .ratelimit import limiter
from .routers import admin, auth, claims, matches, notifications, profile, recovery, reports, system

log = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    configure_logging(s.log_level)
    reset_initialized()
    ensure_initialized()
    cache.configure_from_env()
    limiter.configure()
    log.info("ANVIS AI API started (env=%s, storage=%s, rate_limiter=%s)", s.app_env, s.storage_backend, limiter.backend)
    yield


def create_app() -> FastAPI:
    s = get_settings()
    configure_logging(s.log_level)
    app = FastAPI(title="ANVIS AI API", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        path = request.url.path
        if path.startswith(("/api/auth/", "/api/admin/", "/api/claims/", "/api/recoveries/", "/api/profile")):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    for module in (system, auth, profile, reports, matches, claims, recovery, notifications, admin):
        app.include_router(module.router, prefix="/api")

    if s.frontend_dist and Path(s.frontend_dist, "index.html").is_file():
        _mount_spa(app, Path(s.frontend_dist))
    return app


def _mount_spa(app: FastAPI, dist: Path) -> None:
    """Serve the built React app from the same origin (single container deployments)."""
    from fastapi import HTTPException
    from fastapi.responses import FileResponse

    root = dist.resolve()

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404)
        candidate = (root / full_path).resolve()
        if full_path and candidate.is_file() and root in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(root / "index.html")


app = create_app()
