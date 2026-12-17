"""Blueprint definitions for Expense CRUD, category prediction, and unified transactions."""

from flask import Blueprint

from backend.controllers.expense_controller import (
    create_expense_controller,
    delete_expense_controller,
    get_expense_controller,
    list_expenses_controller,
    list_transactions_controller,
    predict_expense_category_controller,
    update_expense_controller,
)
from backend.utils.auth_middleware import login_required

expense_bp = Blueprint("expenses", __name__, url_prefix="/api")

expense_bp.add_url_rule(
    "/expenses", view_func=login_required(list_expenses_controller), methods=["GET"]
)
expense_bp.add_url_rule(
    "/expenses", view_func=login_required(create_expense_controller), methods=["POST"]
)
expense_bp.add_url_rule(
    "/expenses/predict-category",
    view_func=login_required(predict_expense_category_controller),
    methods=["POST"],
)
expense_bp.add_url_rule(
    "/expenses/<int:expense_id>",
    view_func=login_required(get_expense_controller),
    methods=["GET"],
)
expense_bp.add_url_rule(
    "/expenses/<int:expense_id>",
    view_func=login_required(update_expense_controller),
    methods=["PUT"],
)
expense_bp.add_url_rule(
    "/expenses/<int:expense_id>",
    view_func=login_required(delete_expense_controller),
    methods=["DELETE"],
)
expense_bp.add_url_rule(
    "/transactions",
    view_func=login_required(list_transactions_controller),
    methods=["GET"],
)
