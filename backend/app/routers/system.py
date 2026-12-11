from fastapi import APIRouter

from ..cache import cache
from ..config import _ON_VERCEL, get_settings
from ..db import database_health
from ..ratelimit import limiter
from ..services.runtime import get_runtime

router = APIRouter(tags=["system"])


@router.get("/health")
def health():
    s = get_settings()
    db_info = database_health()
    redis_info = cache.health()
    status = "ok" if db_info.get("ok") else "degraded"
    ephemeral_db = bool(_ON_VERCEL and db_info.get("dialect") == "sqlite")
    return {
        "status": status,
        "database": db_info,
        "redis": redis_info,
        "rate_limiter": limiter.backend,
        "storage_backend": s.storage_backend,
        "demo_mode": s.demo_mode,
        "ephemeral_db": ephemeral_db,
    }


@router.get("/system/model-status")
def model_status():
    """Shows whether results come from real models or fallback logic."""
    cached = cache.get_json("system:model_status")
    if cached is not None:
        return cached
    status = get_runtime().status
    cache.set_json("system:model_status", status, ttl_seconds=30)
    return status
