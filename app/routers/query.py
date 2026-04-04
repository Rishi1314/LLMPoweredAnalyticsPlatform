"""
app/routers/query.py
POST /query — classifies and routes portfolio analytics queries.
"""
import logging
from fastapi import APIRouter, HTTPException, Response
from app.cache import get_cached_response, set_cached_response
from app.classifier import classify
from app.db import lookup_portfolio
from app.llm import ask_claude
from app.schemas import QueryRequest, QueryResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/query", response_model=QueryResponse)
async def handle_query(body: QueryRequest, response: Response) -> QueryResponse:
    query_text = body.query.strip()

    # Step 1: Cache check
    cached = await get_cached_response(query_text)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return QueryResponse(**cached, cache_hit=True)

    response.headers["X-Cache"] = "MISS"

    # Step 2: Classify
    label, confidence = classify(query_text)
    logger.info("Classified '%s…' as %s (conf=%.2f)", query_text[:40], label, confidence)

    # Step 3: Route
    answer: str
    route: str

    if label == "simple":
        db_result = await lookup_portfolio(query_text)
        if db_result:
            answer = db_result
            route = "db"
        else:
            answer = await _call_claude_safe(query_text)
            route = "llm"
    else:
        answer = await _call_claude_safe(query_text)
        route = "llm"

    # Step 4: Cache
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
    try:
        return await ask_claude(query_text)
    except Exception as exc:
        logger.error("Claude API error: %s", exc)
        raise HTTPException(status_code=502, detail=f"LLM backend unavailable: {exc}") from exc