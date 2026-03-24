"""
app/classifier.py
TF-IDF vectoriser + Logistic Regression classifier.

The classifier answers one question per query:
  "Should this go to PostgreSQL (simple) or Claude API (complex)?"

Training data: 50 hand-labelled examples covering analytics domain queries.
  - Label 0 = "simple"  → direct DB lookup
  - Label 1 = "complex" → Claude API

Why TF-IDF + LogisticRegression?
  - Interpretable: you can inspect coef_ to see which n-grams push toward complex.
  - Fast: inference is microseconds — no added latency on the hot path.
  - Trainable online: POST /train can retrain with new labels at runtime.
"""
import asyncio
import logging
import pickle
from pathlib import Path
from typing import Literal

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

logger = logging.getLogger(__name__)

# Path where the trained pipeline is persisted between restarts.
MODEL_PATH = Path(__file__).parent.parent / "classifier_pipeline.pkl"
QueryLabel = Literal["simple", "complex"]

# ── 50 labelled training examples ─────────────────────────────────────────────
#
# "simple"  — factual lookups answerable from the analytics_facts table.
# "complex" — require reasoning, trend analysis, comparison, or generation.
#
SEED_TRAINING_DATA: list[tuple[str, int]] = [
    # ── simple (label=0) ──────────────────────────────────────────────────────
    ("What was total revenue in Q1 2024?",                     0),
    ("Show me revenue for Q2",                                 0),
    ("What is the churn rate for Q3 2024?",                    0),
    ("How many active users did we have in January?",          0),
    ("Give me page views for Q2 2024",                         0),
    ("What was the average order value in Q1?",                0),
    ("How many support tickets were filed in Q4?",             0),
    ("Show conversion rate for Q2",                            0),
    ("What was Q3 revenue?",                                   0),
    ("How many monthly active users in October?",              0),
    ("What is our churn rate this quarter?",                   0),
    ("Tell me the revenue figure for Q4 2024",                 0),
    ("What were page views in Q1?",                            0),
    ("Show me AOV for Q2",                                     0),
    ("How many tickets in Q1 2024?",                           0),
    ("What is MAU for July?",                                  0),
    ("Revenue Q2",                                             0),
    ("Churn Q4",                                               0),
    ("Support tickets April",                                  0),
    ("Conversion rate January",                                0),
    ("What was average order value last quarter?",             0),
    ("Give me Q3 page views",                                  0),
    ("Q1 active users count",                                  0),
    ("Total revenue October",                                  0),
    ("How many tickets Q2?",                                   0),

    # ── complex (label=1) ─────────────────────────────────────────────────────
    ("Why did churn spike in Q2 and how can we reduce it?",    1),
    ("Analyse the revenue trend across all four quarters",     1),
    ("What factors are driving the increase in active users?", 1),
    ("Compare Q1 and Q3 performance across all metrics",       1),
    ("Predict revenue for Q1 2025 based on current trends",    1),
    ("What should we prioritise to improve conversion rate?",  1),
    ("How does our churn compare to SaaS industry benchmarks?",1),
    ("Explain the relationship between support tickets and churn",1),
    ("What is the lifetime value of our average customer?",    1),
    ("Suggest three strategies to increase average order value",1),
    ("Summarise our annual performance and key takeaways",     1),
    ("Which quarter showed the strongest unit economics?",     1),
    ("Is the growth in page views translating to revenue?",    1),
    ("Draft an executive summary of Q4 results",               1),
    ("How should we allocate marketing budget given these trends?",1),
    ("Identify anomalies in the churn data",                   1),
    ("What does the conversion rate trajectory imply for 2025?",1),
    ("Build a narrative around our active user growth",        1),
    ("What are the leading indicators of revenue growth here?",1),
    ("How does the support ticket volume correlate with churn?",1),
    ("Give me a SWOT analysis based on these analytics",       1),
    ("What would a 10% improvement in conversion rate mean for revenue?",1),
    ("Why might AOV have plateaued — what levers exist?",      1),
    ("Compare our Q4 metrics to typical SaaS growth benchmarks",1),
    ("Generate a board-ready slide narrative from Q3 data",    1),
]

# ── Module-level pipeline (loaded once, reused across requests) ───────────────

_pipeline: Pipeline | None = None


def _build_pipeline() -> Pipeline:
    """
    Creates a fresh sklearn Pipeline:
      TfidfVectorizer  → sparse TF-IDF matrix (unigrams + bigrams)
      LogisticRegression → binary classification (simple=0 / complex=1)
    """
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            ngram_range=(1, 2),     # unigrams + bigrams catch phrases like "trend analysis"
            max_features=500,       # keeps the feature space small and fast
            sublinear_tf=True,      # log-scale TF reduces dominance of high-freq terms
            stop_words="english",
        )),
        ("clf", LogisticRegression(
            C=1.0,                  # default regularisation — works well on small datasets
            max_iter=1000,
            random_state=42,
            solver="lbfgs",
        )),
    ])

def _get_pipeline() -> Pipeline:
    """Returns the pipeline, loading from disk if the global is None (subprocess case)."""
    global _pipeline
    if _pipeline is not None:
        return _pipeline
    if MODEL_PATH.exists():
        with open(MODEL_PATH, "rb") as f:
            _pipeline = pickle.load(f)
        logger.info("Classifier lazy-loaded from disk.")
        return _pipeline
    raise RuntimeError("Classifier not initialised and no model file found.")

def _train(examples: list[tuple[str, int]]) -> Pipeline:
    texts, labels = zip(*examples)
    pipe = _build_pipeline()
    pipe.fit(list(texts), list(labels))
    return pipe


async def init_classifier() -> None:
    """
    Called once at startup.
    Loads a persisted model from disk if available; otherwise trains from seed data.
    """
    global _pipeline
    if MODEL_PATH.exists():
        with open(MODEL_PATH, "rb") as f:
            _pipeline = pickle.load(f)
        logger.info("Classifier loaded from disk.")
    else:
        _pipeline = await asyncio.to_thread(_train, SEED_TRAINING_DATA)
        _persist()
        logger.info("Classifier trained on seed data and persisted.")


def _persist() -> None:
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(_pipeline, f)


async def retrain(new_examples: list[tuple[str, int]]) -> dict:
    """
    Merge new examples with seed data and retrain from scratch.
    Returns basic accuracy info for the /train endpoint response.
    """
    global _pipeline
    combined = SEED_TRAINING_DATA + new_examples
    _pipeline = await asyncio.to_thread(_train, combined)
    _persist()
    logger.info("Classifier retrained on %d examples.", len(combined))
    return {"examples_used": len(combined), "status": "retrained"}


def classify(query: str) -> tuple[QueryLabel, float]:
    """
    Returns (label, confidence_probability).
    label = "simple" | "complex"
    """
    pipe = _get_pipeline()
    prob = pipe.predict_proba([query])[0]
    label_idx: int = int(np.argmax(prob))
    label: QueryLabel = "complex" if label_idx == 1 else "simple"
    confidence: float = float(prob[label_idx])
    return label, confidence
