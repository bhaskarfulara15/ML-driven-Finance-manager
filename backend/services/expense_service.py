"""Business logic for Expense CRUD, ML auto-categorization, search, filtering, and unified transactions."""

from decimal import Decimal
from typing import Any

from backend.models import expense_model, income_model
from backend.services.income_service import INCOME_SOURCES
from backend.utils.responses import NotFoundError
from backend.utils.validators import (
    validate_choice,
    validate_iso_date,
    validate_optional_string,
    validate_positive_decimal,
    validate_required_string,
)

EXPENSE_CATEGORIES = (
    "Food",
    "Transport",
    "Shopping",
    "Entertainment",
    "Bills",
    "Education",
    "Healthcare",
    "Rent",
    "Travel",
    "Other",
)

PAYMENT_METHODS = (
    "Cash",
    "UPI",
    "Debit Card",
    "Credit Card",
    "Net Banking",
    "Wallet",
    "Other",
)


def _predict_category_safe(description: str, amount: float) -> dict[str, Any] | None:
    """Invoke local Random Forest predictor if trained artifact is available."""
    try:
        from ml.prediction.category_prediction import predict_expense_category

        return predict_expense_category(description=description, amount=amount)
    except FileNotFoundError:
        return None
    except Exception:
        return None


def preview_category_prediction(description: str, amount: Decimal) -> dict[str, Any]:
    """Predict expense category before saving and indicate if manual review is recommended."""
    prediction = _predict_category_safe(description=description, amount=float(amount))
    if prediction is None:
        return {
            "model_available": False,
            "predicted_category": "Other",
            "confidence": 0.0,
            "low_confidence": True,
            "requires_manual_selection": True,
            "message": "Categorization model not trained yet. Please select category manually.",
        }
    return prediction


