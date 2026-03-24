"""
app/cache.py
Async Redis cache using redis-py (redis.asyncio).
"""
import hashlib
import json
import logging
from typing import Any

import redis.asyncio as aioredis

from app.config import REDIS_URL, CACHE_TTL_SECONDS

logger = logging.getLogger(__name__)


def _client() -> aioredis.Redis:
    """Returns a Redis client, creating it if needed. Safe across subprocesses."""
    return aioredis.from_url(REDIS_URL, decode_responses=True)


async def init_cache() -> None:
    """Verify Redis is reachable at startup."""
    await _client().ping()
    logger.info("Redis connection established.")


def cache_key(prefix: str, text: str) -> str:
    digest = hashlib.sha256(text.strip().lower().encode()).hexdigest()
    return f"{prefix}:{digest}"


async def get_cached_response(query: str) -> dict | None:
    key = cache_key("resp", query)
    raw = await _client().get(key)
    if raw is None:
        return None
    return json.loads(raw)


async def set_cached_response(query: str, response: dict) -> None:
    key = cache_key("resp", query)
    await _client().setex(key, CACHE_TTL_SECONDS, json.dumps(response))


async def get_cached_classification(query: str) -> str | None:
    key = cache_key("clf", query)
    return await _client().get(key)


async def set_cached_classification(query: str, label: str) -> None:
    key = cache_key("clf", query)
    await _client().setex(key, CACHE_TTL_SECONDS, label)


async def cache_stats() -> dict[str, Any]:
    try:
        client = _client()
        info = await client.info("stats")
        clients = await client.info("clients")
        return {
            "keyspace_hits": info.get("keyspace_hits", 0),
            "keyspace_misses": info.get("keyspace_misses", 0),
            "connected_clients": clients.get("connected_clients", 0),
        }
    except Exception as exc:
        return {"error": str(exc)}