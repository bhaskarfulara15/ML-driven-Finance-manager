"""Inference module for Model 3: K-Means Spending Behavior Analysis."""

from pathlib import Path
import sys
from typing import Any, Iterable

import joblib
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.preprocessing.data_preprocessing import (
    KMEANS_FEATURE_COLUMNS,
    build_user_behavior_feature_row,
)

DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml" / "saved_models" / "spending_clusters_model.joblib"
MIN_TRANSACTIONS_REQUIRED = 3


def load_clustering_model(model_path: Path = DEFAULT_MODEL_PATH) -> dict[str, Any]:
    """Load the persisted K-Means model, StandardScaler, and cluster profile mapping."""
    if not model_path.exists():
        raise FileNotFoundError(
            f"Saved K-Means model not found at {model_path}. "
            "Run `python ml/training/train_spending_clusters.py` first."
        )
    return joblib.load(model_path)


def analyze_user_spending_behavior(
    monthly_income: float,
    user_expenses: Iterable[dict[str, Any]],
    model_path: Path = DEFAULT_MODEL_PATH,
) -> dict[str, Any]:
    """Assign a user's spending records to a trained K-Means profile and compare metrics."""
    expense_list = list(user_expenses)
    artifact = load_clustering_model(model_path)

    if len(expense_list) < MIN_TRANSACTIONS_REQUIRED:
        return {
            "has_sufficient_data": False,
            "transaction_count": len(expense_list),
            "min_transactions_required": MIN_TRANSACTIONS_REQUIRED,
            "cluster_id": None,
            "spending_profile": None,
            "description": None,
            "user_features": None,
            "cluster_averages": None,
            "all_clusters": list(artifact.get("cluster_profiles", {}).values()),
            "metrics": artifact.get("metrics", {}),
            "message": (
                f"Insufficient transaction data ({len(expense_list)} expense(s) found). "
                f"Record at least {MIN_TRANSACTIONS_REQUIRED} expenses to analyze your "
                "spending behavior profile."
            ),
        }

    feature_dict = build_user_behavior_feature_row(
        monthly_income=float(monthly_income or 0.0),
        expenses=expense_list,
    )
    feature_order = artifact.get("feature_columns", KMEANS_FEATURE_COLUMNS)
    vector = np.array([[feature_dict[col] for col in feature_order]], dtype=float)

    scaler = artifact["scaler"]
    kmeans = artifact["model"]
    scaled_vector = scaler.transform(vector)
    cluster_id = int(kmeans.predict(scaled_vector)[0])

    profiles = artifact.get("cluster_profiles", {})
    matched_profile = profiles.get(cluster_id) or profiles.get(str(cluster_id)) or {}

    return {
        "has_sufficient_data": True,
        "transaction_count": len(expense_list),
        "min_transactions_required": MIN_TRANSACTIONS_REQUIRED,
        "cluster_id": cluster_id,
        "spending_profile": matched_profile.get("profile_label", f"Cluster {cluster_id}"),
        "description": matched_profile.get("description", ""),
        "user_features": feature_dict,
        "cluster_averages": matched_profile.get("averages", {}),
        "all_clusters": list(profiles.values()),
        "metrics": artifact.get("metrics", {}),
        "message": (
            f"Your current spending behavior belongs to the "
            f"{matched_profile.get('profile_label', f'Cluster {cluster_id}')}."
        ),
    }
