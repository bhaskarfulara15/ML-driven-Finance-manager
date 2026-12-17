"""Input validation and sanitization utilities for REST API requests."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re
from typing import Any, Iterable

from backend.utils.responses import ValidationError

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
MONTH_REGEX = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def require_json_body(payload: Any) -> dict[str, Any]:
    """Ensure the parsed request body is a JSON object."""
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")
    return payload


def validate_required_string(
    value: Any,
    field_name: str,
    min_length: int = 1,
    max_length: int = 255,
) -> str:
    """Validate and strip a required non-empty string field."""
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be a text value.")
    cleaned = value.strip()
    if len(cleaned) < min_length:
        raise ValidationError(f"{field_name} must be at least {min_length} character(s).")
    if len(cleaned) > max_length:
        raise ValidationError(f"{field_name} must not exceed {max_length} characters.")
    return cleaned


def validate_optional_string(
    value: Any,
    field_name: str,
    max_length: int = 500,
) -> str | None:
    """Validate and strip an optional string field, returning None if empty."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be a text value.")
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise ValidationError(f"{field_name} must not exceed {max_length} characters.")
    return cleaned


def validate_email(value: Any) -> str:
    """Validate and normalize an email address."""
    email = validate_required_string(value, "Email", min_length=5, max_length=255).lower()
    if not EMAIL_REGEX.match(email):
        raise ValidationError("Please enter a valid email address.")
    return email


def validate_positive_decimal(
    value: Any,
    field_name: str = "Amount",
    allow_zero: bool = False,
    max_value: Decimal = Decimal("999999999.99"),
) -> Decimal:
    """Parse and validate a monetary Decimal value."""
    if value is None or value == "":
        raise ValidationError(f"{field_name} is required.")
    try:
        amount = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValidationError(f"{field_name} must be a valid numeric amount.")

    if allow_zero:
        if amount < Decimal("0.00"):
            raise ValidationError(f"{field_name} cannot be negative.")
    else:
        if amount <= Decimal("0.00"):
            raise ValidationError(f"{field_name} must be greater than zero.")

    if amount > max_value:
        raise ValidationError(f"{field_name} exceeds the maximum allowed limit.")
    return amount


def validate_iso_date(value: Any, field_name: str = "Date") -> date:
    """Parse and validate an ISO-8601 date string (YYYY-MM-DD)."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} is required in YYYY-MM-DD format.")
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(f"{field_name} must be a valid date in YYYY-MM-DD format.")


def validate_month_string(value: Any, field_name: str = "Month") -> str:
    """Validate a month identifier in YYYY-MM format."""
    if not isinstance(value, str) or not MONTH_REGEX.match(value.strip()):
        raise ValidationError(f"{field_name} must be in YYYY-MM format (e.g., 2026-12).")
    return value.strip()


def validate_choice(
    value: Any,
    allowed_choices: Iterable[str],
    field_name: str,
) -> str:
    """Validate that a string value belongs to an allowed set."""
    choices = list(allowed_choices)
    if not isinstance(value, str) or value.strip() not in choices:
        raise ValidationError(
            f"{field_name} must be one of: {', '.join(choices)}."
        )
    return value.strip()
