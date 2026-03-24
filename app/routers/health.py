"""
app/routers/health.py
GET /health — liveness + dependency status check.
"""
import logging

from fastapi import APIRouter

from app.cache import cache_stats, _client
from app.classifier import _pipeline
from app.db import engine
from app.schemas import HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    # PostgreSQL
    postgres_ok = False
    try:
        async with engine.connect() as conn:
            await conn.execute(__import__("sqlalchemy", fromlist=["text"]).text("SELECT 1"))
        postgres_ok = True
    except Exception as exc:
        logger.warning("Postgres health check failed: %s", exc)

    # Redis
    redis_ok = False
    stats: dict = {}
    try:
        await _client().ping()
        stats = await cache_stats()
        redis_ok = True
    except Exception as exc:
        logger.warning("Redis health check failed: %s", exc)
        stats = {"error": str(exc)}

    try:
        from app.classifier import _get_pipeline
        _get_pipeline()
        classifier_ok = True
    except Exception:
        classifier_ok = False
    overall = "ok" if (postgres_ok and redis_ok and classifier_ok) else "degraded"

    return HealthResponse(
        status=overall,
        postgres=postgres_ok,
        redis=redis_ok,
        classifier=classifier_ok,
        cache_stats=stats,
    )