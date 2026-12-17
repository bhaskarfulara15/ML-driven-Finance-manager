"""Financial Analytics and Dashboard aggregation service."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

import pandas as pd

from backend.models import budget_model, expense_model, income_model, ml_model, user_model
from backend.services.expense_service import EXPENSE_CATEGORIES
from backend.services.recommendation_service import generate_personalized_recommendations
from backend.utils.validators import validate_choice, validate_iso_date, validate_month_string
from ml.prediction.expense_prediction import predict_next_month_expense
from ml.prediction.spending_analysis import analyze_user_spending_behavior


def _to_float(val: Decimal | float | int) -> float:
    return round(float(val), 2)


def get_dashboard_overview(user_id: int, month: str | None = None) -> dict[str, Any]:
    """Build complete dashboard summary cards, 6 charts, ML insights, and recommendations."""
    target_month = (
        validate_month_string(month, "Month")
        if month
        else date.today().strftime("%Y-%m")
    )

    prefs = user_model.get_user_preferences(user_id) or {}
    currency = prefs.get("currency_symbol", "₹")

    all_income = income_model.list_income(user_id)
    all_expenses = expense_model.list_expenses(user_id)
    budgets_all = budget_model.list_budgets_with_spending(user_id, budget_month=target_month)

    month_income_rows = [r for r in all_income if str(r["income_date"])[:7] == target_month]
    month_expense_rows = [r for r in all_expenses if str(r["expense_date"])[:7] == target_month]

    # Use current month totals if present, else fall back to overall or 0 cleanly while labeling clearly
    total_income_all = sum((Decimal(str(r["amount"])) for r in all_income), Decimal("0.00"))
    total_expense_all = sum((Decimal(str(r["amount"])) for r in all_expenses), Decimal("0.00"))

    month_income = sum((Decimal(str(r["amount"])) for r in month_income_rows), Decimal("0.00"))
    month_expense = sum((Decimal(str(r["amount"])) for r in month_expense_rows), Decimal("0.00"))

    current_savings = total_income_all - total_expense_all
    savings_pct = (
        float(((current_savings / total_income_all) * Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        if total_income_all > Decimal("0.00")
        else 0.0
    )

    # Remaining budget for target_month
    overall_budget_row = next(
        (b for b in budgets_all if b["category_name"] == "Overall"), None
    )
    if overall_budget_row:
        total_budget = Decimal(str(overall_budget_row["budget_amount"]))
        budget_spent = Decimal(str(overall_budget_row.get("amount_spent") or "0.00"))
    else:
        total_budget = sum((Decimal(str(b["budget_amount"])) for b in budgets_all), Decimal("0.00"))
        budget_spent = sum((Decimal(str(b.get("amount_spent") or "0.00")) for b in budgets_all), Decimal("0.00"))
    remaining_budget = total_budget - budget_spent

    # Category-wise distribution across all expenses (or current month if filtered)
    cat_totals: dict[str, Decimal] = {}
    for exp in all_expenses:
        cat = exp["category_name"]
        cat_totals[cat] = cat_totals.get(cat, Decimal("0.00")) + Decimal(str(exp["amount"]))

    highest_category = (
        max(cat_totals.items(), key=lambda kv: kv[1])[0] if cat_totals else "N/A"
    )
    highest_category_amount = (
        _to_float(cat_totals[highest_category]) if highest_category != "N/A" else 0.0
    )

    # Average daily spending across distinct active expense days
    distinct_days = {str(exp["expense_date"]) for exp in all_expenses}
    avg_daily_spending = (
        _to_float(total_expense_all / Decimal(len(distinct_days)))
        if distinct_days
        else 0.0
    )

    # Monthly series for charts (Income vs Expenses, Monthly Spending Trends, Monthly Savings Trends)
    months_set = sorted(
        {str(r["income_date"])[:7] for r in all_income}
        | {str(r["expense_date"])[:7] for r in all_expenses}
    )
    income_by_month: dict[str, float] = {m: 0.0 for m in months_set}
    expense_by_month: dict[str, float] = {m: 0.0 for m in months_set}

    for r in all_income:
        ym = str(r["income_date"])[:7]
        income_by_month[ym] = round(income_by_month.get(ym, 0.0) + float(r["amount"]), 2)
    for r in all_expenses:
        ym = str(r["expense_date"])[:7]
        expense_by_month[ym] = round(expense_by_month.get(ym, 0.0) + float(r["amount"]), 2)

    savings_by_month = [
        round(income_by_month[m] - expense_by_month[m], 2) for m in months_set
    ]

    # Budget utilization chart data
    budget_chart = [
        {
            "category": b["category_name"],
            "budget": _to_float(b["budget_amount"]),
            "spent": _to_float(b.get("amount_spent") or 0),
            "utilization_pct": round(
                (float(b.get("amount_spent") or 0) / float(b["budget_amount"])) * 100.0, 2
            )
            if float(b["budget_amount"]) > 0
            else 0.0,
        }
        for b in budgets_all
    ]

    # ML Insights (Model 2: Linear Regression + Model 3: K-Means + Model 1: auto-categorized count)
    prediction_result = predict_next_month_expense(all_expenses)
    avg_monthly_income = (
        float(total_income_all) / max(1, len({str(r["income_date"])[:7] for r in all_income}))
        if all_income
        else 0.0
    )
    try:
        cluster_result = analyze_user_spending_behavior(
            monthly_income=float(month_income) if month_income > 0 else avg_monthly_income,
            user_expenses=month_expense_rows if len(month_expense_rows) >= 3 else all_expenses,
        )
    except FileNotFoundError:
        cluster_result = {
            "has_sufficient_data": False,
            "spending_profile": None,
            "message": "K-Means model not trained yet.",
        }

    auto_categorized_count = sum(1 for e in all_expenses if e.get("is_auto_categorized"))
    corrected_count = sum(1 for e in all_expenses if e.get("is_manually_corrected"))

    # Persist latest ML predictions in MySQL if sufficient data exists
    if prediction_result.get("has_sufficient_data") and prediction_result.get("predicted_amount") is not None:
        ml_model.save_prediction(
            user_id=user_id,
            model_name="linear_regression",
            target_month=prediction_result["target_month"],
            predicted_amount=prediction_result["predicted_amount"],
            historical_months_count=prediction_result["historical_months_count"],
            is_estimate=True,
            details={"metrics": prediction_result.get("metrics")},
        )
    if cluster_result.get("has_sufficient_data") and cluster_result.get("cluster_id") is not None:
        ml_model.save_prediction(
            user_id=user_id,
            model_name="kmeans",
            target_month=target_month,
            cluster_id=cluster_result["cluster_id"],
            cluster_label=cluster_result["spending_profile"],
            historical_months_count=len(months_set),
            is_estimate=False,
            details={"user_features": cluster_result.get("user_features")},
        )

    rec_payload = generate_personalized_recommendations(
        user_id=user_id, reference_month=target_month, persist=True
    )

    recent_transactions = [
        {
            "id": e["expense_id"],
            "description": e["description"],
            "category": e["category_name"],
            "amount": _to_float(e["amount"]),
            "date": str(e["expense_date"]),
            "payment_method": e["payment_method"],
            "is_auto_categorized": bool(e.get("is_auto_categorized")),
            "prediction_confidence": float(e["prediction_confidence"])
            if e.get("prediction_confidence") is not None
            else None,
        }
        for e in all_expenses[:8]
    ]

    return {
        "currency_symbol": currency,
        "reference_month": target_month,
        "summary": {
            "total_income": _to_float(total_income_all),
            "total_expenses": _to_float(total_expense_all),
            "current_savings": _to_float(current_savings),
            "savings_percentage": savings_pct,
            "month_income": _to_float(month_income),
            "month_expenses": _to_float(month_expense),
            "total_budget": _to_float(total_budget),
            "remaining_budget": _to_float(remaining_budget),
            "total_transactions": len(all_income) + len(all_expenses),
            "income_count": len(all_income),
            "expense_count": len(all_expenses),
            "highest_spending_category": highest_category,
            "highest_spending_amount": highest_category_amount,
            "average_daily_spending": avg_daily_spending,
        },
        "ml_summary": {
            "next_month_prediction": prediction_result,
            "spending_profile": cluster_result,
            "auto_categorized_count": auto_categorized_count,
            "manually_corrected_count": corrected_count,
        },
        "recommendations": rec_payload["recommendations"][:6],
        "recent_transactions": recent_transactions,
        "charts": {
            "income_vs_expenses": {
                "labels": months_set,
                "income": [income_by_month[m] for m in months_set],
                "expenses": [expense_by_month[m] for m in months_set],
            },
            "category_distribution": {
                "labels": list(cat_totals.keys()),
                "values": [_to_float(v) for v in cat_totals.values()],
            },
            "monthly_spending_trends": {
                "labels": months_set,
                "values": [expense_by_month[m] for m in months_set],
            },
            "monthly_savings_trends": {
                "labels": months_set,
                "values": savings_by_month,
            },
            "budget_utilization": budget_chart,
            "expense_prediction": {
                "historical": prediction_result.get("historical_months", []),
                "predicted_month": prediction_result.get("target_month"),
                "predicted_amount": prediction_result.get("predicted_amount"),
                "has_sufficient_data": prediction_result.get("has_sufficient_data", False),
            },
        },
    }


def get_detailed_analytics(
    user_id: int, query_params: dict[str, Any]
) -> dict[str, Any]:
    """Compute filtered daily, weekly, monthly, yearly, category, and budget analytics."""
    start_date = (
        validate_iso_date(query_params["start_date"], "Start Date")
        if query_params.get("start_date")
        else None
    )
    end_date = (
        validate_iso_date(query_params["end_date"], "End Date")
        if query_params.get("end_date")
        else None
    )
    category = query_params.get("category") or None
    if category:
        category = validate_choice(category, EXPENSE_CATEGORIES, "Category")

    prefs = user_model.get_user_preferences(user_id) or {}
    currency = prefs.get("currency_symbol", "₹")

    expenses = expense_model.list_expenses(
        user_id=user_id,
        category_name=category,
        start_date=start_date,
        end_date=end_date,
    )
    incomes = income_model.list_income(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date,
    )
    budgets = budget_model.list_budgets_with_spending(user_id)

    exp_df = pd.DataFrame(expenses)
    inc_df = pd.DataFrame(incomes)

    if exp_df.empty:
        kpis = {
            "total_expenses": 0.0,
            "total_income": round(float(sum(float(i["amount"]) for i in incomes)), 2),
            "net_savings": round(float(sum(float(i["amount"]) for i in incomes)), 2),
            "transaction_count": 0,
            "average_transaction": 0.0,
            "highest_expense": None,
            "lowest_expense": None,
        }
        empty_series = {"labels": [], "values": []}
        return {
            "currency_symbol": currency,
            "kpis": kpis,
            "daily_analysis": empty_series,
            "weekly_analysis": empty_series,
            "monthly_analysis": empty_series,
            "yearly_analysis": empty_series,
            "category_expenditure": [],
            "income_vs_expenses": {"labels": [], "income": [], "expenses": [], "savings": []},
            "budget_performance": budgets,
        }

    exp_df["amount"] = pd.to_numeric(exp_df["amount"], errors="coerce").fillna(0.0)
    exp_df["date_dt"] = pd.to_datetime(exp_df["expense_date"])

    total_expenses = float(exp_df["amount"].sum())
    total_income = float(sum(float(i["amount"]) for i in incomes))

    max_row = exp_df.loc[exp_df["amount"].idxmax()]
    min_row = exp_df.loc[exp_df["amount"].idxmin()]

    kpis = {
        "total_expenses": round(total_expenses, 2),
        "total_income": round(total_income, 2),
        "net_savings": round(total_income - total_expenses, 2),
        "transaction_count": int(len(exp_df)),
        "average_transaction": round(float(exp_df["amount"].mean()), 2),
        "highest_expense": {
            "description": str(max_row["description"]),
            "category": str(max_row["category_name"]),
            "amount": round(float(max_row["amount"]), 2),
            "date": str(max_row["expense_date"]),
        },
        "lowest_expense": {
            "description": str(min_row["description"]),
            "category": str(min_row["category_name"]),
            "amount": round(float(min_row["amount"]), 2),
            "date": str(min_row["expense_date"]),
        },
    }

    # Daily, Weekly, Monthly, Yearly groupings via Pandas
    daily = exp_df.groupby(exp_df["date_dt"].dt.strftime("%Y-%m-%d"))["amount"].sum().sort_index()
    weekly = exp_df.groupby(exp_df["date_dt"].dt.to_period("W").astype(str))["amount"].sum().sort_index()
    monthly = exp_df.groupby(exp_df["date_dt"].dt.to_period("M").astype(str))["amount"].sum().sort_index()
    yearly = exp_df.groupby(exp_df["date_dt"].dt.strftime("%Y"))["amount"].sum().sort_index()

    # Category expenditure summary
    cat_df = (
        exp_df.groupby("category_name")["amount"]
        .agg(["sum", "count", "mean"])
        .reset_index()
        .sort_values("sum", ascending=False)
    )
    category_expenditure = [
        {
            "category": str(row["category_name"]),
            "total": round(float(row["sum"]), 2),
            "count": int(row["count"]),
            "average": round(float(row["mean"]), 2),
            "share_pct": round((float(row["sum"]) / total_expenses) * 100.0, 2)
            if total_expenses > 0
            else 0.0,
        }
        for _, row in cat_df.iterrows()
    ]

    # Monthly Income vs Expenses & Savings
    if not inc_df.empty:
        inc_df["amount"] = pd.to_numeric(inc_df["amount"], errors="coerce").fillna(0.0)
        inc_df["month"] = pd.to_datetime(inc_df["income_date"]).dt.to_period("M").astype(str)
        inc_monthly = inc_df.groupby("month")["amount"].sum().to_dict()
    else:
        inc_monthly = {}

    exp_monthly_dict = {str(k): round(float(v), 2) for k, v in monthly.items()}
    all_months = sorted(set(inc_monthly.keys()) | set(exp_monthly_dict.keys()))

    inc_series = [round(float(inc_monthly.get(m, 0.0)), 2) for m in all_months]
    exp_series = [round(float(exp_monthly_dict.get(m, 0.0)), 2) for m in all_months]
    sav_series = [round(inc_series[i] - exp_series[i], 2) for i in range(len(all_months))]

    budget_perf = [
        {
            "budget_month": b["budget_month"],
            "category_name": b["category_name"],
            "budget_amount": round(float(b["budget_amount"]), 2),
            "amount_spent": round(float(b.get("amount_spent") or 0.0), 2),
            "utilization_pct": round(
                (float(b.get("amount_spent") or 0.0) / float(b["budget_amount"])) * 100.0, 2
            )
            if float(b["budget_amount"]) > 0
            else 0.0,
        }
        for b in budgets
    ]

    return {
        "currency_symbol": currency,
        "kpis": kpis,
        "daily_analysis": {
            "labels": list(daily.index)[-30:],
            "values": [round(float(v), 2) for v in daily.values][-30:],
        },
        "weekly_analysis": {
            "labels": list(weekly.index)[-16:],
            "values": [round(float(v), 2) for v in weekly.values][-16:],
        },
        "monthly_analysis": {
            "labels": list(monthly.index),
            "values": [round(float(v), 2) for v in monthly.values],
        },
        "yearly_analysis": {
            "labels": list(yearly.index),
            "values": [round(float(v), 2) for v in yearly.values],
        },
        "category_expenditure": category_expenditure,
        "income_vs_expenses": {
            "labels": all_months,
            "income": inc_series,
            "expenses": exp_series,
            "savings": sav_series,
        },
        "budget_performance": budget_perf,
    }
