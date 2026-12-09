"""Application configuration and feature flags loaded from environment."""

from functools import lru_cache
from typing import Literal, Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the MedContext AI FastAPI Gateway."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "MedContext AI Backend"
    ENVIRONMENT: Literal["development", "staging", "production"] = "development"
    API_V1_PREFIX: str = "/api/v1"

    # Database (Neon/Docker PostgreSQL in prod, SQLite async fallback locally)
    DATABASE_URL: str = "sqlite+aiosqlite:///./medcontext_dev.db"

    # JWT Security
    JWT_SECRET_KEY: str = "dev-insecure-change-in-production-32bytes"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Object Storage ($0 local volume default; optional MinIO / S3 / R2)
    STORAGE_BACKEND: Literal["local", "s3"] = "local"
    LOCAL_STORAGE_DIR: str = "./local_storage"
    S3_ENDPOINT_URL: Optional[str] = None
    S3_ACCESS_KEY: Optional[str] = None
    S3_SECRET_KEY: Optional[str] = None
    S3_BUCKET_NAME: str = "medcontext-files"

    # Internal AI Engine Microservice
    AI_ENGINE_URL: str = "http://localhost:8001"

    # Feature Flags
    ENABLE_DIFFERENTIAL_MODULE: bool = False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
