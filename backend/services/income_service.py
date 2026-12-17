"""Business logic for Income CRUD, search, filtering, and sorting."""

from decimal import Decimal
from typing import Any

from backend.models import income_model
from backend.utils.responses import NotFoundError
from backend.utils.validators import (
    validate_choice,
    validate_iso_date,
    validate_optional_string,
    validate_positive_decimal,
)

INCOME_SOURCES = (
    "Salary",
    "Freelancing",
    "Business",
    "Scholarship",
    "Investments",
    "Other",
)


def add_income_record(user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and store a new income entry for user_id."""
    source = validate_choice(payload.get("source"), INCOME_SOURCES, "Income Source")
    amount = validate_positive_decimal(payload.get("amount"), "Amount")
    income_date = validate_iso_date(payload.get("income_date") or payload.get("date"), "Income Date")
    description = validate_optional_string(payload.get("description"), "Description", max_length=255)

    category_id = income_model.get_category_id_by_name(source, "income")
    income_id = income_model.create_income(
        user_id=user_id,
        category_id=category_id,
        source=source,
        amount=amount,
        income_date=income_date,
        description=description,
    )
    record = income_model.find_income_by_id(income_id, user_id)
    if record is None:
        raise NotFoundError("Created income record could not be retrieved.")
    return record


def get_income_list(user_id: int, query_params: dict[str, Any]) -> dict[str, Any]:
    """List and summarize user income records with optional search/filter/sort."""
    search = query_params.get("search") or None
    source = query_params.get("source") or None
    if source:
        source = validate_choice(source, INCOME_SOURCES, "Income Source")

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
    min_amount = (
        validate_positive_decimal(query_params["min_amount"], "Min Amount", allow_zero=True)
        if query_params.get("min_amount") not in (None, "")
        else None
    )
    max_amount = (
        validate_positive_decimal(query_params["max_amount"], "Max Amount", allow_zero=True)
        if query_params.get("max_amount") not in (None, "")
        else None
    )

    sort_by = query_params.get("sort_by", "income_date")
    sort_order = query_params.get("sort_order", "DESC")

    records = income_model.list_income(
        user_id=user_id,
        search=search,
        source=source,
        start_date=start_date,
        end_date=end_date,
        min_amount=min_amount,
        max_amount=max_amount,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    total_amount = sum((Decimal(str(r["amount"])) for r in records), Decimal("0.00"))
    return {
        "income": records,
        "count": len(records),
        "total_amount": total_amount,
    }


def get_single_income(user_id: int, income_id: int) -> dict[str, Any]:
    """Fetch a single income entry owned by user_id."""
    record = income_model.find_income_by_id(income_id, user_id)
    if record is None:
        raise NotFoundError("Income record not found.")
    return record


def update_income_record(
    user_id: int, income_id: int, payload: dict[str, Any]
) -> dict[str, Any]:
    """Update an existing income entry owned by user_id."""
    existing = get_single_income(user_id, income_id)

    source = validate_choice(
        payload.get("source", existing["source"]), INCOME_SOURCES, "Income Source"
    )
    amount = validate_positive_decimal(payload.get("amount", existing["amount"]), "Amount")
    income_date = validate_iso_date(
        payload.get("income_date") or payload.get("date") or existing["income_date"],
        "Income Date",
    )
    description = (
        validate_optional_string(payload.get("description"), "Description", max_length=255)
        if "description" in payload
        else existing.get("description")
    )

    category_id = income_model.get_category_id_by_name(source, "income")
    income_model.update_income(
        income_id=income_id,
        user_id=user_id,
        category_id=category_id,
        source=source,
        amount=amount,
        income_date=income_date,
        description=description,
    )
    return get_single_income(user_id, income_id)


def delete_income_record(user_id: int, income_id: int) -> None:
    """Delete an income entry owned by user_id."""
    deleted = income_model.delete_income(income_id, user_id)
    if deleted == 0:
        raise NotFoundError("Income record not found.")
