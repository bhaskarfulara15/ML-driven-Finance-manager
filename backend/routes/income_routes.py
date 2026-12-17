"""Blueprint definitions for Income CRUD endpoints."""

from flask import Blueprint

from backend.controllers.income_controller import (
    create_income_controller,
    delete_income_controller,
    get_income_controller,
    list_income_controller,
    update_income_controller,
)
from backend.utils.auth_middleware import login_required

income_bp = Blueprint("income", __name__, url_prefix="/api/income")

income_bp.add_url_rule("", view_func=login_required(list_income_controller), methods=["GET"])
income_bp.add_url_rule("", view_func=login_required(create_income_controller), methods=["POST"])
income_bp.add_url_rule(
    "/<int:income_id>", view_func=login_required(get_income_controller), methods=["GET"]
)
income_bp.add_url_rule(
    "/<int:income_id>", view_func=login_required(update_income_controller), methods=["PUT"]
)
income_bp.add_url_rule(
    "/<int:income_id>", view_func=login_required(delete_income_controller), methods=["DELETE"]
)
