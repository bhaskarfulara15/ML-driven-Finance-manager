"""Train and persist Model 2: Linear Regression for Future Monthly Expense Prediction."""

from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.evaluation.evaluate_regression import evaluate_regressor
from ml.preprocessing.data_preprocessing import aggregate_monthly_expenses

DEFAULT_DATASET_PATH = PROJECT_ROOT / "ml" / "datasets" / "transactions.csv"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml" / "saved_models" / "expense_prediction_model.joblib"


def train_expense_prediction_model(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    model_output_path: Path = DEFAULT_MODEL_PATH,
) -> dict[str, Any]:
    """Aggregate monthly totals from sample dataset, train Linear Regression, evaluate, and save."""
    if not dataset_path.exists():
        raise FileNotFoundError(f"Training dataset not found: {dataset_path}")

    raw_df = pd.read_csv(dataset_path)
    monthly_df = aggregate_monthly_expenses(
        raw_df, date_col="transaction_date", amount_col="amount"
    )

    if len(monthly_df) < 3:
        raise ValueError("At least 3 months of data are required to train Linear Regression.")

    X = monthly_df[["month_index"]].values
    y = monthly_df["total_expense"].values

    # Chronological holdout for out-of-sample error + full-series trend fit R2
    split_idx = max(3, int(len(monthly_df) * 0.67))
    if split_idx >= len(monthly_df):
        split_idx = len(monthly_df) - 1

    eval_model = LinearRegression()
    eval_model.fit(X[:split_idx], y[:split_idx])
    y_test_pred = np.maximum(0.0, eval_model.predict(X[split_idx:]))
    holdout_metrics = evaluate_regressor(y[split_idx:], y_test_pred)

    # Fit final baseline model on all historical months
    final_model = LinearRegression()
    final_model.fit(X, y)
    full_metrics = evaluate_regressor(y, np.maximum(0.0, final_model.predict(X)))
    metrics = {
        "mae": holdout_metrics["mae"],
        "mse": holdout_metrics["mse"],
        "rmse": holdout_metrics["rmse"],
        "r2_score": full_metrics["r2_score"],
    }

    artifact = {
        "model_name": "linear_regression",
        "model_version": "1.0.0",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "sample_count": int(len(monthly_df)),
        "min_months_required": 3,
        "metrics": metrics,
        "baseline_slope": float(final_model.coef_[0]),
        "baseline_intercept": float(final_model.intercept_),
        "model": final_model,
    }

    model_output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_output_path)

    return {
        "model_path": str(model_output_path),
        "months_count": int(len(monthly_df)),
        "metrics": metrics,
        "slope": round(float(final_model.coef_[0]), 2),
        "intercept": round(float(final_model.intercept_), 2),
    }


if __name__ == "__main__":
    summary = train_expense_prediction_model()
    m = summary["metrics"]
    print("=== Model 2: Linear Regression Expense Predictor ===")
    print(f"Months aggregated: {summary['months_count']}")
    print(f"MAE : {m['mae']:.4f}")
    print(f"MSE : {m['mse']:.4f}")
    print(f"RMSE: {m['rmse']:.4f}")
    print(f"R2  : {m['r2_score']:.4f}")
    print(f"Saved to: {summary['model_path']}")
