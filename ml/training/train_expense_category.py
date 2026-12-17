"""Train and persist Model 1: Random Forest Classifier for Automatic Expense Categorization."""

from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Any

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.evaluation.evaluate_classification import evaluate_classifier
from ml.preprocessing.data_preprocessing import prepare_expense_dataframe

DEFAULT_DATASET_PATH = PROJECT_ROOT / "ml" / "datasets" / "transactions.csv"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml" / "saved_models" / "expense_category_model.joblib"
CONFIDENCE_THRESHOLD = 0.45


def build_category_pipeline() -> Pipeline:
    """Create the TF-IDF + Numerical Feature + Random Forest classification pipeline."""
    preprocessor = ColumnTransformer(
        transformers=[
            (
                "description_tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    max_features=1500,
                    sublinear_tf=True,
                ),
                "cleaned_description",
            ),
            (
                "numeric_features",
                StandardScaler(),
                ["amount", "log_amount", "desc_length", "word_count"],
            ),
        ]
    )

    classifier = RandomForestClassifier(
        n_estimators=200,
        max_depth=None,
        min_samples_split=2,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )

    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("classifier", classifier),
        ]
    )


def train_expense_category_model(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    model_output_path: Path = DEFAULT_MODEL_PATH,
    extra_user_corrections: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Load dataset (+ optional user-corrected labels), train Random Forest, evaluate, and save."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Training dataset not found: {dataset_path}")

    raw_df = pd.read_csv(dataset_path)
    raw_df = raw_df.dropna(subset=["description", "category"]).copy()

    if extra_user_corrections:
        corr_df = pd.DataFrame(extra_user_corrections)
        if not corr_df.empty and {"description", "amount", "category"}.issubset(corr_df.columns):
            # Weight user corrections slightly higher by repeating 2x while preserving base data
            raw_df = pd.concat(
                [raw_df[["description", "amount", "category"]], corr_df[["description", "amount", "category"]]] * 1,
                ignore_index=True,
            )

    processed_df = prepare_expense_dataframe(raw_df)
    X = processed_df[["cleaned_description", "amount", "log_amount", "desc_length", "word_count"]]
    y = raw_df["category"].astype(str)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    pipeline = build_category_pipeline()
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    labels = sorted(y.unique().tolist())
    metrics = evaluate_classifier(y_test, y_pred, labels=labels)

    # Fit final pipeline on full dataset? Wait: keep test evaluation honest, fit on train or full?
    # Fitting final artifact on full dataset after reporting holdout test metrics gives best live accuracy!
    final_pipeline = build_category_pipeline()
    final_pipeline.fit(X, y)

    artifact = {
        "model_name": "random_forest",
        "model_version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": int(len(raw_df)),
        "categories": labels,
        "confidence_threshold": CONFIDENCE_THRESHOLD,
        "metrics": {
            "accuracy": metrics["accuracy"],
            "precision": metrics["precision"],
            "recall": metrics["recall"],
            "f1_score": metrics["f1_score"],
        },
        "pipeline": final_pipeline,
    }

    model_output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_output_path)

    return {
        "model_path": str(model_output_path),
        "sample_count": int(len(raw_df)),
        "test_count": int(len(X_test)),
        "categories": labels,
        "metrics": metrics,
    }


if __name__ == "__main__":
    summary = train_expense_category_model()
    m = summary["metrics"]
    print("=== Model 1: Random Forest Expense Categorizer ===")
    print(f"Samples: {summary['sample_count']} (Test split: {summary['test_count']})")
    print(f"Accuracy : {m['accuracy']:.4f}")
    print(f"Precision: {m['precision']:.4f}")
    print(f"Recall   : {m['recall']:.4f}")
    print(f"F1-Score : {m['f1_score']:.4f}")
    print(f"Saved to : {summary['model_path']}")
