"""
app/classifier.py
TF-IDF + Logistic Regression classifier — portfolio analytics domain.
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

MODEL_PATH = Path(__file__).parent.parent / "classifier_pipeline.pkl"
QueryLabel = Literal["simple", "complex"]

SEED_TRAINING_DATA: list[tuple[str, int]] = [
    # ── simple (label=0) — factual DB lookups ─────────────────────────────────
    ("Show me portfolio P-0042",                                           0),
    ("What are the holdings in P-0100?",                                   0),
    ("What is the Sharpe ratio of P-0500?",                                0),
    ("What is the annual return of portfolio P-0001?",                     0),
    ("Give me the volatility for P-0250",                                  0),
    ("What is the max drawdown for P-0750?",                               0),
    ("How many portfolios are in the technology sector?",                  0),
    ("How many financial sector portfolios do we have?",                   0),
    ("How many healthcare portfolios?",                                    0),
    ("What is the current price of AAPL?",                                 0),
    ("What is NVDA trading at?",                                           0),
    ("Show me the latest price of MSFT",                                   0),
    ("What does GOOGL cost right now?",                                    0),
    ("What is the TSLA price?",                                            0),
    ("Top 5 best performing portfolios",                                   0),
    ("Which portfolios have the highest return?",                          0),
    ("Show best performing portfolios",                                    0),
    ("What is the average Sharpe ratio across all portfolios?",            0),
    ("Average annual return across all portfolios",                        0),
    ("What is the mean volatility of all portfolios?",                     0),
    ("Portfolio P-0010 details",                                           0),
    ("Show me P-0999",                                                     0),
    ("Holdings for portfolio P-0333",                                      0),
    ("What is the total value of P-0042?",                                 0),
    ("What sector is P-0100 in?",                                          0),

    # ── complex (label=1) — reasoning, analysis, comparison ───────────────────
    ("Which portfolios are overexposed to tech sector risk?",              1),
    ("Analyse the risk-return tradeoff across all portfolios",             1),
    ("Why do high Sharpe ratio portfolios tend to have lower drawdowns?",  1),
    ("Compare technology vs healthcare sector portfolio performance",      1),
    ("Which portfolio construction strategy minimises drawdown?",          1),
    ("What does a negative Sharpe ratio indicate about a portfolio?",      1),
    ("How should I rebalance a portfolio with high volatility?",           1),
    ("Identify portfolios that are likely overfit to recent market trends",1),
    ("What is the correlation between volatility and annual return?",      1),
    ("Which sectors are underrepresented in the top performing portfolios?",1),
    ("Explain the risk profile of portfolios heavy in energy stocks",      1),
    ("What would a 10% market correction do to technology portfolios?",    1),
    ("Suggest a diversification strategy for portfolios with Sharpe below 0.5",1),
    ("Draft an investment committee summary of portfolio performance",     1),
    ("How do NVDA-heavy portfolios compare to AAPL-heavy ones?",          1),
    ("What macroeconomic factors explain the variance in portfolio returns?",1),
    ("Which portfolios have the best risk-adjusted returns?",              1),
    ("Analyse concentration risk across the top 100 portfolios",           1),
    ("How does sector allocation affect Sharpe ratio?",                    1),
    ("Build a narrative around the performance dispersion across portfolios",1),
    ("What are the leading indicators of max drawdown in these portfolios?",1),
    ("Compare drawdown profiles of energy vs technology portfolios",       1),
    ("Which portfolios would benefit most from adding bonds?",             1),
    ("Explain why some portfolios have negative annual returns",           1),
    ("Generate a board-ready performance attribution report",              1),
]

_pipeline: Pipeline | None = None


def _build_pipeline() -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=500,
            sublinear_tf=True,
            stop_words="english",
        )),
        ("clf", LogisticRegression(
            C=1.0,
            max_iter=1000,
            random_state=42,
            solver="lbfgs",
        )),
    ])


def _get_pipeline() -> Pipeline:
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
    global _pipeline
    # Always retrain on startup so new seed examples take effect
    _pipeline = await asyncio.to_thread(_train, SEED_TRAINING_DATA)
    _persist()
    logger.info("Classifier trained on %d seed examples.", len(SEED_TRAINING_DATA))


def _persist() -> None:
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(_pipeline, f)


async def retrain(new_examples: list[tuple[str, int]]) -> dict:
    global _pipeline
    combined = SEED_TRAINING_DATA + new_examples
    _pipeline = await asyncio.to_thread(_train, combined)
    _persist()
    return {"examples_used": len(combined), "status": "retrained"}


def classify(query: str) -> tuple[QueryLabel, float]:
    pipe = _get_pipeline()
    prob = pipe.predict_proba([query])[0]
    label_idx: int = int(np.argmax(prob))
    label: QueryLabel = "complex" if label_idx == 1 else "simple"
    confidence: float = float(prob[label_idx])
    return label, confidence