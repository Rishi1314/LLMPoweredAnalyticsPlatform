"""
app/config.py
Loads environment variables once at import time via python-dotenv.
All other modules import from here — single source of truth.
"""
import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY: str = os.environ["ANTHROPIC_API_KEY"]
DATABASE_URL: str = os.environ["DATABASE_URL"]          # e.g. postgresql+asyncpg://user:pass@host/db
REDIS_URL: str = os.environ["REDIS_URL"]                # e.g. redis://localhost:6379/0

# How long Redis should cache entries (seconds).
CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "3600"))

# Claude model — matches the resume bullet exactly.
CLAUDE_MODEL: str = "claude-sonnet-4-20250514"

# Classification threshold: probability ≥ this → "complex" route.
COMPLEX_THRESHOLD: float = float(os.getenv("COMPLEX_THRESHOLD", "0.5"))
