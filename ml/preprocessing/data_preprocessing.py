"""Data cleaning, feature engineering, and monthly aggregation using Pandas and NumPy."""

import re
from typing import Iterable

import numpy as np
import pandas as pd

KMEANS_FEATURE_COLUMNS = [
    "monthly_income",
    "monthly_expenses",
    "avg_transaction_amount",
    "food_expenditure",
    "shopping_expenditure",
    "entertainment_expenditure",
    "savings_amount",
    "savings_percentage",
    "transaction_frequency",
]


def clean_description(text: object) -> str:
    """Normalize transaction descriptions for TF-IDF vectorization."""
    if text is None or (isinstance(text, float) and np.isnan(text)):
        return ""
    cleaned = str(text).lower().strip()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def prepare_expense_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Clean expense rows and engineer text/numerical features for Random Forest."""
    if df.empty:
        return pd.DataFrame(
            columns=[
                "description",
                "cleaned_description",
                "amount",
                "log_amount",
                "desc_length",
                "word_count",
            ]
        )

    processed = df.copy()
    processed["description"] = processed["description"].fillna("").astype(str)
    processed["cleaned_description"] = processed["description"].apply(clean_description)
    processed["amount"] = pd.to_numeric(processed["amount"], errors="coerce").fillna(0.0)
    processed["amount"] = processed["amount"].clip(lower=0.0)
    processed["log_amount"] = np.log1p(processed["amount"])
    processed["desc_length"] = processed["cleaned_description"].str.len()
    processed["word_count"] = processed["cleaned_description"].apply(
        lambda val: len(val.split()) if val else 0
    )
    return processed


def aggregate_monthly_expenses(
    records: Iterable[dict] | pd.DataFrame,
    date_col: str = "expense_date",
    amount_col: str = "amount",
) -> pd.DataFrame:
    """Aggregate historical expenses chronologically by YYYY-MM using Pandas & NumPy."""
    df = records if isinstance(records, pd.DataFrame) else pd.DataFrame(list(records))
    if df.empty:
        return pd.DataFrame(
            columns=["month", "month_index", "total_expense", "transaction_count", "avg_amount"]
        )

    work = df.copy()
    work[date_col] = pd.to_datetime(work[date_col], errors="coerce")
    work[amount_col] = pd.to_numeric(work[amount_col], errors="coerce")
    work = work.dropna(subset=[date_col, amount_col])

    if work.empty:
        return pd.DataFrame(
            columns=["month", "month_index", "total_expense", "transaction_count", "avg_amount"]
        )

    work["month"] = work[date_col].dt.to_period("M").astype(str)
    grouped = (
        work.groupby("month", as_index=False)[amount_col]
        .agg(total_expense="sum", transaction_count="count", avg_amount="mean")
        .sort_values("month")
        .reset_index(drop=True)
    )
    grouped["month_index"] = np.arange(len(grouped), dtype=int)
    grouped["total_expense"] = grouped["total_expense"].round(2)
    grouped["avg_amount"] = grouped["avg_amount"].round(2)
    return grouped[["month", "month_index", "total_expense", "transaction_count", "avg_amount"]]


def prepare_clustering_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Handle missing values and ensure consistent numeric feature order for K-Means."""
    work = df.copy()
    for col in KMEANS_FEATURE_COLUMNS:
        if col not in work.columns:
            work[col] = 0.0
        work[col] = pd.to_numeric(work[col], errors="coerce")

    # Impute missing numeric entries with column medians (or 0 if all missing)
    for col in KMEANS_FEATURE_COLUMNS:
        median_val = work[col].median()
        fill_val = 0.0 if pd.isna(median_val) else float(median_val)
        work[col] = work[col].fillna(fill_val)

    return work[KMEANS_FEATURE_COLUMNS]


def build_user_behavior_feature_row(
    monthly_income: float,
    expenses: Iterable[dict],
) -> dict[str, float]:
    """Build a single 9-feature spending behavior vector from a user's MySQL records."""
    exp_df = pd.DataFrame(list(expenses))
    if exp_df.empty:
        return {col: 0.0 for col in KMEANS_FEATURE_COLUMNS}

    exp_df["amount"] = pd.to_numeric(exp_df["amount"], errors="coerce").fillna(0.0)
    category_col = "category_name" if "category_name" in exp_df.columns else "category"

    total_expenses = float(exp_df["amount"].sum())
    tx_count = int(len(exp_df))
    avg_tx = float(total_expenses / tx_count) if tx_count > 0 else 0.0

    def _cat_sum(cat_name: str) -> float:
        if category_col not in exp_df.columns:
            return 0.0
        return float(exp_df.loc[exp_df[category_col] == cat_name, "amount"].sum())

    food_exp = _cat_sum("Food")
    shop_exp = _cat_sum("Shopping")
    ent_exp = _cat_sum("Entertainment")

    income_val = float(monthly_income or 0.0)
    savings_amount = income_val - total_expenses
    savings_pct = (savings_amount / income_val) * 100.0 if income_val > 0 else 0.0

    return {
        "monthly_income": round(income_val, 2),
        "monthly_expenses": round(total_expenses, 2),
        "avg_transaction_amount": round(avg_tx, 2),
        "food_expenditure": round(food_exp, 2),
        "shopping_expenditure": round(shop_exp, 2),
        "entertainment_expenditure": round(ent_exp, 2),
        "savings_amount": round(savings_amount, 2),
        "savings_percentage": round(savings_pct, 2),
        "transaction_frequency": float(tx_count),
    }
