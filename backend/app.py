"""Flask application factory and REST API entrypoint."""

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import sys
from typing import Any

from flask import Flask
from flask.json.provider import DefaultJSONProvider
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

# Ensure project root is on sys.path whether invoked via `python backend/app.py` or `python -m backend.app`
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import get_config
from backend.database.db import DatabaseError
from backend.routes.analytics_routes import analytics_bp
from backend.routes.auth_routes import auth_bp
from backend.routes.budget_routes import budget_bp
from backend.routes.expense_routes import expense_bp
from backend.routes.health_routes import health_bp
from backend.routes.income_routes import income_bp
from backend.routes.ml_routes import ml_bp
from backend.utils.responses import ApiError, error_response, success_response


class FinanceJSONProvider(DefaultJSONProvider):
    """Custom JSON serializer for MySQL Decimal, date, and datetime objects."""

    def default(self, obj: Any) -> Any:
        if isinstance(obj, Decimal):
            return float(obj)
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        return super().default(obj)


def _register_error_handlers(app: Flask) -> None:
    """Register structured JSON error handlers for API and HTTP exceptions."""

    @app.errorhandler(ApiError)
    def handle_api_error(error: ApiError):
        return error_response(
            message=error.message,
            status_code=error.status_code,
            error_code=error.error_code,
            errors=error.errors,
        )

    @app.errorhandler(DatabaseError)
    def handle_database_error(error: DatabaseError):
        app.logger.error("Database error: %s", error)
        return error_response(
            message="A database error occurred. Please check MySQL connectivity and try again.",
            status_code=500,
            error_code="DATABASE_ERROR",
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(error: HTTPException):
        return error_response(
            message=error.description or "HTTP error occurred.",
            status_code=error.code or 500,
            error_code=error.name.upper().replace(" ", "_"),
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception):
        app.logger.exception("Unhandled server error: %s", error)
        return error_response(
            message="An unexpected internal server error occurred.",
            status_code=500,
            error_code="INTERNAL_SERVER_ERROR",
        )


def _register_blueprints(app: Flask) -> None:
    """Register all modular API blueprints."""
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(income_bp)
    app.register_blueprint(expense_bp)
    app.register_blueprint(budget_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(ml_bp)


def create_app(env_name: str | None = None) -> Flask:
    """Create and configure the Flask REST API application instance."""
    config_cls = get_config(env_name)

    app = Flask(__name__)
    app.config.from_object(config_cls)
    app.json = FinanceJSONProvider(app)

    # Enable CORS for separated frontend origin with session cookie credentials
    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    _register_error_handlers(app)
    _register_blueprints(app)

    @app.route("/", methods=["GET"])
    def api_root():
        return success_response(
            data={
                "name": "AI-Driven Personal Finance Manager API",
                "version": "1.0.0",
                "health_endpoint": "/api/health",
            },
            message="Personal Finance Manager REST API is running.",
        )

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(
        host=application.config["FLASK_HOST"],
        port=application.config["FLASK_PORT"],
        debug=application.config["DEBUG"],
    )
