"""Database model helpers for income records."""

from datetime import date
from decimal import Decimal
from typing import Any

from backend.database.db import execute_query, fetch_all, fetch_one


def get_category_id_by_name(name: str, category_type: str) -> int | None:
    """Look up category_id for a given category name and type."""
    row = fetch_one(
        """
        SELECT category_id
        FROM categories
        WHERE name = %s AND category_type = %s
        LIMIT 1
        """,
        (name, category_type),
    )
    return int(row["category_id"]) if row else None


def create_income(
    user_id: int,
    category_id: int | None,
    source: str,
    amount: Decimal,
    income_date: date,
    description: str | None,
) -> int:
    """Insert a new income record and return its income_id."""
    result = execute_query(
        """
        INSERT INTO income (user_id, category_id, source, amount, income_date, description)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (user_id, category_id, source, amount, income_date, description),
    )
    return int(result["lastrowid"])


def find_income_by_id(income_id: int, user_id: int) -> dict[str, Any] | None:
    """Fetch a single income record scoped to user_id."""
    return fetch_one(
        """
        SELECT income_id, user_id, category_id, source, amount, income_date,
               description, created_at, updated_at
        FROM income
        WHERE income_id = %s AND user_id = %s
        LIMIT 1
        """,
        (income_id, user_id),
    )


def list_income(
    user_id: int,
    search: str | None = None,
    source: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    min_amount: Decimal | None = None,
    max_amount: Decimal | None = None,
    sort_by: str = "income_date",
    sort_order: str = "DESC",
) -> list[dict[str, Any]]:
    """Query user income records with dynamic parameterized filters and sorting."""
    allowed_sort = {
        "income_date": "income_date",
        "amount": "amount",
        "source": "source",
        "created_at": "created_at",
    }
    order_col = allowed_sort.get(sort_by, "income_date")
    order_dir = "ASC" if sort_order.upper() == "ASC" else "DESC"

    clauses = ["user_id = %s"]
    params: list[Any] = [user_id]

    if search:
        clauses.append("(LOWER(COALESCE(description, '')) LIKE %s OR LOWER(source) LIKE %s)")
        like_term = f"%{search.lower()}%"
        params.extend([like_term, like_term])
    if source:
        clauses.append("source = %s")
        params.append(source)
    if start_date:
        clauses.append("income_date >= %s")
        params.append(start_date)
    if end_date:
        clauses.append("income_date <= %s")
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
        SELECT income_id, user_id, category_id, source, amount, income_date,
               description, created_at, updated_at
        FROM income
        WHERE {where_sql}
        ORDER BY {order_col} {order_dir}, income_id DESC
        """,
        tuple(params),
    )


def update_income(
    income_id: int,
    user_id: int,
    category_id: int | None,
    source: str,
    amount: Decimal,
    income_date: date,
    description: str | None,
) -> int:
    """Update an existing user income record."""
    result = execute_query(
        """
        UPDATE income
        SET category_id = %s,
            source = %s,
            amount = %s,
            income_date = %s,
            description = %s
        WHERE income_id = %s AND user_id = %s
        """,
        (category_id, source, amount, income_date, description, income_id, user_id),
    )
    return int(result["rowcount"])


def delete_income(income_id: int, user_id: int) -> int:
    """Delete an income record owned by user_id."""
    result = execute_query(
        "DELETE FROM income WHERE income_id = %s AND user_id = %s",
        (income_id, user_id),
    )
    return int(result["rowcount"])
