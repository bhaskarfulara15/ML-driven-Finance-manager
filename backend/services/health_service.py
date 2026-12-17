"""Service layer for API health, MySQL readiness, and category lookups."""

from typing import Any

from flask import current_app

from backend.database.db import check_connection, fetch_all


def get_system_health() -> dict[str, Any]:
    """Collect live backend, MySQL database, and saved ML artifact readiness."""
    db_ok, db_message = check_connection()
    models_dir = current_app.config["ML_MODELS_DIR"]

    expected_models = {
        "random_forest": "expense_category_model.joblib",
        "linear_regression": "expense_prediction_model.joblib",
        "kmeans": "spending_clusters_model.joblib",
    }
    ml_artifacts = {
        name: (models_dir / filename).exists()
        for name, filename in expected_models.items()
    }

    return {
        "service": "AI-Driven Personal Finance Manager API",
        "status": "healthy" if db_ok else "degraded",
        "database": {
            "connected": db_ok,
            "message": db_message,
        },
        "ml_models_ready": ml_artifacts,
    }


def list_categories(category_type: str | None = None) -> list[dict[str, Any]]:
    """Retrieve supported categories from the MySQL categories table."""
    if category_type in ("expense", "income"):
        return fetch_all(
            """
            SELECT category_id, name, category_type, description, icon, color_hex
            FROM categories
            WHERE category_type = %s
            ORDER BY category_id ASC
            """,
            (category_type,),
        )

    return fetch_all(
        """
        SELECT category_id, name, category_type, description, icon, color_hex
        FROM categories
        ORDER BY category_type ASC, category_id ASC
        """
    )
