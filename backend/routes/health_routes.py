"""Blueprint definitions for system health and reference data routes."""

from flask import Blueprint

from backend.controllers.health_controller import (
    categories_controller,
    health_check_controller,
)

health_bp = Blueprint("health", __name__, url_prefix="/api")

health_bp.add_url_rule("/health", view_func=health_check_controller, methods=["GET"])
health_bp.add_url_rule("/categories", view_func=categories_controller, methods=["GET"])
