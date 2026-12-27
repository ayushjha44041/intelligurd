from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    environment: Literal["development", "production", "test"] = "production"
    database_url: str
    secret_key: str = Field(min_length=32)
    redis_url: str = ""
    frontend_url: str = "http://localhost:5173"
    cookie_secure: bool = True

    access_token_minutes: int = 15
    refresh_token_days: int = 7
    invitation_hours: int = 48
    reset_token_minutes: int = 30

    # Shared by the API and the Celery worker. Never served as static files.
    storage_dir: Path = Path(__file__).resolve().parents[2] / "storage"
    max_upload_mb: int = Field(500, gt=0)
    # Fernet key that encrypts camera stream URLs at rest.
    source_encryption_key: str = ""
    # Loopback stream addresses are refused unless this is set (local testing only).
    allow_loopback_streams: bool = False

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@intelliguard.local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
