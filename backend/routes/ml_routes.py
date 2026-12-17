"""Blueprint definitions for ML Insights and Personalized Recommendations endpoints."""

from flask import Blueprint

from backend.controllers.ml_controller import (
    dismiss_recommendation_controller,
    list_recommendations_controller,
    mark_recommendation_read_controller,
    ml_categorize_controller,
    ml_insights_controller,
    ml_retrain_categories_controller,
)
from backend.utils.auth_middleware import login_required

ml_bp = Blueprint("ml", __name__, url_prefix="/api")

ml_bp.add_url_rule(
    "/ml/insights", view_func=login_required(ml_insights_controller), methods=["GET"]
)
ml_bp.add_url_rule(
    "/ml/categorize", view_func=login_required(ml_categorize_controller), methods=["POST"]
)
ml_bp.add_url_rule(
    "/ml/retrain-categories",
    view_func=login_required(ml_retrain_categories_controller),
    methods=["POST"],
)

ml_bp.add_url_rule(
    "/recommendations",
    view_func=login_required(list_recommendations_controller),
    methods=["GET"],
)
ml_bp.add_url_rule(
    "/recommendations/<int:recommendation_id>/read",
    view_func=login_required(mark_recommendation_read_controller),
    methods=["PUT"],
)
ml_bp.add_url_rule(
    "/recommendations/<int:recommendation_id>/dismiss",
    view_func=login_required(dismiss_recommendation_controller),
    methods=["PUT"],
)
