import os
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "dev-only-insecure-change-me"
_ON_VERCEL = bool(os.getenv("VERCEL"))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "production" if _ON_VERCEL else "development"
    demo_mode: bool = False
    secret_key: str = DEFAULT_SECRET
    access_token_minutes: int = 60
    database_url: str = "sqlite:////tmp/anvis.db" if _ON_VERCEL else "sqlite:///./data/anvis.db"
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
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.database_url = _normalise_db_url(s.database_url)
    if s.app_env == "production" and not _ON_VERCEL:
        if s.secret_key == DEFAULT_SECRET or len(s.secret_key) < 32:
            raise RuntimeError("SECRET_KEY must be set to a random value of at least 32 characters in production")
    elif _ON_VERCEL and (s.secret_key == DEFAULT_SECRET or len(s.secret_key) < 32):
        import logging

        logging.getLogger("anvis.config").warning(
            "SECRET_KEY is not set to a strong 32+ character secret on Vercel; configure SECRET_KEY in project settings."
        )
    return s
