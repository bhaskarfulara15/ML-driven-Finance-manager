"""Database model helpers for monthly and category-wise budgets."""

from decimal import Decimal
from typing import Any

from backend.database.db import execute_query, fetch_all, fetch_one


def create_budget(
    user_id: int,
    category_id: int | None,
    category_name: str,
    budget_month: str,
    budget_amount: Decimal,
) -> int:
    """Insert a new monthly or category-wise budget and return its budget_id."""
    result = execute_query(
        """
        INSERT INTO budgets (user_id, category_id, category_name, budget_month, budget_amount)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (user_id, category_id, category_name, budget_month, budget_amount),
    )
    return int(result["lastrowid"])


def find_budget_by_id(budget_id: int, user_id: int) -> dict[str, Any] | None:
    """Fetch a single budget record owned by user_id."""
    return fetch_one(
        """
        SELECT budget_id, user_id, category_id, category_name, budget_month,
               budget_amount, alert_75_sent, alert_90_sent, alert_100_sent,
               created_at, updated_at
        FROM budgets
        WHERE budget_id = %s AND user_id = %s
        LIMIT 1
        """,
        (budget_id, user_id),
    )


def find_budget_by_month_category(
    user_id: int, budget_month: str, category_name: str
) -> dict[str, Any] | None:
    """Check if a budget already exists for (user_id, budget_month, category_name)."""
    return fetch_one(
        """
        SELECT budget_id, user_id, category_id, category_name, budget_month, budget_amount
        FROM budgets
        WHERE user_id = %s AND budget_month = %s AND category_name = %s
        LIMIT 1
        """,
        (user_id, budget_month, category_name),
    )


def list_budgets_with_spending(
    user_id: int, budget_month: str | None = None
) -> list[dict[str, Any]]:
    """Retrieve user budgets joined with actual monthly expenses from MySQL."""
    month_clause = "AND b.budget_month = %s" if budget_month else ""
    params: list[Any] = [user_id]
    if budget_month:
        params.append(budget_month)

    return fetch_all(
        f"""
        SELECT
            b.budget_id,
            b.user_id,
            b.category_id,
            b.category_name,
            b.budget_month,
            b.budget_amount,
            b.alert_75_sent,
            b.alert_90_sent,
            b.alert_100_sent,
            b.created_at,
            b.updated_at,
            COALESCE((
                SELECT SUM(e.amount)
                FROM expenses e
                WHERE e.user_id = b.user_id
                  AND DATE_FORMAT(e.expense_date, '%Y-%m') = b.budget_month
                  AND (b.category_name = 'Overall' OR e.category_name = b.category_name)
            ), 0.00) AS amount_spent
        FROM budgets b
        WHERE b.user_id = %s {month_clause}
        ORDER BY b.budget_month DESC,
                 CASE WHEN b.category_name = 'Overall' THEN 0 ELSE 1 END,
                 b.category_name ASC
        """,
        tuple(params),
    )


def update_budget(
    budget_id: int,
    user_id: int,
    budget_amount: Decimal,
    category_id: int | None = None,
    category_name: str | None = None,
    budget_month: str | None = None,
) -> int:
    """Update a budget's amount (and optionally category/month), resetting alert flags."""
    result = execute_query(
        """
        UPDATE budgets
        SET budget_amount = %s,
            category_id = COALESCE(%s, category_id),
            category_name = COALESCE(%s, category_name),
            budget_month = COALESCE(%s, budget_month),
            alert_75_sent = FALSE,
            alert_90_sent = FALSE,
            alert_100_sent = FALSE
        WHERE budget_id = %s AND user_id = %s
        """,
        (budget_amount, category_id, category_name, budget_month, budget_id, user_id),
    )
    return int(result["rowcount"])


def update_budget_alert_flags(
    budget_id: int,
    user_id: int,
    alert_75: bool,
    alert_90: bool,
    alert_100: bool,
) -> None:
    """Persist triggered budget utilization alert flags."""
    execute_query(
        """
        UPDATE budgets
        SET alert_75_sent = %s,
            alert_90_sent = %s,
            alert_100_sent = %s
        WHERE budget_id = %s AND user_id = %s
        """,
        (alert_75, alert_90, alert_100, budget_id, user_id),
    )


def delete_budget(budget_id: int, user_id: int) -> int:
    """Delete a budget record owned by user_id."""
    result = execute_query(
        "DELETE FROM budgets WHERE budget_id = %s AND user_id = %s",
        (budget_id, user_id),
    )
    return int(result["rowcount"])
