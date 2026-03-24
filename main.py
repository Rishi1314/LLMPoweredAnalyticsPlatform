"""
LLM-Powered Analytics Platform — main.py
FastAPI entry point. Wires together routing, middleware, and lifespan events.
"""
import time
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.routers import query, health, train
from app.db import init_db
from app.cache import init_cache
from app.classifier import init_classifier

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle hook."""
    logger.info("Starting up — initialising DB, cache, and classifier…")
    await init_db()
    await init_cache()
    await init_classifier()
    logger.info("All services ready.")
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title="LLM-Powered Analytics Platform",
    description="TF-IDF + LogisticRegression query router with Redis caching and Claude API integration.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_response_time_header(request: Request, call_next):
    """Attaches X-Response-Time (ms) to every response so latency is measurable."""
    start = time.perf_counter()
    response: Response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Response-Time"] = f"{elapsed_ms}ms"
    return response


app.include_router(health.router)
app.include_router(query.router)
app.include_router(train.router)
