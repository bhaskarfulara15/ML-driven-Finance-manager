"""ML Insights orchestration service connecting MySQL user records with the 3 core ML models."""

from datetime import date
from decimal import Decimal
from typing import Any

from backend.models import expense_model, income_model, ml_model, user_model
from ml.prediction.category_prediction import (
    load_category_model,
    predict_expense_category,
)
from ml.prediction.expense_prediction import predict_next_month_expense
from ml.prediction.spending_analysis import analyze_user_spending_behavior
from ml.training.train_expense_category import train_expense_category_model


def get_ml_insights_overview(user_id: int) -> dict[str, Any]:
    """Assemble all three ML sections for the dedicated ML Insights page."""
    prefs = user_model.get_user_preferences(user_id) or {}
    currency = prefs.get("currency_symbol", "₹")

    all_expenses = expense_model.list_expenses(user_id)
    all_income = income_model.list_income(user_id)

    # Section A: Random Forest Expense Categorization
    categorized_rows = ml_model.list_auto_and_corrected_expenses(user_id)
    try:
        rf_artifact = load_category_model()
        rf_metrics = rf_artifact.get("metrics", {})
        rf_ready = True
    except FileNotFoundError:
        rf_metrics = {}
        rf_ready = False

    auto_count = sum(1 for row in categorized_rows if row.get("is_auto_categorized"))
    corrected_count = sum(1 for row in categorized_rows if row.get("is_manually_corrected"))

    # Section B: Linear Regression Expense Prediction
    prediction_data = predict_next_month_expense(all_expenses)

    # Section C: K-Means Spending Behavior Analysis
    distinct_inc_months = {str(r["income_date"])[:7] for r in all_income}
    total_income = sum((Decimal(str(r["amount"])) for r in all_income), Decimal("0.00"))
    avg_monthly_income = (
        float(total_income) / max(1, len(distinct_inc_months)) if all_income else 0.0
    )

    current_ym = date.today().strftime("%Y-%m")
    current_month_expenses = [
        e for e in all_expenses if str(e["expense_date"])[:7] == current_ym
    ]
    current_month_income = sum(
        (float(r["amount"]) for r in all_income if str(r["income_date"])[:7] == current_ym),
        0.0,
    )

    try:
        clustering_data = analyze_user_spending_behavior(
            monthly_income=current_month_income if current_month_income > 0 else avg_monthly_income,
            user_expenses=current_month_expenses if len(current_month_expenses) >= 3 else all_expenses,
        )
    except FileNotFoundError:
        clustering_data = {
            "has_sufficient_data": False,
            "message": "K-Means clustering model is not trained yet.",
        }

    return {
        "currency_symbol": currency,
        "categorization": {
            "model_name": "Random Forest Classifier",
            "model_ready": rf_ready,
            "metrics": rf_metrics,
            "auto_categorized_count": auto_count,
            "manually_corrected_count": corrected_count,
            "transactions": categorized_rows,
        },
        "expense_prediction": {
            "model_name": "Linear Regression",
            **prediction_data,
        },
        "spending_behavior": {
            "model_name": "K-Means Clustering",
            **clustering_data,
        },
    }


def categorize_transaction(description: str, amount: float = 0.0) -> dict[str, Any]:
    """Run Random Forest classification on a transaction description and amount."""
    return predict_expense_category(description=description, amount=amount)


def retrain_categorizer_with_corrections() -> dict[str, Any]:
    """Retrain Random Forest using base dataset plus user-corrected labels from MySQL."""
    corrected_rows = ml_model.list_all_corrected_expenses()
    result = train_expense_category_model(extra_user_corrections=corrected_rows)
    metrics = result["metrics"]
    ml_model.save_model_metrics(
        model_name="random_forest",
        model_version="1.0.0-retrained",
        sample_count=result["sample_count"],
        accuracy=metrics["accuracy"],
        precision_score=metrics["precision"],
        recall_score=metrics["recall"],
        f1_score=metrics["f1_score"],
        extra_metrics={"user_corrections_included": len(corrected_rows)},
    )
    return {
        "sample_count": result["sample_count"],
        "user_corrections_included": len(corrected_rows),
        "metrics": {
            "accuracy": metrics["accuracy"],
            "precision": metrics["precision"],
            "recall": metrics["recall"],
            "f1_score": metrics["f1_score"],
        },
    }
