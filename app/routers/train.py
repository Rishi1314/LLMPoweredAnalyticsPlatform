"""
app/routers/train.py
POST /train — retrain the classifier on additional labelled examples.

Accepts a list of {"text": "...", "label": "simple" | "complex"} pairs,
merges them with the original 50 seed examples, and retrains from scratch.
The updated pipeline is pickled to disk so it survives a restart.
"""
import logging

from fastapi import APIRouter

from app.classifier import retrain
from app.schemas import TrainRequest, TrainResponse

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/train", response_model=TrainResponse)
async def train_classifier(body: TrainRequest) -> TrainResponse:
    """
    Retrain the TF-IDF + LogisticRegression pipeline.

    New examples are merged with the hardcoded seed set (50 examples)
    so the model always has a solid foundation.
    """
    new_examples = [
        (ex.text, 0 if ex.label == "simple" else 1)
        for ex in body.examples
    ]
    result = await retrain(new_examples)
    logger.info("Retrained classifier via /train endpoint.")
    return TrainResponse(**result)
