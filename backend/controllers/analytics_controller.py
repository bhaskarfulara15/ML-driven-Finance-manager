"""HTTP controllers for Dashboard summary and Financial Analytics endpoints."""

from flask import g, request

from backend.services import analytics_service
from backend.utils.responses import success_response


def dashboard_overview_controller():
    """Handle GET /api/dashboard?month=YYYY-MM."""
    month = request.args.get("month") or None
    data = analytics_service.get_dashboard_overview(g.current_user_id, month=month)
    return success_response(data=data, message="Dashboard overview retrieved successfully.")


def analytics_overview_controller():
    """Handle GET /api/analytics with optional start_date, end_date, category filters."""
    data = analytics_service.get_detailed_analytics(
        g.current_user_id, request.args.to_dict()
    )
    return success_response(data=data, message="Financial analytics retrieved successfully.")
