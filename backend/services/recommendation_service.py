"""Pure Python rule-based Personalized Financial Recommendation Engine.

Generates dynamic recommendations strictly from MySQL user records and local
Scikit-learn outputs (Random Forest, Linear Regression, K-Means).
"""

from datetime import date
from decimal import Decimal
from typing import Any

from backend.models import budget_model, expense_model, income_model, ml_model, user_model
from backend.utils.responses import NotFoundError
from ml.prediction.expense_prediction import predict_next_month_expense
from ml.prediction.spending_analysis import analyze_user_spending_behavior


def _previous_month_str(month_str: str) -> str:
    """Return YYYY-MM immediately before month_str."""
    year, month = map(int, month_str.split("-"))
    if month == 1:
        return f"{year - 1}-12"
    return f"{year}-{month - 1:02d}"


def generate_personalized_recommendations(
    user_id: int,
    reference_month: str | None = None,
    persist: bool = True,
) -> dict[str, Any]:
    """Compute dynamic financial recommendations from user records and ML insights."""
    target_month = reference_month or date.today().strftime("%Y-%m")
    prev_month = _previous_month_str(target_month)

    prefs = user_model.get_user_preferences(user_id) or {}
    currency = prefs.get("currency_symbol", "₹")
    savings_goal = Decimal(str(prefs.get("monthly_savings_goal") or "0.00"))

    all_income = income_model.list_income(user_id)
    all_expenses = expense_model.list_expenses(user_id)
    budgets = budget_model.list_budgets_with_spending(user_id, budget_month=target_month)

    def _month_sum(rows: list[dict[str, Any]], date_key: str, ym: str) -> Decimal:
        total = Decimal("0.00")
        for row in rows:
            dt_str = str(row[date_key])[:7]
            if dt_str == ym:
                total += Decimal(str(row["amount"]))
        return total

    curr_income = _month_sum(all_income, "income_date", target_month)
    curr_expense = _month_sum(all_expenses, "expense_date", target_month)
    prev_income = _month_sum(all_income, "income_date", prev_month)
    prev_expense = _month_sum(all_expenses, "expense_date", prev_month)

    recommendations: list[dict[str, Any]] = []

    # 1. Budget utilization rules (75%, 90%, 100%)
    for b in budgets:
        b_amt = Decimal(str(b["budget_amount"]))
        spent = Decimal(str(b.get("amount_spent") or "0.00"))
        if b_amt <= Decimal("0.00"):
            continue
        pct = float((spent / b_amt) * Decimal("100"))
        label = "overall monthly" if b["category_name"] == "Overall" else b["category_name"]
        if pct >= 100.0:
            recommendations.append(
                {
                    "recommendation_type": "budget_alert",
                    "category_id": b.get("category_id"),
                    "title": f"{b['category_name']} Budget Exceeded",
                    "message": (
                        f"You have consumed {pct:.1f}% of your {label} budget "
                        f"({currency}{spent:,.2f} of {currency}{b_amt:,.2f})."
                    ),
                    "priority": "high",
                }
            )
        elif pct >= 90.0:
            recommendations.append(
                {
                    "recommendation_type": "budget_alert",
                    "category_id": b.get("category_id"),
                    "title": f"{b['category_name']} Budget Nearly Exhausted",
                    "message": f"You have consumed {pct:.1f}% of your {label} budget.",
                    "priority": "high",
                }
            )
        elif pct >= 75.0:
            recommendations.append(
                {
                    "recommendation_type": "budget_alert",
                    "category_id": b.get("category_id"),
                    "title": f"{b['category_name']} Budget Watch",
                    "message": f"You have utilized {pct:.1f}% of your {label} budget.",
                    "priority": "medium",
                }
            )

    # 2. Dominant category share rule
    month_expenses = [
        e for e in all_expenses if str(e["expense_date"])[:7] == target_month
    ]
    if month_expenses and curr_expense > Decimal("0.00"):
        cat_totals: dict[str, Decimal] = {}
        for exp in month_expenses:
            cat = exp["category_name"]
            cat_totals[cat] = cat_totals.get(cat, Decimal("0.00")) + Decimal(str(exp["amount"]))
        top_cat, top_val = max(cat_totals.items(), key=lambda kv: kv[1])
        share_pct = float((top_val / curr_expense) * Decimal("100"))
        if share_pct >= 25.0:
            recommendations.append(
                {
                    "recommendation_type": "category_dominance",
                    "title": f"High Share in {top_cat}",
                    "message": (
                        f"{top_cat} contributes {share_pct:.1f}% of your {target_month} "
                        f"expenditure ({currency}{top_val:,.2f})."
                    ),
                    "priority": "medium" if share_pct < 45.0 else "high",
                }
            )

    # 3. Linear Regression forecast recommendation
    forecast = predict_next_month_expense(all_expenses)
    if forecast.get("has_sufficient_data") and forecast.get("predicted_amount") is not None:
        pred_amt = float(forecast["predicted_amount"])
        recommendations.append(
            {
                "recommendation_type": "expense_forecast",
                "title": "Next Month Expense Forecast (Estimate)",
                "message": (
                    f"Your predicted expenses for {forecast['target_month']} are "
                    f"{currency}{pred_amt:,.2f} (estimate). Plan your budget accordingly."
                ),
                "priority": "medium",
            }
        )

    # 4. K-Means spending behavior profile recommendation
    curr_month_expenses = month_expenses if len(month_expenses) >= 3 else all_expenses
    ref_income = float(curr_income) if curr_income > 0 else float(
        sum((Decimal(str(i["amount"])) for i in all_income), Decimal("0.00"))
        / max(1, len({str(i["income_date"])[:7] for i in all_income}))
    )
    try:
        cluster_result = analyze_user_spending_behavior(ref_income, curr_month_expenses)
        if cluster_result.get("has_sufficient_data") and cluster_result.get("spending_profile"):
            profile = cluster_result["spending_profile"]
            recommendations.append(
                {
                    "recommendation_type": "spending_cluster",
                    "title": "Spending Behavior Profile",
                    "message": f"Your current spending profile belongs to the {profile}.",
                    "priority": "high" if "High" in profile else "low",
                }
            )
    except FileNotFoundError:
        pass

    # 5. Month-over-month savings rate & expense trend rules
    if prev_income > Decimal("0.00") and curr_income > Decimal("0.00"):
        curr_rate = float(((curr_income - curr_expense) / curr_income) * Decimal("100"))
        prev_rate = float(((prev_income - prev_expense) / prev_income) * Decimal("100"))
        if curr_rate < prev_rate - 3.0:
            recommendations.append(
                {
                    "recommendation_type": "savings_trend",
                    "title": "Savings Rate Declined",
                    "message": (
                        f"Your savings rate decreased from {prev_rate:.1f}% ({prev_month}) "
                        f"to {curr_rate:.1f}% ({target_month})."
                    ),
                    "priority": "high",
                }
            )
        elif curr_rate > prev_rate + 3.0:
            recommendations.append(
                {
                    "recommendation_type": "savings_trend",
                    "title": "Savings Rate Improved",
                    "message": (
                        f"Your savings rate improved from {prev_rate:.1f}% ({prev_month}) "
                        f"to {curr_rate:.1f}% ({target_month}). Keep it up!"
                    ),
                    "priority": "low",
                }
            )

    if prev_expense > Decimal("0.00") and curr_expense > Decimal("0.00"):
        change_pct = float(((curr_expense - prev_expense) / prev_expense) * Decimal("100"))
        if change_pct >= 10.0:
            recommendations.append(
                {
                    "recommendation_type": "expense_trend",
                    "title": "Monthly Expenses Increasing",
                    "message": (
                        f"Your monthly expenses increased by {change_pct:.1f}% compared with "
                        f"{prev_month} ({currency}{prev_expense:,.2f} -> {currency}{curr_expense:,.2f})."
                    ),
                    "priority": "medium",
                }
            )

    # 6. Monthly savings goal tracking
    if savings_goal > Decimal("0.00") and curr_income > Decimal("0.00"):
        curr_savings = curr_income - curr_expense
        if curr_savings < savings_goal:
            shortfall = savings_goal - curr_savings
            recommendations.append(
                {
                    "recommendation_type": "savings_goal",
                    "title": "Savings Goal Gap",
                    "message": (
                        f"Your {target_month} savings ({currency}{curr_savings:,.2f}) are "
                        f"{currency}{shortfall:,.2f} below your monthly goal of {currency}{savings_goal:,.2f}."
                    ),
                    "priority": "medium",
                }
            )

    # 7. Informative onboarding prompt if user has no records yet
    if not all_income and not all_expenses:
        recommendations.append(
            {
                "recommendation_type": "onboarding",
                "title": "Start Tracking Your Finances",
                "message": (
                    "Add your income and expense transactions to unlock personalized "
                    "budget alerts, Linear Regression forecasts, and K-Means spending insights."
                ),
                "priority": "low",
            }
        )

    if persist:
        ml_model.sync_recommendations(user_id, target_month, recommendations)
        stored = ml_model.list_recommendations(user_id)
        return {
            "reference_month": target_month,
            "recommendations": stored,
            "count": len(stored),
        }

    return {
        "reference_month": target_month,
        "recommendations": recommendations,
        "count": len(recommendations),
    }


def get_user_recommendations(user_id: int, refresh: bool = True) -> dict[str, Any]:
    """Fetch recommendations, refreshing dynamically when requested."""
    if refresh:
        return generate_personalized_recommendations(user_id, persist=True)
    stored = ml_model.list_recommendations(user_id)
    return {
        "reference_month": date.today().strftime("%Y-%m"),
        "recommendations": stored,
        "count": len(stored),
    }


def mark_recommendation_read(user_id: int, recommendation_id: int) -> None:
    """Mark a recommendation as read."""
    updated = ml_model.update_recommendation_state(recommendation_id, user_id, is_read=True)
    if updated == 0:
        raise NotFoundError("Recommendation not found.")


def dismiss_recommendation(user_id: int, recommendation_id: int) -> None:
    """Dismiss a recommendation so it no longer appears in the active list."""
    updated = ml_model.update_recommendation_state(
        recommendation_id, user_id, is_read=True, is_dismissed=True
    )
    if updated == 0:
        raise NotFoundError("Recommendation not found.")
