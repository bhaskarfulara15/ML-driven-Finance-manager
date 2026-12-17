"""Authentication, profile, password management, and preferences service."""

from decimal import Decimal
import re
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from backend.models import user_model
from backend.utils.responses import (
    AuthenticationError,
    ConflictError,
    NotFoundError,
    ValidationError,
)
from backend.utils.validators import (
    validate_choice,
    validate_email,
    validate_optional_string,
    validate_positive_decimal,
    validate_required_string,
)

PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")
ALLOWED_CURRENCIES = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}
ALLOWED_THEMES = ("light", "dark")


def validate_password_strength(password: Any, field_name: str = "Password") -> str:
    """Ensure passwords meet baseline security rules without exposing secrets."""
    if not isinstance(password, str) or len(password) < 8:
        raise ValidationError(f"{field_name} must be at least 8 characters long.")
    if len(password) > 128:
        raise ValidationError(f"{field_name} must not exceed 128 characters.")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValidationError(
            f"{field_name} must contain at least one letter and one number."
        )
    return password


def _validate_optional_phone(phone: Any) -> str | None:
    """Validate optional phone number format."""
    cleaned = validate_optional_string(phone, "Phone", max_length=20)
    if cleaned is not None and not PHONE_REGEX.match(cleaned):
        raise ValidationError("Phone number must contain 7 to 20 valid digits or symbols.")
    return cleaned


def _validate_bool(value: Any, field_name: str, default: bool) -> bool:
    """Validate a boolean flag cleanly."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("true", "1", "yes"):
            return True
        if lowered in ("false", "0", "no"):
            return False
    raise ValidationError(f"{field_name} must be a boolean value.")


def _sanitize_user(user: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of the user record without sensitive credential fields."""
    safe = dict(user)
    safe.pop("password_hash", None)
    return safe


def register_user(payload: dict[str, Any]) -> dict[str, Any]:
    """Register a new user account with securely hashed password and default preferences."""
    full_name = validate_required_string(
        payload.get("full_name"), "Full Name", min_length=2, max_length=120
    )
    email = validate_email(payload.get("email"))
    password = validate_password_strength(payload.get("password"), "Password")
    phone = _validate_optional_phone(payload.get("phone"))
    occupation = validate_optional_string(payload.get("occupation"), "Occupation", max_length=100)

    monthly_income_target = Decimal("0.00")
    if payload.get("monthly_income_target") not in (None, ""):
        monthly_income_target = validate_positive_decimal(
            payload.get("monthly_income_target"),
            field_name="Monthly Income Target",
            allow_zero=True,
        )

    existing = user_model.find_user_by_email(email)
    if existing is not None:
        raise ConflictError("An account with this email address already exists.")

    password_hash = generate_password_hash(password)
    user_id = user_model.create_user_with_preferences(
        full_name=full_name,
        email=email,
        password_hash=password_hash,
        phone=phone,
        occupation=occupation,
        monthly_income_target=monthly_income_target,
    )

    created_user = user_model.find_user_by_id(user_id)
    if created_user is None:
        raise NotFoundError("User account could not be retrieved after creation.")
    return _sanitize_user(created_user)


def authenticate_user(payload: dict[str, Any]) -> dict[str, Any]:
    """Authenticate user credentials and return sanitized user details."""
    email = validate_email(payload.get("email"))
    password = payload.get("password")
    if not isinstance(password, str) or not password:
        raise ValidationError("Password is required.")

    user = user_model.find_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        raise AuthenticationError("Invalid email address or password.")

    if not user.get("is_active", True):
        raise AuthenticationError("This account is inactive. Please contact support.")

    user_model.update_last_login(int(user["user_id"]))
    refreshed = user_model.find_user_by_id(int(user["user_id"])) or user
    return _sanitize_user(refreshed)


def get_user_profile(user_id: int) -> dict[str, Any]:
    """Fetch an authenticated user's profile and preferences."""
    user = user_model.find_user_by_id(user_id)
    if user is None:
        raise NotFoundError("User account not found.")

    preferences = user_model.get_user_preferences(user_id)
    return {
        "user": _sanitize_user(user),
        "preferences": preferences,
    }


