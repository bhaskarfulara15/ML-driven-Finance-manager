"""Blueprint definitions for Budget CRUD endpoints."""

from flask import Blueprint

from backend.controllers.budget_controller import (
    create_budget_controller,
    delete_budget_controller,
    get_budget_controller,
    list_budgets_controller,
    update_budget_controller,
)
from backend.utils.auth_middleware import login_required

budget_bp = Blueprint("budgets", __name__, url_prefix="/api/budgets")

budget_bp.add_url_rule("", view_func=login_required(list_budgets_controller), methods=["GET"])
budget_bp.add_url_rule("", view_func=login_required(create_budget_controller), methods=["POST"])
budget_bp.add_url_rule(
    "/<int:budget_id>", view_func=login_required(get_budget_controller), methods=["GET"]
)
budget_bp.add_url_rule(
    "/<int:budget_id>", view_func=login_required(update_budget_controller), methods=["PUT"]
)
budget_bp.add_url_rule(
    "/<int:budget_id>", view_func=login_required(delete_budget_controller), methods=["DELETE"]
)
