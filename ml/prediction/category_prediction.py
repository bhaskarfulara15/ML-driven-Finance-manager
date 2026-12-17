"""Inference module for Model 1: Random Forest Expense Categorization."""

from pathlib import Path
import sys
from typing import Any

import joblib
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.preprocessing.data_preprocessing import prepare_expense_dataframe

DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml" / "saved_models" / "expense_category_model.joblib"
_CACHED_ARTIFACT: dict[str, Any] | None = None
_CACHED_MTIME: float | None = None


def load_category_model(model_path: Path = DEFAULT_MODEL_PATH) -> dict[str, Any]:
    """Load the persisted Random Forest artifact, refreshing cache if retrained on disk."""
    global _CACHED_ARTIFACT, _CACHED_MTIME
    if not model_path.exists():
        raise FileNotFoundError(
            f"Saved Random Forest model not found at {model_path}. "
            "Run `python ml/training/train_expense_category.py` first."
        )

    mtime = model_path.stat().st_mtime
    if _CACHED_ARTIFACT is None or _CACHED_MTIME != mtime:
        _CACHED_ARTIFACT = joblib.load(model_path)
        _CACHED_MTIME = mtime
    return _CACHED_ARTIFACT


def predict_expense_category(
    description: str,
    amount: float = 0.0,
    model_path: Path = DEFAULT_MODEL_PATH,
) -> dict[str, Any]:
    """Predict expense category and probability confidence from description and amount."""
    artifact = load_category_model(model_path)
    pipeline = artifact["pipeline"]
    threshold = float(artifact.get("confidence_threshold", 0.45))

    input_df = pd.DataFrame([{"description": description, "amount": float(amount or 0.0)}])
    features_df = prepare_expense_dataframe(input_df)[
        ["cleaned_description", "amount", "log_amount", "desc_length", "word_count"]
    ]

    probabilities = pipeline.predict_proba(features_df)[0]
    classes = list(pipeline.classes_)
    ranked = sorted(
        zip(classes, probabilities),
        key=lambda item: float(item[1]),
        reverse=True,
    )

    best_category, best_prob = ranked[0]
    confidence = round(float(best_prob), 4)
    low_confidence = confidence < threshold

    return {
        "model_available": True,
        "predicted_category": str(best_category),
        "confidence": confidence,
        "confidence_percent": round(confidence * 100.0, 2),
        "low_confidence": low_confidence,
        "requires_manual_selection": low_confidence,
        "message": (
            "Low prediction confidence. Please verify or choose the category manually."
            if low_confidence
            else f"Predicted '{best_category}' with {round(confidence * 100.0, 1)}% confidence."
        ),
        "top_predictions": [
            {"category": str(cat), "confidence": round(float(prob), 4)}
            for cat, prob in ranked[:3]
        ],
        "model_metrics": artifact.get("metrics", {}),
    }
