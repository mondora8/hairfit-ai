from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    environment: str = "development"  # development | production
    app_secret: str = "dev-only-secret-change-me-0123456789abcdef"
    database_url: str = "postgresql://postgres@localhost:5432/hairfit"
    allowed_origins: str = "http://localhost:3000"
    trusted_proxy_hops: int = 1  # number of proxies that append to X-Forwarded-For in front of this service

    auth_mode: str = "local"  # local | supabase
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""  # only for projects that still sign with the legacy shared secret

    storage_mode: str = "local"  # local | supabase | vercel_blob (reads BLOB_READ_WRITE_TOKEN)
    storage_dir: Path = ROOT / ".storage"
    storage_bucket: str = "hairfit-private"

    tryon_provider: str = "none"  # none | openai_compatible | gemini
    tryon_api_key: str = ""
    tryon_base_url: str = "https://ai-gateway.vercel.sh/v1"
    tryon_model: str = "google/gemini-3.1-flash-image"
    tryon_provider_label: str = "Google Gemini, through Vercel AI Gateway"
    tryon_timeout_s: int = 150
    tryon_attempts: int = 2  # paid calls per preview, at most: a second one only if the first fails quality checks
    tryon_workers: int = 2
    worker_mode: str = "threads"  # threads: always-on server. request: serverless, where work only happens during a request
    cron_secret: str = ""  # lets the scheduler call /api/cron/cleanup

    guest_tryons_per_day: int = 3
    user_tryons_per_day: int = 15
    global_tryons_per_day: int = 300  # hard ceiling on daily spend
    analyses_per_hour: int = 20
    uploads_per_hour: int = 20
    logins_per_quarter_hour: int = 10

    max_upload_mb: int = 10
    retention_hours: int = 24
    guest_token_days: int = 7
    signed_url_seconds: int = 900

    @property
    def tryon_ready(self) -> bool:
        return self.tryon_provider != "none" and bool(self.tryon_api_key)

    @model_validator(mode="after")
    def _check(self):
        if self.environment == "production":
            if self.app_secret.startswith("dev-only") or len(self.app_secret) < 32:
                raise ValueError("APP_SECRET must be a random string of 32+ characters in production")
            if self.storage_mode == "local":
                raise ValueError("STORAGE_MODE=local is for development; use supabase or vercel_blob in production")
        if "supabase" in (self.auth_mode, self.storage_mode) and not self.supabase_url:
            raise ValueError("SUPABASE_URL is required for supabase auth or storage")
        if self.storage_mode == "supabase" and not self.supabase_service_role_key:
            raise ValueError("SUPABASE_SERVICE_ROLE_KEY is required for supabase storage")
        if self.environment == "production" and self.worker_mode == "request" and len(self.cron_secret) < 16:
            raise ValueError("CRON_SECRET (16+ characters) is required when WORKER_MODE=request, or photos would never be cleaned up")
        return self


@lru_cache
def settings() -> Settings:
    return Settings()
