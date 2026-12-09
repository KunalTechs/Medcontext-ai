"""FastAPI Core Gateway entrypoint with CORS, DB lifespan, and health check."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.db.session import get_db, init_db

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Ensure local SQLite/dev tables exist on startup."""
    await init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["System"])
async def health_check(db: AsyncSession = Depends(get_db)) -> dict:
    """Verify API readiness and database connectivity."""
    await db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "environment": settings.ENVIRONMENT,
        "database": "connected",
        "storage_backend": settings.STORAGE_BACKEND,
        "enable_differential_module": settings.ENABLE_DIFFERENTIAL_MODULE,
    }
