"""HTTP controllers for Income CRUD endpoints."""

from flask import g, request

from backend.services import income_service
from backend.utils.responses import success_response
from backend.utils.validators import require_json_body


def list_income_controller():
    """Handle GET /api/income."""
    result = income_service.get_income_list(g.current_user_id, request.args.to_dict())
    return success_response(data=result, message="Income records retrieved successfully.")


def create_income_controller():
    """Handle POST /api/income."""
    payload = require_json_body(request.get_json(silent=True))
    record = income_service.add_income_record(g.current_user_id, payload)
    return success_response(
        data={"income": record},
        message="Income added successfully.",
        status_code=201,
    )


def get_income_controller(income_id: int):
    """Handle GET /api/income/<income_id>."""
    record = income_service.get_single_income(g.current_user_id, income_id)
    return success_response(data={"income": record}, message="Income retrieved successfully.")


def update_income_controller(income_id: int):
    """Handle PUT /api/income/<income_id>."""
    payload = require_json_body(request.get_json(silent=True))
    record = income_service.update_income_record(g.current_user_id, income_id, payload)
    return success_response(data={"income": record}, message="Income updated successfully.")


def delete_income_controller(income_id: int):
    """Handle DELETE /api/income/<income_id>."""
    income_service.delete_income_record(g.current_user_id, income_id)
    return success_response(data=None, message="Income deleted successfully.")
