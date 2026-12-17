"""HTTP controllers for Expense CRUD, category prediction preview, and unified transactions."""

from decimal import Decimal

from flask import g, request

from backend.services import expense_service
from backend.utils.responses import success_response
from backend.utils.validators import (
    require_json_body,
    validate_positive_decimal,
    validate_required_string,
)


def list_expenses_controller():
    """Handle GET /api/expenses."""
    result = expense_service.get_expense_list(g.current_user_id, request.args.to_dict())
    return success_response(data=result, message="Expenses retrieved successfully.")


def create_expense_controller():
    """Handle POST /api/expenses."""
    payload = require_json_body(request.get_json(silent=True))
    record = expense_service.add_expense_record(g.current_user_id, payload)
    return success_response(
        data={"expense": record},
        message="Expense added successfully.",
        status_code=201,
    )


def get_expense_controller(expense_id: int):
    """Handle GET /api/expenses/<expense_id>."""
    record = expense_service.get_single_expense(g.current_user_id, expense_id)
    return success_response(data={"expense": record}, message="Expense retrieved successfully.")


def update_expense_controller(expense_id: int):
    """Handle PUT /api/expenses/<expense_id>."""
    payload = require_json_body(request.get_json(silent=True))
    record = expense_service.update_expense_record(g.current_user_id, expense_id, payload)
    return success_response(data={"expense": record}, message="Expense updated successfully.")


def delete_expense_controller(expense_id: int):
    """Handle DELETE /api/expenses/<expense_id>."""
    expense_service.delete_expense_record(g.current_user_id, expense_id)
    return success_response(data=None, message="Expense deleted successfully.")


def predict_expense_category_controller():
    """Handle POST /api/expenses/predict-category."""
    payload = require_json_body(request.get_json(silent=True))
    description = validate_required_string(
        payload.get("description"), "Description", min_length=2, max_length=255
    )
    amount = (
        validate_positive_decimal(payload.get("amount"), "Amount", allow_zero=True)
        if payload.get("amount") not in (None, "")
        else Decimal("0.00")
    )
    prediction = expense_service.preview_category_prediction(description, amount)
    return success_response(
        data=prediction,
        message="Category prediction generated.",
    )


def list_transactions_controller():
    """Handle GET /api/transactions (combined income & expense history)."""
    result = expense_service.get_unified_transactions(
        g.current_user_id, request.args.to_dict()
    )
    return success_response(data=result, message="Transactions retrieved successfully.")