def add_expense_record(user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and save a new expense, integrating Random Forest prediction metadata."""
    description = validate_required_string(
        payload.get("description"), "Description", min_length=2, max_length=255
    )
    amount = validate_positive_decimal(payload.get("amount"), "Amount")
    expense_date = validate_iso_date(
        payload.get("expense_date") or payload.get("date"), "Expense Date"
    )
    payment_method = validate_choice(
        payload.get("payment_method", "UPI"), PAYMENT_METHODS, "Payment Method"
    )
    notes = validate_optional_string(payload.get("notes"), "Notes", max_length=1000)

    # Run or accept ML prediction metadata
    ml_result = _predict_category_safe(description=description, amount=float(amount))
    predicted_category = (
        payload.get("predicted_category")
        or (ml_result["predicted_category"] if ml_result else None)
    )
    if predicted_category and predicted_category not in EXPENSE_CATEGORIES:
        predicted_category = None

    raw_confidence = payload.get("prediction_confidence")
    if raw_confidence is None and ml_result is not None:
        raw_confidence = ml_result.get("confidence")

    prediction_confidence = (
        Decimal(str(round(float(raw_confidence), 4)))
        if raw_confidence is not None
        else None
    )

    requested_category = payload.get("category_name") or payload.get("category")
    if requested_category:
        category_name = validate_choice(
            requested_category, EXPENSE_CATEGORIES, "Expense Category"
        )
        is_auto_categorized = bool(
            predicted_category and category_name == predicted_category
        )
        is_manually_corrected = bool(
            predicted_category and category_name != predicted_category
        )
    elif predicted_category:
        category_name = predicted_category
        is_auto_categorized = True
        is_manually_corrected = False
    else:
        category_name = "Other"
        is_auto_categorized = False
        is_manually_corrected = False

    category_id = income_model.get_category_id_by_name(category_name, "expense")
    expense_id = expense_model.create_expense(
        user_id=user_id,
        category_id=category_id,
        description=description,
        amount=amount,
        expense_date=expense_date,
        category_name=category_name,
        payment_method=payment_method,
        notes=notes,
        predicted_category=predicted_category,
        prediction_confidence=prediction_confidence,
        is_auto_categorized=is_auto_categorized,
        is_manually_corrected=is_manually_corrected,
    )
    record = expense_model.find_expense_by_id(expense_id, user_id)
    if record is None:
        raise NotFoundError("Created expense record could not be retrieved.")
    return record


def get_expense_list(user_id: int, query_params: dict[str, Any]) -> dict[str, Any]:
    """List and summarize user expenses with search, filter, and sort support."""
    search = query_params.get("search") or None
    category_name = query_params.get("category") or query_params.get("category_name") or None
    if category_name:
        category_name = validate_choice(
            category_name, EXPENSE_CATEGORIES, "Expense Category"
        )

    payment_method = query_params.get("payment_method") or None
    if payment_method:
        payment_method = validate_choice(
            payment_method, PAYMENT_METHODS, "Payment Method"
        )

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

    sort_by = query_params.get("sort_by", "expense_date")
    sort_order = query_params.get("sort_order", "DESC")

    records = expense_model.list_expenses(
        user_id=user_id,
        search=search,
        category_name=category_name,
        payment_method=payment_method,
        start_date=start_date,
        end_date=end_date,
        min_amount=min_amount,
        max_amount=max_amount,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    total_amount = sum((Decimal(str(r["amount"])) for r in records), Decimal("0.00"))
    return {
        "expenses": records,
        "count": len(records),
        "total_amount": total_amount,
    }


def get_single_expense(user_id: int, expense_id: int) -> dict[str, Any]:
    """Fetch a single expense record owned by user_id."""
    record = expense_model.find_expense_by_id(expense_id, user_id)
    if record is None:
        raise NotFoundError("Expense record not found.")
    return record


def update_expense_record(
    user_id: int, expense_id: int, payload: dict[str, Any]
) -> dict[str, Any]:
    """Update an existing expense and preserve manual category correction flags."""
    existing = get_single_expense(user_id, expense_id)

    description = validate_required_string(
        payload.get("description", existing["description"]),
        "Description",
        min_length=2,
        max_length=255,
    )
    amount = validate_positive_decimal(payload.get("amount", existing["amount"]), "Amount")
    expense_date = validate_iso_date(
        payload.get("expense_date") or payload.get("date") or existing["expense_date"],
        "Expense Date",
    )
    category_name = validate_choice(
        payload.get("category_name") or payload.get("category") or existing["category_name"],
        EXPENSE_CATEGORIES,
        "Expense Category",
    )
    payment_method = validate_choice(
        payload.get("payment_method", existing["payment_method"]),
        PAYMENT_METHODS,
        "Payment Method",
    )
    notes = (
        validate_optional_string(payload.get("notes"), "Notes", max_length=1000)
        if "notes" in payload
        else existing.get("notes")
    )

    predicted_category = existing.get("predicted_category")
    prediction_confidence = existing.get("prediction_confidence")
    is_auto_categorized = bool(existing.get("is_auto_categorized", False))
    is_manually_corrected = bool(existing.get("is_manually_corrected", False))

    if predicted_category and category_name != predicted_category:
        is_manually_corrected = True
        is_auto_categorized = False
    elif predicted_category and category_name == predicted_category:
        is_manually_corrected = False

    category_id = income_model.get_category_id_by_name(category_name, "expense")
    expense_model.update_expense(
        expense_id=expense_id,
        user_id=user_id,
        category_id=category_id,
        description=description,
        amount=amount,
        expense_date=expense_date,
        category_name=category_name,
        payment_method=payment_method,
        notes=notes,
        predicted_category=predicted_category,
        prediction_confidence=prediction_confidence,
        is_auto_categorized=is_auto_categorized,
        is_manually_corrected=is_manually_corrected,
    )
    return get_single_expense(user_id, expense_id)


def delete_expense_record(user_id: int, expense_id: int) -> None:
    """Delete an expense record owned by user_id."""
    deleted = expense_model.delete_expense(expense_id, user_id)
    if deleted == 0:
        raise NotFoundError("Expense record not found.")


def get_unified_transactions(user_id: int, query_params: dict[str, Any]) -> dict[str, Any]:
    """Combine income and expense transactions into a unified, filterable ledger."""
    tx_type = (query_params.get("type") or "all").lower()
    search = query_params.get("search") or None
    category = query_params.get("category") or None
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

    items: list[dict[str, Any]] = []

    if tx_type in ("all", "income"):
        incomes = income_model.list_income(
            user_id=user_id,
            search=search,
            source=category if category in INCOME_SOURCES else None,
            start_date=start_date,
            end_date=end_date,
            min_amount=min_amount,
            max_amount=max_amount,
        )
        for row in incomes:
            items.append(
                {
                    "id": row["income_id"],
                    "type": "income",
                    "title": row["description"] or row["source"],
                    "category": row["source"],
                    "amount": row["amount"],
                    "date": row["income_date"],
                    "payment_method": "Bank / Transfer",
                    "notes": row["description"],
                    "is_auto_categorized": False,
                    "is_manually_corrected": False,
                }
            )

    if tx_type in ("all", "expense"):
        expenses = expense_model.list_expenses(
            user_id=user_id,
            search=search,
            category_name=category if category in EXPENSE_CATEGORIES else None,
            start_date=start_date,
            end_date=end_date,
            min_amount=min_amount,
            max_amount=max_amount,
        )
        for row in expenses:
            items.append(
                {
                    "id": row["expense_id"],
                    "type": "expense",
                    "title": row["description"],
                    "category": row["category_name"],
                    "amount": row["amount"],
                    "date": row["expense_date"],
                    "payment_method": row["payment_method"],
                    "notes": row["notes"],
                    "predicted_category": row.get("predicted_category"),
                    "prediction_confidence": row.get("prediction_confidence"),
                    "is_auto_categorized": bool(row.get("is_auto_categorized")),
                    "is_manually_corrected": bool(row.get("is_manually_corrected")),
                }
            )

    items.sort(key=lambda x: (str(x["date"]), int(x["id"])), reverse=True)
    total_income = sum(
        (Decimal(str(i["amount"])) for i in items if i["type"] == "income"),
        Decimal("0.00"),
    )
    total_expense = sum(
        (Decimal(str(i["amount"])) for i in items if i["type"] == "expense"),
        Decimal("0.00"),
    )
    return {
        "transactions": items,
        "count": len(items),
        "total_income": total_income,
        "total_expenses": total_expense,
    }