def update_user_profile(user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Update profile fields for the currently authenticated user."""
    existing = user_model.find_user_by_id(user_id)
    if existing is None:
        raise NotFoundError("User account not found.")

    full_name = validate_required_string(
        payload.get("full_name", existing["full_name"]),
        "Full Name",
        min_length=2,
        max_length=120,
    )
    phone = (
        _validate_optional_phone(payload.get("phone"))
        if "phone" in payload
        else existing.get("phone")
    )
    occupation = (
        validate_optional_string(payload.get("occupation"), "Occupation", max_length=100)
        if "occupation" in payload
        else existing.get("occupation")
    )

    if "monthly_income_target" in payload and payload.get("monthly_income_target") not in (None, ""):
        monthly_income_target = validate_positive_decimal(
            payload.get("monthly_income_target"),
            field_name="Monthly Income Target",
            allow_zero=True,
        )
    else:
        monthly_income_target = Decimal(str(existing.get("monthly_income_target") or "0.00"))

    user_model.update_user_profile(
        user_id=user_id,
        full_name=full_name,
        phone=phone,
        occupation=occupation,
        monthly_income_target=monthly_income_target,
    )
    updated = user_model.find_user_by_id(user_id)
    return _sanitize_user(updated or existing)


def change_user_password(user_id: int, payload: dict[str, Any]) -> None:
    """Verify current password and securely update to a new hashed password."""
    current_password = payload.get("current_password")
    if not isinstance(current_password, str) or not current_password:
        raise ValidationError("Current password is required.")

    new_password = validate_password_strength(payload.get("new_password"), "New password")

    confirm_password = payload.get("confirm_password")
    if confirm_password is not None and confirm_password != new_password:
        raise ValidationError("New password and confirm password do not match.")

    if current_password == new_password:
        raise ValidationError("New password must be different from your current password.")

    user = user_model.find_user_by_id(user_id, include_password=True)
    if user is None:
        raise NotFoundError("User account not found.")

    if not check_password_hash(user["password_hash"], current_password):
        raise AuthenticationError("Current password is incorrect.")

    new_hash = generate_password_hash(new_password)
    user_model.update_password_hash(user_id, new_hash)


def get_preferences(user_id: int) -> dict[str, Any]:
    """Return user preferences, initializing defaults if missing."""
    prefs = user_model.get_user_preferences(user_id)
    if prefs is not None:
        return prefs

    user_model.upsert_user_preferences(
        user_id=user_id,
        currency_symbol="₹",
        currency_code="INR",
        monthly_savings_goal=Decimal("0.00"),
        budget_alert_75=True,
        budget_alert_90=True,
        budget_alert_100=True,
        auto_categorize_enabled=True,
        theme="light",
    )
    return user_model.get_user_preferences(user_id) or {}


def update_preferences(user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and save per-user settings and alert thresholds."""
    current = get_preferences(user_id)

    currency_code = validate_choice(
        payload.get("currency_code", current.get("currency_code", "INR")),
        ALLOWED_CURRENCIES.keys(),
        "Currency Code",
    )
    currency_symbol = ALLOWED_CURRENCIES[currency_code]

    if "monthly_savings_goal" in payload and payload.get("monthly_savings_goal") not in (None, ""):
        monthly_savings_goal = validate_positive_decimal(
            payload.get("monthly_savings_goal"),
            field_name="Monthly Savings Goal",
            allow_zero=True,
        )
    else:
        monthly_savings_goal = Decimal(str(current.get("monthly_savings_goal") or "0.00"))

    budget_alert_75 = _validate_bool(
        payload.get("budget_alert_75"), "75% Budget Alert", bool(current.get("budget_alert_75", True))
    )
    budget_alert_90 = _validate_bool(
        payload.get("budget_alert_90"), "90% Budget Alert", bool(current.get("budget_alert_90", True))
    )
    budget_alert_100 = _validate_bool(
        payload.get("budget_alert_100"), "100% Budget Alert", bool(current.get("budget_alert_100", True))
    )
    auto_categorize_enabled = _validate_bool(
        payload.get("auto_categorize_enabled"),
        "Auto Categorize Enabled",
        bool(current.get("auto_categorize_enabled", True)),
    )
    theme = validate_choice(
        payload.get("theme", current.get("theme", "light")),
        ALLOWED_THEMES,
        "Theme",
    )

    user_model.upsert_user_preferences(
        user_id=user_id,
        currency_symbol=currency_symbol,
        currency_code=currency_code,
        monthly_savings_goal=monthly_savings_goal,
        budget_alert_75=budget_alert_75,
        budget_alert_90=budget_alert_90,
        budget_alert_100=budget_alert_100,
        auto_categorize_enabled=auto_categorize_enabled,
        theme=theme,
    )
    return user_model.get_user_preferences(user_id) or {}
