"""Controllers for system health and category lookup endpoints."""

from flask import request

from backend.services.health_service import get_system_health, list_categories
from backend.utils.responses import ValidationError, success_response


def health_check_controller():
    """Handle GET /api/health requests."""
    status_data = get_system_health()
    http_status = 200 if status_data["database"]["connected"] else 503
    message = (
        "Backend API and MySQL database are operational."
        if http_status == 200
        else "Backend API is running, but MySQL database is unreachable."
    )
    return success_response(data=status_data, message=message, status_code=http_status)


def categories_controller():
    """Handle GET /api/categories?type=expense|income requests."""
    category_type = request.args.get("type")
    if category_type is not None and category_type not in ("expense", "income"):
        raise ValidationError("Query parameter 'type' must be 'expense' or 'income'.")

    categories = list_categories(category_type=category_type)
    return success_response(
        data={"categories": categories, "count": len(categories)},
        message="Categories retrieved successfully.",
    )
