"""Database model helpers for expense records."""

from datetime import date
from decimal import Decimal
from typing import Any

from backend.database.db import execute_query, fetch_all, fetch_one


def create_expense(
    user_id: int,
    category_id: int | None,
    description: str,
    amount: Decimal,
    expense_date: date,
    category_name: str,
    payment_method: str,
    notes: str | None,
    predicted_category: str | None = None,
    prediction_confidence: Decimal | None = None,
    is_auto_categorized: bool = False,
    is_manually_corrected: bool = False,
) -> int:
    """Insert a new expense record and return its expense_id."""
    result = execute_query(
        """
        INSERT INTO expenses (
            user_id, category_id, description, amount, expense_date,
            category_name, payment_method, notes,
            predicted_category, prediction_confidence,
            is_auto_categorized, is_manually_corrected
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            category_id,
            description,
            amount,
            expense_date,
            category_name,
            payment_method,
            notes,
            predicted_category,
            prediction_confidence,
            is_auto_categorized,
            is_manually_corrected,
        ),
    )
    return int(result["lastrowid"])


def find_expense_by_id(expense_id: int, user_id: int) -> dict[str, Any] | None:
    """Fetch a single expense record scoped to user_id."""
    return fetch_one(
        """
        SELECT expense_id, user_id, category_id, description, amount, expense_date,
               category_name, payment_method, notes,
               predicted_category, prediction_confidence,
               is_auto_categorized, is_manually_corrected,
               created_at, updated_at
        FROM expenses
        WHERE expense_id = %s AND user_id = %s
        LIMIT 1
        """,
        (expense_id, user_id),
    )


def list_expenses(
    user_id: int,
    search: str | None = None,
    category_name: str | None = None,
    payment_method: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    sort_by: str = "expense_date",
    sort_order: str = "DESC",
) -> list[dict[str, Any]]:
    """Query user expense records with parameterized filters and sorting."""
    allowed_sort = {
        "expense_date": "expense_date",
        "amount": "amount",
        "category_name": "category_name",
        "description": "description",
        "created_at": "created_at",
    }
    order_col = allowed_sort.get(sort_by, "expense_date")
    order_dir = "ASC" if sort_order.upper() == "ASC" else "DESC"

    clauses = ["user_id = %s"]
    params: list[Any] = [user_id]

    if search:
        clauses.append("(LOWER(description) LIKE %s OR LOWER(COALESCE(notes, '')) LIKE %s)")
        like_term = f"%{search.lower()}%"
        params.extend([like_term, like_term])
    if category_name:
        clauses.append("category_name = %s")
        params.append(category_name)
    if payment_method:
        clauses.append("payment_method = %s")
        params.append(payment_method)
    if start_date:
        clauses.append("expense_date >= %s")
        params.append(start_date)
    if end_date:
        clauses.append("expense_date <= %s")
        params.append(end_date)
    if min_amount is not None:
        clauses.append("amount >= %s")
        params.append(min_amount)
    if max_amount is not None:
        clauses.append("amount <= %s")
        params.append(max_amount)

    where_sql = " AND ".join(clauses)
    return fetch_all(
        f"""
        SELECT expense_id, user_id, category_id, description, amount, expense_date,
               category_name, payment_method, notes,
               predicted_category, prediction_confidence,
               is_auto_categorized, is_manually_corrected,
               created_at, updated_at
        FROM expenses
        WHERE {where_sql}
        ORDER BY {order_col} {order_dir}, expense_id DESC
        """,
        tuple(params),
    )


def update_expense(
    expense_id: int,
    user_id: int,
    category_id: int | None,
    description: str,
    amount: Decimal,
    expense_date: date,
    category_name: str,
    payment_method: str,
    notes: str | None,
    predicted_category: str | None,
    prediction_confidence: Decimal | None,
    is_auto_categorized: bool,
    is_manually_corrected: bool,
) -> int:
    """Update an existing expense record owned by user_id."""
    result = execute_query(
        """
        UPDATE expenses
        SET category_id = %s,
            description = %s,
            amount = %s,
            expense_date = %s,
            category_name = %s,
            payment_method = %s,
            notes = %s,
            predicted_category = %s,
            prediction_confidence = %s,
            is_auto_categorized = %s,
            is_manually_corrected = %s
        WHERE expense_id = %s AND user_id = %s
        """,
        (
            category_id,
            description,
            amount,
            expense_date,
            category_name,
            payment_method,
            notes,
            predicted_category,
            prediction_confidence,
            is_auto_categorized,
            is_manually_corrected,
            expense_id,
            user_id,
        ),
    )
    return int(result["rowcount"])


def delete_expense(expense_id: int, user_id: int) -> int:
    """Delete an expense record owned by user_id."""
    result = execute_query(
        "DELETE FROM expenses WHERE expense_id = %s AND user_id = %s",
        (expense_id, user_id),
    )
    return int(result["rowcount"])
