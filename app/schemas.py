"""
app/schemas.py
Pydantic v2 models for request validation and response serialisation.
"""
from typing import Literal
from pydantic import BaseModel, Field


# ── /query ────────────────────────────────────────────────────────────────────

class QueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=2000,
                       description="Natural-language analytics question.")


class QueryResponse(BaseModel):
    query: str
    route: Literal["db", "llm"]              # which backend handled the query
    classification: Literal["simple", "complex"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    answer: str
    cache_hit: bool


# ── /train ────────────────────────────────────────────────────────────────────

class LabelledExample(BaseModel):
    text: str = Field(..., min_length=3)
    label: Literal["simple", "complex"]


class TrainRequest(BaseModel):
    examples: list[LabelledExample] = Field(..., min_length=1)


class TrainResponse(BaseModel):
    examples_used: int
    status: str


# ── /health ───────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    postgres: bool
    redis: bool
    classifier: bool
    cache_stats: dict
