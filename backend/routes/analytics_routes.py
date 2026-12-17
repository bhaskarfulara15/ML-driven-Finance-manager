"""Blueprint definitions for Dashboard and Financial Analytics routes."""

from flask import Blueprint

from backend.controllers.analytics_controller import (
    analytics_overview_controller,
    dashboard_overview_controller,
)
from backend.utils.auth_middleware import login_required

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api")

analytics_bp.add_url_rule(
    "/dashboard", view_func=login_required(dashboard_overview_controller), methods=["GET"]
)
analytics_bp.add_url_rule(
    "/analytics", view_func=login_required(analytics_overview_controller), methods=["GET"]
)
