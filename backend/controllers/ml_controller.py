"""HTTP controllers for ML Insights and Personalized Recommendations."""

from decimal import Decimal

from flask import g, request

from backend.services import ml_service, recommendation_service
from backend.utils.responses import success_response
from backend.utils.validators import (
    require_json_body,
    validate_positive_decimal,
    validate_required_string,
)


def ml_insights_controller():
    """Handle GET /api/ml/insights returning all 3 core ML sections."""
    data = ml_service.get_ml_insights_overview(g.current_user_id)
    return success_response(data=data, message="ML insights retrieved successfully.")


def ml_categorize_controller():
    """Handle POST /api/ml/categorize using Random Forest."""
    payload = require_json_body(request.get_json(silent=True))
    description = validate_required_string(
        payload.get("description"), "Description", min_length=2, max_length=255
    )
    amount = (
        validate_positive_decimal(payload.get("amount"), "Amount", allow_zero=True)
        if payload.get("amount") not in (None, "")
        else Decimal("0.00")
    )
    result = ml_service.categorize_transaction(description, float(amount))
    return success_response(data=result, message="Transaction categorized successfully.")


def ml_retrain_categories_controller():
    """Handle POST /api/ml/retrain-categories incorporating user-corrected labels."""
    result = ml_service.retrain_categorizer_with_corrections()
    return success_response(
        data=result,
        message="Random Forest expense categorizer retrained successfully.",
    )


def list_recommendations_controller():
    """Handle GET /api/recommendations?refresh=true|false."""
    refresh_param = (request.args.get("refresh") or "true").lower() != "false"
    data = recommendation_service.get_user_recommendations(
        g.current_user_id, refresh=refresh_param
    )
    return success_response(
        data=data, message="Personalized recommendations retrieved successfully."
    )


def mark_recommendation_read_controller(recommendation_id: int):
    """Handle PUT /api/recommendations/<id>/read."""
    recommendation_service.mark_recommendation_read(g.current_user_id, recommendation_id)
    return success_response(data=None, message="Recommendation marked as read.")


def dismiss_recommendation_controller(recommendation_id: int):
    """Handle PUT /api/recommendations/<id>/dismiss."""
    recommendation_service.dismiss_recommendation(g.current_user_id, recommendation_id)
    return success_response(data=None, message="Recommendation dismissed.")
