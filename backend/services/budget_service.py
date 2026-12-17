"""Business logic for monthly and category-wise budget tracking and threshold alerts."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from backend.models import budget_model, income_model
from backend.services.expense_service import EXPENSE_CATEGORIES
from backend.utils.responses import ConflictError, NotFoundError
from backend.utils.validators import (
    validate_choice,
    validate_month_string,
    validate_positive_decimal,
)

BUDGET_CATEGORIES = ("Overall",) + EXPENSE_CATEGORIES


def _enrich_budget_row(row: dict[str, Any]) -> dict[str, Any]:
    """Compute remaining amount, percentage utilized, and 75%/90%/100% alert status."""
    budget_amount = Decimal(str(row["budget_amount"]))
    amount_spent = Decimal(str(row.get("amount_spent") or "0.00"))
    remaining = budget_amount - amount_spent

    if budget_amount > Decimal("0.00"):
        pct = ((amount_spent / budget_amount) * Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        pct = Decimal("0.00")

    alert_level = "normal"
    alert_message = None
    label = "Monthly Overall" if row["category_name"] == "Overall" else row["category_name"]

    if pct >= Decimal("100"):
        alert_level = "100"
        alert_message = (
            f"Budget limit reached: {label} budget for {row['budget_month']} "
            f"is at {pct}% utilization."
        )
    elif pct >= Decimal("90"):
        alert_level = "90"
        alert_message = (
            f"Critical budget alert: You have consumed {pct}% of your "
            f"{label} budget for {row['budget_month']}."
        )
    elif pct >= Decimal("75"):
        alert_level = "75"
        alert_message = (
            f"Budget warning: You have used {pct}% of your "
            f"{label} budget for {row['budget_month']}."
        )

    enriched = dict(row)
    enriched["budget_amount"] = budget_amount
    enriched["amount_spent"] = amount_spent
    enriched["remaining_amount"] = remaining
    enriched["percentage_utilized"] = float(pct)
    enriched["alert_level"] = alert_level
    enriched["alert_message"] = alert_message
    enriched["is_exceeded"] = amount_spent > budget_amount
    return enriched


def create_budget_record(user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Create a monthly overall or category-wise budget."""
    raw_cat = payload.get("category_name") or payload.get("category") or "Overall"
    category_name = validate_choice(raw_cat, BUDGET_CATEGORIES, "Budget Category")
    budget_month = validate_month_string(
        payload.get("budget_month") or date.today().strftime("%Y-%m"),
        "Budget Month",
    )
    budget_amount = validate_positive_decimal(
        payload.get("budget_amount") or payload.get("amount"),
        "Budget Amount",
    )

    existing = budget_model.find_budget_by_month_category(
        user_id, budget_month, category_name
    )
    if existing is not None:
        raise ConflictError(
            f"A {category_name} budget already exists for {budget_month}. Edit it instead."
        )

    category_id = (
        None
        if category_name == "Overall"
        else income_model.get_category_id_by_name(category_name, "expense")
    )
    budget_id = budget_model.create_budget(
        user_id=user_id,
        category_id=category_id,
        category_name=category_name,
        budget_month=budget_month,
        budget_amount=budget_amount,
    )
    return get_single_budget(user_id, budget_id)


