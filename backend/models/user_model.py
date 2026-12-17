"""Database model helpers for users and user_preferences tables."""

from decimal import Decimal
from typing import Any

from backend.database.db import execute_query, fetch_one, get_connection


def find_user_by_email(email: str) -> dict[str, Any] | None:
    """Fetch a user record (including password_hash for verification) by email."""
    return fetch_one(
        """
        SELECT user_id, full_name, email, password_hash, phone, occupation,
               monthly_income_target, is_active, last_login_at, created_at, updated_at
        FROM users
        WHERE email = %s
        LIMIT 1
        """,
        (email,),
    )


def find_user_by_id(user_id: int, include_password: bool = False) -> dict[str, Any] | None:
    """Fetch a user record by user_id."""
    columns = (
        "user_id, full_name, email, password_hash, phone, occupation, "
        "monthly_income_target, is_active, last_login_at, created_at, updated_at"
        if include_password
        else "user_id, full_name, email, phone, occupation, "
        "monthly_income_target, is_active, last_login_at, created_at, updated_at"
    )
    return fetch_one(
        f"SELECT {columns} FROM users WHERE user_id = %s LIMIT 1",
        (user_id,),
    )


def create_user_with_preferences(
    full_name: str,
    email: str,
    password_hash: str,
    phone: str | None = None,
    occupation: str | None = None,
    monthly_income_target: Decimal = Decimal("0.00"),
) -> int:
    """Insert a new user and default user_preferences row atomically, returning user_id."""
    with get_connection() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO users (
                    full_name, email, password_hash, phone, occupation, monthly_income_target
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (full_name, email, password_hash, phone, occupation, monthly_income_target),
            )
            user_id = cursor.lastrowid

            cursor.execute(
                """
                INSERT INTO user_preferences (user_id)
                VALUES (%s)
                """,
                (user_id,),
            )
            return int(user_id)
        finally:
            cursor.close()


def update_last_login(user_id: int) -> None:
    """Record the user's latest login timestamp."""
    execute_query(
        "UPDATE users SET last_login_at = CURRENT_TIMESTAMP WHERE user_id = %s",
        (user_id,),
    )


def update_user_profile(
    user_id: int,
    full_name: str,
    phone: str | None,
    occupation: str | None,
    monthly_income_target: Decimal,
) -> int:
    """Update editable profile fields for an authenticated user."""
    result = execute_query(
        """
        UPDATE users
        SET full_name = %s,
            phone = %s,
            occupation = %s,
            monthly_income_target = %s
        WHERE user_id = %s
        """,
        (full_name, phone, occupation, monthly_income_target, user_id),
    )
    return result["rowcount"]


def update_password_hash(user_id: int, new_password_hash: str) -> int:
    """Update a user's hashed password."""
    result = execute_query(
        "UPDATE users SET password_hash = %s WHERE user_id = %s",
        (new_password_hash, user_id),
    )
    return result["rowcount"]


def get_user_preferences(user_id: int) -> dict[str, Any] | None:
    """Retrieve a user's preferences row."""
    return fetch_one(
        """
        SELECT preference_id, user_id, currency_symbol, currency_code,
               monthly_savings_goal, budget_alert_75, budget_alert_90,
               budget_alert_100, auto_categorize_enabled, theme,
               created_at, updated_at
        FROM user_preferences
        WHERE user_id = %s
        LIMIT 1
        """,
        (user_id,),
    )


def upsert_user_preferences(
    user_id: int,
    currency_symbol: str,
    currency_code: str,
    monthly_savings_goal: Decimal,
    budget_alert_75: bool,
    budget_alert_90: bool,
    budget_alert_100: bool,
    auto_categorize_enabled: bool,
    theme: str,
) -> None:
    """Insert or update a user's preferences."""
    execute_query(
        """
        INSERT INTO user_preferences (
            user_id, currency_symbol, currency_code, monthly_savings_goal,
            budget_alert_75, budget_alert_90, budget_alert_100,
            auto_categorize_enabled, theme
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            currency_symbol = VALUES(currency_symbol),
            currency_code = VALUES(currency_code),
            monthly_savings_goal = VALUES(monthly_savings_goal),
            budget_alert_75 = VALUES(budget_alert_75),
            budget_alert_90 = VALUES(budget_alert_90),
            budget_alert_100 = VALUES(budget_alert_100),
            auto_categorize_enabled = VALUES(auto_categorize_enabled),
            theme = VALUES(theme)
        """,
        (
            user_id,
            currency_symbol,
            currency_code,
            monthly_savings_goal,
            budget_alert_75,
            budget_alert_90,
            budget_alert_100,
            auto_categorize_enabled,
            theme,
        ),
    )
