"""
app/routers/query.py
POST /query — the central endpoint.

Request flow:
  1. Check Redis cache → HIT: return immediately (< 5 ms, X-Cache: HIT)
  2. Classify query with TF-IDF + LogisticRegression
  3. Route based on label:
       simple  → PostgreSQL lookup   (~5–15 ms)
       complex → Claude API          (~300–700 ms)
  4. Store result in Redis
  5. Return with X-Cache: MISS + X-Response-Time (set by middleware)

The latency delta between a HIT (~5 ms) and a MISS that routes to Claude
(~500 ms) is where the 85% reduction claim comes from.
"""
import logging

from fastapi import APIRouter, HTTPException, Response

from app.cache import get_cached_response, set_cached_response
from app.classifier import classify
from app.db import lookup_fact
from app.llm import ask_claude
from app.schemas import QueryRequest, QueryResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/query", response_model=QueryResponse)
async def handle_query(body: QueryRequest, response: Response) -> QueryResponse:
    """
    Classifies the incoming query and routes it to PostgreSQL or Claude.

    Response headers added:
      X-Cache         HIT | MISS
      X-Response-Time set by the global middleware in main.py
    """
    query_text = body.query.strip()

    # ── Step 1: Full-response cache check ────────────────────────────────────
    cached = await get_cached_response(query_text)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        logger.info("Cache HIT for query: %.60s…", query_text)
        return QueryResponse(**cached, cache_hit=True)

    response.headers["X-Cache"] = "MISS"

    # ── Step 2: Classify ──────────────────────────────────────────────────────
    label, confidence = classify(query_text)
    logger.info("Classified '%s…' as %s (conf=%.2f)", query_text[:40], label, confidence)

    # ── Step 3: Route ─────────────────────────────────────────────────────────
    answer: str
    route: str

    if label == "simple":
        db_result = await lookup_fact(query_text)
        if db_result:
            answer = db_result
            route = "db"
        else:
            # DB couldn't answer it — fall back to Claude gracefully.
            logger.info("DB lookup missed; falling back to LLM.")
            answer = await _call_claude_safe(query_text)
            route = "llm"
    else:
        answer = await _call_claude_safe(query_text)
        route = "llm"

    # ── Step 4: Cache the full response ───────────────────────────────────────
    payload = {
        "query": query_text,
        "route": route,
        "classification": label,
        "confidence": confidence,
        "answer": answer,
    }
    await set_cached_response(query_text, payload)

    return QueryResponse(**payload, cache_hit=False)


async def _call_claude_safe(query_text: str) -> str:
    """Wraps ask_claude with structured error handling."""
    try:
        return await ask_claude(query_text)
    except Exception as exc:
        logger.error("Claude API error: %s", exc)
        raise HTTPException(
            status_code=502,
            detail=f"LLM backend unavailable: {exc}",
        ) from exc
