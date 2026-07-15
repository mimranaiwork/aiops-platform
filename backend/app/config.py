"""
Application configuration.

All runtime configuration is driven by environment variables (see .env.example
at the repo root). This keeps the same Docker image usable across
dev / staging / on-prem production environments without code changes.
"""
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- General ---
    APP_NAME: str = "AIOps Automation Platform"
    ENVIRONMENT: str = "development"  # development | staging | production
    LOG_LEVEL: str = "INFO"
    API_PREFIX: str = "/api/v1"

    # --- Security ---
    # Shared secret that internal callers (n8n, scripts) must send as
    # the `X-API-Key` header. Rotate this for production deployments.
    INTERNAL_API_KEY: str = "change-me-internal-key"

    # --- Database ---
    # Defaults to local SQLite so the platform can be evaluated without
    # standing up Postgres. Production deployments should point this at
    # the bundled Postgres container (see docker-compose.yml).
    DATABASE_URL: str = "sqlite:////data/aiops.db"

    # --- Ollama (local LLM reasoning engine) ---
    OLLAMA_BASE_URL: str = "http://ollama:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    OLLAMA_TIMEOUT_SECONDS: int = 120

    # --- n8n (workflow & task execution) ---
    N8N_BASE_URL: str = "http://n8n:5678"
    N8N_WEBHOOK_PATH_PREFIX: str = "/webhook"
    N8N_API_KEY: Optional[str] = None

    # --- Email (SMTP) ---
    SMTP_HOST: str = "smtp.example.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_USE_TLS: bool = True
    SMTP_FROM_ADDRESS: str = "aiops-bot@example.com"
    SMTP_FROM_NAME: str = "AIOps Automation Platform"

    # --- File system integrations ---
    LOG_WATCH_DIR: str = "/data/logs"
    REPORTS_DIR: str = "/data/reports"
    UPLOADS_DIR: str = "/data/uploads"
    MAX_FILE_READ_BYTES: int = 2_000_000  # cap what we feed into the LLM

    # --- Scheduler ---
    ENABLE_SCHEDULER: bool = True
    DAILY_LOG_SCAN_CRON: str = "0 8 * * *"  # 08:00 every day

    def ensure_directories(self) -> None:
        for path in (self.LOG_WATCH_DIR, self.REPORTS_DIR, self.UPLOADS_DIR):
            Path(path).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
