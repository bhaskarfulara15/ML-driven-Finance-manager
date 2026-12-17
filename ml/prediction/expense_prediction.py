"""Inference module for Model 2: Linear Regression Monthly Expense Prediction."""

from datetime import date
from pathlib import Path
import sys
from typing import Any, Iterable

import joblib
import numpy as np
from sklearn.linear_model import LinearRegression

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.evaluation.evaluate_regression import evaluate_regressor
from ml.preprocessing.data_preprocessing import aggregate_monthly_expenses

DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml" / "saved_models" / "expense_prediction_model.joblib"
MIN_MONTHS_REQUIRED = 3


def _next_month_str(latest_month: str) -> str:
    """Compute YYYY-MM for the month following latest_month."""
    year, month = map(int, latest_month.split("-"))
    if month == 12:
        return f"{year + 1}-01"
    return f"{year}-{month + 1:02d}"


def load_baseline_prediction_artifact(model_path: Path = DEFAULT_MODEL_PATH) -> dict[str, Any] | None:
    """Load baseline Linear Regression training metadata if present."""
    if not model_path.exists():
        return None
    return joblib.load(model_path)


def predict_next_month_expense(
    user_expenses: Iterable[dict[str, Any]],
    model_path: Path = DEFAULT_MODEL_PATH,
) -> dict[str, Any]:
    """Analyze a user's actual historical monthly expenses and forecast next month.

    Returns an informative message when fewer than 3 distinct months of history exist.
    Never generates random predictions or hardcoded amounts.
    """
    monthly_df = aggregate_monthly_expenses(
        user_expenses, date_col="expense_date", amount_col="amount"
    )
    baseline = load_baseline_prediction_artifact(model_path)

    historical_months = [
        {
            "month": str(row["month"]),
            "total_expense": round(float(row["total_expense"]), 2),
            "transaction_count": int(row["transaction_count"]),
        }
        for _, row in monthly_df.iterrows()
    ]

    months_count = len(monthly_df)
    if months_count < MIN_MONTHS_REQUIRED:
        target_month = (
            _next_month_str(historical_months[-1]["month"])
            if historical_months
            else date.today().strftime("%Y-%m")
        )
        return {
            "has_sufficient_data": False,
            "is_estimate": True,
            "historical_months_count": months_count,
            "min_months_required": MIN_MONTHS_REQUIRED,
            "target_month": target_month,
            "predicted_amount": None,
            "historical_months": historical_months,
            "actual_vs_predicted": [],
            "metrics": baseline.get("metrics") if baseline else None,
            "message": (
                f"Insufficient historical data ({months_count} month(s) found). "
                f"Add expenses across at least {MIN_MONTHS_REQUIRED} distinct months "
                "to generate a Linear Regression expense forecast."
            ),
        }

    X = monthly_df[["month_index"]].values
    y = monthly_df["total_expense"].values

    user_model = LinearRegression()
    user_model.fit(X, y)

    fitted_preds = np.maximum(0.0, user_model.predict(X))
    metrics = evaluate_regressor(y, fitted_preds)

    next_index = np.array([[months_count]], dtype=float)
    predicted_next = max(0.0, float(user_model.predict(next_index)[0]))
    predicted_next = round(predicted_next, 2)

    latest_month = str(monthly_df.iloc[-1]["month"])
    target_month = _next_month_str(latest_month)

    actual_vs_predicted = [
        {
            "month": str(monthly_df.iloc[i]["month"]),
            "actual_expense": round(float(y[i]), 2),
            "predicted_expense": round(float(fitted_preds[i]), 2),
        }
        for i in range(months_count)
    ]

    slope = round(float(user_model.coef_[0]), 2)
    trend_direction = "increasing" if slope > 50 else ("decreasing" if slope < -50 else "stable")

    return {
        "has_sufficient_data": True,
        "is_estimate": True,
        "historical_months_count": months_count,
        "min_months_required": MIN_MONTHS_REQUIRED,
        "target_month": target_month,
        "predicted_amount": predicted_next,
        "trend_slope": slope,
        "trend_direction": trend_direction,
        "historical_months": historical_months,
        "actual_vs_predicted": actual_vs_predicted,
        "metrics": metrics,
        "message": (
            f"Estimated {target_month} expense is ₹{predicted_next:,.2f} based on "
            f"{months_count} months of historical records (Linear Regression estimate)."
        ),
    }