def get_budgets_overview(
    user_id: int, budget_month: str | None = None
) -> dict[str, Any]:
    """List user budgets with utilization metrics and 75%/90%/100% alert notifications."""
    if budget_month:
        budget_month = validate_month_string(budget_month, "Budget Month")

    rows = budget_model.list_budgets_with_spending(user_id, budget_month=budget_month)
    enriched_budgets = [_enrich_budget_row(row) for row in rows]

    # Sync alert flags for budgets crossing thresholds
    alerts: list[dict[str, Any]] = []
    for item in enriched_budgets:
        pct = item["percentage_utilized"]
        if pct >= 75:
            flag_75 = bool(item.get("alert_75_sent")) or pct >= 75
            flag_90 = bool(item.get("alert_90_sent")) or pct >= 90
            flag_100 = bool(item.get("alert_100_sent")) or pct >= 100
            if (
                flag_75 != bool(item.get("alert_75_sent"))
                or flag_90 != bool(item.get("alert_90_sent"))
                or flag_100 != bool(item.get("alert_100_sent"))
            ):
                budget_model.update_budget_alert_flags(
                    item["budget_id"], user_id, flag_75, flag_90, flag_100
                )
            alerts.append(
                {
                    "budget_id": item["budget_id"],
                    "category_name": item["category_name"],
                    "budget_month": item["budget_month"],
                    "alert_level": item["alert_level"],
                    "percentage_utilized": pct,
                    "message": item["alert_message"],
                }
            )

    # Calculate overall summary for the target month (or latest budgets)
    overall_rows = [b for b in enriched_budgets if b["category_name"] == "Overall"]
    if overall_rows:
        total_budget = sum(
            (Decimal(str(b["budget_amount"])) for b in overall_rows), Decimal("0.00")
        )
        total_spent = sum(
            (Decimal(str(b["amount_spent"])) for b in overall_rows), Decimal("0.00")
        )
    else:
        total_budget = sum(
            (Decimal(str(b["budget_amount"])) for b in enriched_budgets), Decimal("0.00")
        )
        total_spent = sum(
            (Decimal(str(b["amount_spent"])) for b in enriched_budgets), Decimal("0.00")
        )

    total_remaining = total_budget - total_spent
    overall_pct = (
        float(((total_spent / total_budget) * Decimal("100")).quantize(Decimal("0.01")))
        if total_budget > Decimal("0.00")
        else 0.0
    )

    return {
        "budgets": enriched_budgets,
        "alerts": alerts,
        "summary": {
            "count": len(enriched_budgets),
            "total_budget": total_budget,
            "total_spent": total_spent,
            "remaining_budget": total_remaining,
            "overall_utilization_pct": overall_pct,
        },
    }


def get_single_budget(user_id: int, budget_id: int) -> dict[str, Any]:
    """Fetch a single budget with live spending utilization."""
    row = budget_model.find_budget_by_id(budget_id, user_id)
    if row is None:
        raise NotFoundError("Budget not found.")

    rows = budget_model.list_budgets_with_spending(user_id, budget_month=row["budget_month"])
    for item in rows:
        if int(item["budget_id"]) == int(budget_id):
            return _enrich_budget_row(item)
    return _enrich_budget_row(row)


def update_budget_record(
    user_id: int, budget_id: int, payload: dict[str, Any]
) -> dict[str, Any]:
    """Update an existing budget's amount, category, or month."""
    existing = budget_model.find_budget_by_id(budget_id, user_id)
    if existing is None:
        raise NotFoundError("Budget not found.")

    category_name = validate_choice(
        payload.get("category_name") or payload.get("category") or existing["category_name"],
        BUDGET_CATEGORIES,
        "Budget Category",
    )
    budget_month = validate_month_string(
        payload.get("budget_month") or existing["budget_month"], "Budget Month"
    )
    budget_amount = validate_positive_decimal(
        payload.get("budget_amount") or payload.get("amount") or existing["budget_amount"],
        "Budget Amount",
    )

    conflict = budget_model.find_budget_by_month_category(
        user_id, budget_month, category_name
    )
    if conflict is not None and int(conflict["budget_id"]) != int(budget_id):
        raise ConflictError(
            f"Another {category_name} budget already exists for {budget_month}."
        )

    category_id = (
        None
        if category_name == "Overall"
        else income_model.get_category_id_by_name(category_name, "expense")
    )
    budget_model.update_budget(
        budget_id=budget_id,
        user_id=user_id,
        budget_amount=budget_amount,
        category_id=category_id,
        category_name=category_name,
        budget_month=budget_month,
    )
    return get_single_budget(user_id, budget_id)


def delete_budget_record(user_id: int, budget_id: int) -> None:
    """Delete a budget owned by user_id."""
    deleted = budget_model.delete_budget(budget_id, user_id)
    if deleted == 0:
        raise NotFoundError("Budget not found.")
