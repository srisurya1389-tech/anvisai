import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_FALLBACK_SECRET = "dev-only-insecure-secret-change-me-local"
_INSECURE_MARKERS = ("dev-only-insecure", "replace-with-", "change-me")
_ON_VERCEL = bool(os.getenv("VERCEL"))


def _pick_database_url() -> str:
    """Resolve DATABASE_URL or managed Postgres env vars (Vercel/Neon/Supabase) automatically."""
    for key in (
        "DATABASE_URL",
        "POSTGRES_URL",
        "POSTGRES_PRISMA_URL",
        "POSTGRES_URL_NON_POOLING",
        "NEON_DATABASE_URL",
        "SUPABASE_DB_URL",
    ):
        val = os.getenv(key, "").strip()
        if val:
            return val
    return "sqlite:////tmp/anvis.db" if _ON_VERCEL else "sqlite:///./data/anvis.db"


def _pick_redis_url() -> str:
    for key in ("REDIS_URL", "KV_URL", "UPSTASH_REDIS_URL"):
        val = os.getenv(key, "").strip()
        if val:
            return val
    return ""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "production" if _ON_VERCEL else "development"
    demo_mode: bool = False
    secret_key: str = "" if _ON_VERCEL else DEV_FALLBACK_SECRET
    access_token_minutes: int = 480
    database_url: str = ""
    redis_url: str = ""
    storage_backend: str = "local"  # local | gcs
    gcs_bucket: str = ""
    gcs_prefix: str = "uploads/"
    upload_dir: str = "/tmp/anvis/uploads" if _ON_VERCEL else "./data/uploads"
    max_upload_bytes: int = 5 * 1024 * 1024
    max_uploads_per_report: int = 4
    recovery_code_ttl_hours: int = 72
    recovery_max_attempts: int = 5
    cors_origins: str = "http://localhost:5173"
    rate_limit_per_minute: int = 20
    admin_email: str = ""
    admin_password: str = ""
    visual_model_enabled: bool = False
    visual_model_name: str = "ViT-B-32"
    visual_model_pretrained: str = "laion2b_s34b_b79k"
    text_model_enabled: bool = False
    text_model_name: str = "all-MiniLM-L6-v2"
    fusion_model_path: str = ""
    gnn_model_path: str = ""
    checkpoints_dir: str = "/tmp/anvis/checkpoints" if _ON_VERCEL else "./data/checkpoints"
    match_weights_json: str = ""
    frontend_dist: str = ""  # path to built SPA; served by the API when set
    log_level: str = "INFO"

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        for env_key in ("FRONTEND_URL", "VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            val = os.getenv(env_key, "").strip()
            if not val:
                continue
            origin = val if val.startswith(("http://", "https://")) else f"https://{val}"
            if origin not in origins:
                origins.append(origin)
        return origins


def _normalise_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    if url.startswith("postgresql+psycopg://") and "?" in url:
        base, qs = url.split("?", 1)
        params = [p for p in qs.split("&") if p and not p.startswith(("pgbouncer=", "supa="))]
        return f"{base}?{'&'.join(params)}" if params else base
    return url


def _is_weak_secret(secret: str) -> bool:
    low = (secret or "").strip().lower()
    return len(low) < 32 or any(marker in low for marker in _INSECURE_MARKERS)


def validate_startup_config(s: Settings) -> list[str]:
    """Validate runtime environment settings; raises RuntimeError on unsafe production config."""
    warnings: list[str] = []
    if s.storage_backend.lower() not in ("local", "gcs"):
        raise RuntimeError(f"Unsupported STORAGE_BACKEND '{s.storage_backend}'; expected 'local' or 'gcs'")
    if s.storage_backend.lower() == "gcs" and not s.gcs_bucket.strip():
        raise RuntimeError("GCS_BUCKET must be set when STORAGE_BACKEND=gcs")

    if s.app_env == "production":
        if "*" in s.cors_origin_list:
            raise RuntimeError("CORS_ORIGINS cannot contain wildcard '*' when APP_ENV=production")
        if _is_weak_secret(s.secret_key):
            if not _ON_VERCEL:
                raise RuntimeError(
                    "SECRET_KEY must be set to a cryptographically random value of at least 32 characters in production"
                )
            warnings.append("SECRET_KEY is missing or weak on Vercel; configure a 32+ char secret in Vercel env vars.")
        if s.admin_email.strip() and (len(s.admin_password.strip()) < 10 or "replace-with-" in s.admin_password.lower()):
            raise RuntimeError("ADMIN_PASSWORD must be at least 10 characters and non-placeholder in production")
        if s.demo_mode:
            warnings.append("DEMO_MODE=true in production; disable DEMO_MODE before public launch.")
    else:
        if not s.secret_key:
            s.secret_key = DEV_FALLBACK_SECRET

    for msg in warnings:
        import logging

        logging.getLogger("anvis.config").warning(msg)
    return warnings


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.secret_key = s.secret_key.strip()
    s.admin_email = s.admin_email.strip()
    s.admin_password = s.admin_password.strip()
    s.gcs_bucket = s.gcs_bucket.strip()
    s.redis_url = s.redis_url.strip() or _pick_redis_url()
    raw_db = s.database_url.strip() or _pick_database_url()
    s.database_url = _normalise_db_url(raw_db)
    if _ON_VERCEL and not s.secret_key:
        s.secret_key = DEV_FALLBACK_SECRET
    validate_startup_config(s)
    return s
