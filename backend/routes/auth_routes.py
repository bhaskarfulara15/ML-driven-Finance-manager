"""Blueprint definitions for user authentication and profile management."""

from flask import Blueprint

from backend.controllers.auth_controller import (
    change_password_controller,
    current_user_controller,
    get_preferences_controller,
    get_profile_controller,
    login_controller,
    logout_controller,
    register_controller,
    update_preferences_controller,
    update_profile_controller,
)
from backend.utils.auth_middleware import login_required

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

auth_bp.add_url_rule("/register", view_func=register_controller, methods=["POST"])
auth_bp.add_url_rule("/login", view_func=login_controller, methods=["POST"])
auth_bp.add_url_rule("/logout", view_func=logout_controller, methods=["POST"])

auth_bp.add_url_rule("/me", view_func=login_required(current_user_controller), methods=["GET"])
auth_bp.add_url_rule(
    "/profile", view_func=login_required(get_profile_controller), methods=["GET"]
)
auth_bp.add_url_rule(
    "/profile", view_func=login_required(update_profile_controller), methods=["PUT"]
)
auth_bp.add_url_rule(
    "/change-password", view_func=login_required(change_password_controller), methods=["PUT"]
)
auth_bp.add_url_rule(
    "/preferences", view_func=login_required(get_preferences_controller), methods=["GET"]
)
auth_bp.add_url_rule(
    "/preferences", view_func=login_required(update_preferences_controller), methods=["PUT"]
)
