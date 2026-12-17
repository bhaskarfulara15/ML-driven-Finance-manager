"""Database model helpers for ML predictions, model metrics, and recommendations."""

import json
from typing import Any

from backend.database.db import execute_query, fetch_all, fetch_one


def save_prediction(
    user_id: int,
    model_name: str,
    target_month: str,
    predicted_amount: float | None = None,
    cluster_id: int | None = None,
    cluster_label: str | None = None,
    historical_months_count: int = 0,
    is_estimate: bool = True,
    details: dict[str, Any] | None = None,
) -> int:
    """Persist or refresh a prediction record for a user, model, and target_month."""
    existing = fetch_one(
        """
        SELECT prediction_id
        FROM predictions
        WHERE user_id = %s AND model_name = %s AND target_month = %s
        LIMIT 1
        """,
        (user_id, model_name, target_month),
    )
    details_str = json.dumps(details) if details is not None else None

    if existing:
        execute_query(
            """
            UPDATE predictions
            SET predicted_amount = %s,
                cluster_id = %s,
                cluster_label = %s,
                historical_months_count = %s,
                is_estimate = %s,
                details_json = %s
            WHERE prediction_id = %s
            """,
            (
                predicted_amount,
                cluster_id,
                cluster_label,
                historical_months_count,
                is_estimate,
                details_str,
                existing["prediction_id"],
            ),
        )
        return int(existing["prediction_id"])

    res = execute_query(
        """
        INSERT INTO predictions (
            user_id, model_name, target_month, predicted_amount,
            cluster_id, cluster_label, historical_months_count, is_estimate, details_json
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            model_name,
            target_month,
            predicted_amount,
            cluster_id,
            cluster_label,
            historical_months_count,
            is_estimate,
            details_str,
        ),
    )
    return int(res["lastrowid"])


def save_model_metrics(
    model_name: str,
    model_version: str = "1.0.0",
    user_id: int | None = None,
    sample_count: int = 0,
    accuracy: float | None = None,
    precision_score: float | None = None,
    recall_score: float | None = None,
    f1_score: float | None = None,
    mae: float | None = None,
    mse: float | None = None,
    rmse: float | None = None,
    r2_score: float | None = None,
    silhouette_score: float | None = None,
    inertia: float | None = None,
    extra_metrics: dict[str, Any] | None = None,
) -> int:
    """Record ML evaluation metrics into ml_model_metrics."""
    res = execute_query(
        """
        INSERT INTO ml_model_metrics (
            user_id, model_name, model_version,
            accuracy, precision_score, recall_score, f1_score,
            mae, mse, rmse, r2_score,
            silhouette_score, inertia, sample_count, extra_metrics
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            model_name,
            model_version,
            accuracy,
            precision_score,
            recall_score,
            f1_score,
            mae,
            mse,
            rmse,
            r2_score,
            silhouette_score,
            inertia,
            sample_count,
            json.dumps(extra_metrics) if extra_metrics is not None else None,
        ),
    )
    return int(res["lastrowid"])


def list_auto_and_corrected_expenses(user_id: int) -> list[dict[str, Any]]:
    """Fetch user expenses containing Random Forest categorization or manual correction metadata."""
    return fetch_all(
        """
        SELECT expense_id, description, amount, expense_date, category_name,
               predicted_category, prediction_confidence,
               is_auto_categorized, is_manually_corrected, updated_at
        FROM expenses
        WHERE user_id = %s
          AND (predicted_category IS NOT NULL OR is_auto_categorized = TRUE OR is_manually_corrected = TRUE)
        ORDER BY expense_date DESC, expense_id DESC
        LIMIT 50
        """,
        (user_id,),
    )


def list_all_corrected_expenses() -> list[dict[str, Any]]:
    """Fetch manually corrected expense labels across users for model retraining."""
    return fetch_all(
        """
        SELECT description, amount, category_name AS category
        FROM expenses
        WHERE is_manually_corrected = TRUE
        ORDER BY updated_at DESC
        """
    )


def sync_recommendations(
    user_id: int,
    reference_month: str,
    generated_items: list[dict[str, Any]],
) -> None:
    """Replace active (non-dismissed) recommendations for the reference month cleanly."""
    execute_query(
        """
        DELETE FROM recommendations
        WHERE user_id = %s AND reference_month = %s AND is_dismissed = FALSE
        """,
        (user_id, reference_month),
    )
    for item in generated_items:
        execute_query(
            """
            INSERT INTO recommendations (
                user_id, category_id, recommendation_type, title, message,
                priority, reference_month
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                item.get("category_id"),
                item["recommendation_type"],
                item["title"],
                item["message"],
                item.get("priority", "medium"),
                reference_month,
            ),
        )


def list_recommendations(user_id: int, include_dismissed: bool = False) -> list[dict[str, Any]]:
    """Fetch user recommendations ordered by priority and recency."""
    dismiss_clause = "" if include_dismissed else "AND is_dismissed = FALSE"
    return fetch_all(
        f"""
        SELECT recommendation_id, user_id, category_id, recommendation_type,
               title, message, priority, reference_month, is_read, is_dismissed,
               created_at, updated_at
        FROM recommendations
        WHERE user_id = %s {dismiss_clause}
        ORDER BY FIELD(priority, 'high', 'medium', 'low'), created_at DESC
        LIMIT 25
        """,
        (user_id,),
    )


def update_recommendation_state(
    recommendation_id: int,
    user_id: int,
    is_read: bool | None = None,
    is_dismissed: bool | None = None,
) -> int:
    """Mark a recommendation as read or dismissed."""
    clauses: list[str] = []
    params: list[Any] = []
    if is_read is not None:
        clauses.append("is_read = %s")
        params.append(is_read)
    if is_dismissed is not None:
        clauses.append("is_dismissed = %s")
        params.append(is_dismissed)
    if not clauses:
        return 0
    params.extend([recommendation_id, user_id])
    res = execute_query(
        f"UPDATE recommendations SET {', '.join(clauses)} WHERE recommendation_id = %s AND user_id = %s",
        tuple(params),
    )
    return int(res["rowcount"])
