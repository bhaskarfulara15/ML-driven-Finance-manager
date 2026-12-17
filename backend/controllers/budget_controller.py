"""HTTP controllers for Budget CRUD and utilization alerts."""

from flask import g, request

from backend.services import budget_service
from backend.utils.responses import success_response
from backend.utils.validators import require_json_body


def list_budgets_controller():
    """Handle GET /api/budgets?month=YYYY-MM."""
    month = request.args.get("month") or request.args.get("budget_month") or None
    overview = budget_service.get_budgets_overview(g.current_user_id, budget_month=month)
    return success_response(data=overview, message="Budgets retrieved successfully.")


def create_budget_controller():
    """Handle POST /api/budgets."""
    payload = require_json_body(request.get_json(silent=True))
    budget = budget_service.create_budget_record(g.current_user_id, payload)
    return success_response(
        data={"budget": budget},
        message="Budget created successfully.",
        status_code=201,
    )


def get_budget_controller(budget_id: int):
    """Handle GET /api/budgets/<budget_id>."""
    budget = budget_service.get_single_budget(g.current_user_id, budget_id)
    return success_response(data={"budget": budget}, message="Budget retrieved successfully.")


def update_budget_controller(budget_id: int):
    """Handle PUT /api/budgets/<budget_id>."""
    payload = require_json_body(request.get_json(silent=True))
    budget = budget_service.update_budget_record(g.current_user_id, budget_id, payload)
    return success_response(data={"budget": budget}, message="Budget updated successfully.")


def delete_budget_controller(budget_id: int):
    """Handle DELETE /api/budgets/<budget_id>."""
    budget_service.delete_budget_record(g.current_user_id, budget_id)
    return success_response(data=None, message="Budget deleted successfully.")
