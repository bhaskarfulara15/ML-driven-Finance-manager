"""Train and persist Model 3: K-Means Clustering for Spending Behavior Analysis."""

from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.preprocessing.data_preprocessing import (
    KMEANS_FEATURE_COLUMNS,
    prepare_clustering_dataframe,
)

DEFAULT_PROFILES_PATH = PROJECT_ROOT / "ml" / "datasets" / "spending_profiles.csv"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml" / "saved_models" / "spending_clusters_model.joblib"


def _build_dynamic_cluster_profiles(
    raw_features_df: pd.DataFrame, cluster_labels: np.ndarray
) -> dict[int, dict[str, Any]]:
    """Assign human-readable spending profile labels dynamically from centroid statistics.

    Never hardcodes cluster 0 = low spending; instead ranks clusters by actual average
    monthly expenses and spending-to-income ratio.
    """
    enriched = raw_features_df.copy()
    enriched["cluster_id"] = cluster_labels

    stats_by_cluster: list[dict[str, Any]] = []
    for cid, group in enriched.groupby("cluster_id"):
        avg_income = float(group["monthly_income"].mean())
        avg_expenses = float(group["monthly_expenses"].mean())
        avg_savings = float(group["savings_amount"].mean())
        avg_savings_pct = float(group["savings_percentage"].mean())
        avg_food = float(group["food_expenditure"].mean())
        avg_shop = float(group["shopping_expenditure"].mean())
        avg_ent = float(group["entertainment_expenditure"].mean())
        avg_freq = float(group["transaction_frequency"].mean())
        spend_ratio = (avg_expenses / avg_income) if avg_income > 0 else avg_expenses

        stats_by_cluster.append(
            {
                "cluster_id": int(cid),
                "sample_count": int(len(group)),
                "spend_ratio": spend_ratio,
                "averages": {
                    "monthly_income": round(avg_income, 2),
                    "monthly_expenses": round(avg_expenses, 2),
                    "avg_transaction_amount": round(float(group["avg_transaction_amount"].mean()), 2),
                    "food_expenditure": round(avg_food, 2),
                    "shopping_expenditure": round(avg_shop, 2),
                    "entertainment_expenditure": round(avg_ent, 2),
                    "savings_amount": round(avg_savings, 2),
                    "savings_percentage": round(avg_savings_pct, 2),
                    "transaction_frequency": round(avg_freq, 1),
                },
            }
        )

    # Sort ascending by spending-to-income ratio (tie-break by average monthly expenses)
    stats_by_cluster.sort(key=lambda item: (item["spend_ratio"], item["averages"]["monthly_expenses"]))

    n_clusters = len(stats_by_cluster)
    if n_clusters == 3:
        profile_names = [
            ("Low Spending Profile", "Disciplined saver with controlled discretionary expenses."),
            ("Moderate Spending Profile", "Balanced spending behavior with steady monthly savings."),
            ("High Spending Profile", "Elevated expenditure relative to income; tighter budgeting advised."),
        ]
    else:
        profile_names = [
            (f"Spending Tier {idx + 1}", "Dynamically ranked spending behavior tier.")
            for idx in range(n_clusters)
        ]

    profiles: dict[int, dict[str, Any]] = {}
    for rank, item in enumerate(stats_by_cluster):
        label, description = profile_names[rank]
        profiles[item["cluster_id"]] = {
            "cluster_id": item["cluster_id"],
            "profile_label": label,
            "description": description,
            "rank": rank + 1,
            "sample_count": item["sample_count"],
            "averages": item["averages"],
        }
    return profiles


def train_spending_clusters_model(
    dataset_path: Path = DEFAULT_PROFILES_PATH,
    model_output_path: Path = DEFAULT_MODEL_PATH,
) -> dict[str, Any]:
    """Scale features, evaluate Elbow + Silhouette for k=2..6, train KMeans, and save."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Spending profiles dataset not found: {dataset_path}")

    raw_df = pd.read_csv(dataset_path)
    features_df = prepare_clustering_dataframe(raw_df)

    scaler = StandardScaler()
    scaled_X = scaler.fit_transform(features_df.values)

    elbow_results: list[dict[str, float | int]] = []
    best_k = 3
    best_silhouette = -1.0

    for k in range(2, 7):
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(scaled_X)
        sil = float(silhouette_score(scaled_X, labels))
        elbow_results.append(
            {
                "k": k,
                "inertia": round(float(km.inertia_), 4),
                "silhouette_score": round(sil, 4),
            }
        )
        # Prefer >= 3 clusters to distinguish Low, Moderate, and High spending profiles
        if k >= 3 and sil > best_silhouette:
            best_silhouette = sil
            best_k = k

    final_kmeans = KMeans(n_clusters=best_k, random_state=42, n_init=10)
    final_labels = final_kmeans.fit_predict(scaled_X)
    final_silhouette = float(silhouette_score(scaled_X, final_labels))
    cluster_profiles = _build_dynamic_cluster_profiles(features_df, final_labels)

    artifact = {
        "model_name": "kmeans",
        "model_version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": int(len(features_df)),
        "feature_columns": KMEANS_FEATURE_COLUMNS,
        "n_clusters": int(best_k),
        "metrics": {
            "silhouette_score": round(final_silhouette, 4),
            "inertia": round(float(final_kmeans.inertia_), 4),
            "elbow_evaluation": elbow_results,
        },
        "cluster_profiles": cluster_profiles,
        "scaler": scaler,
        "model": final_kmeans,
    }

    model_output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_output_path)

    return {
        "model_path": str(model_output_path),
        "sample_count": int(len(features_df)),
        "selected_k": int(best_k),
        "silhouette_score": round(final_silhouette, 4),
        "inertia": round(float(final_kmeans.inertia_), 4),
        "elbow_evaluation": elbow_results,
        "cluster_profiles": cluster_profiles,
    }


if __name__ == "__main__":
    summary = train_spending_clusters_model()
    print("=== Model 3: K-Means Spending Behavior Clustering ===")
    print(f"Samples: {summary['sample_count']} | Optimal k: {summary['selected_k']}")
    print(f"Silhouette Score: {summary['silhouette_score']:.4f} | Inertia: {summary['inertia']:.2f}")
    for cid, profile in summary["cluster_profiles"].items():
        avg = profile["averages"]
        print(
            f"  Cluster {cid} -> {profile['profile_label']} "
            f"(Avg Spend: {avg['monthly_expenses']}, Savings%: {avg['savings_percentage']}%)"
        )
    print(f"Saved to: {summary['model_path']}")
