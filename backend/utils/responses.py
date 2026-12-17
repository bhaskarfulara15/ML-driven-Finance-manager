"""Standardized REST API response helpers and domain exception classes."""

from typing import Any

from flask import Response, jsonify


class ApiError(Exception):
    """Base application error translated into a structured JSON HTTP response."""

    status_code = 400
    error_code = "BAD_REQUEST"

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        error_code: str | None = None,
        errors: dict[str, Any] | list[Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.errors = errors


class ValidationError(ApiError):
    """Raised when request payload or query parameter validation fails."""

    status_code = 400
    error_code = "VALIDATION_ERROR"


class AuthenticationError(ApiError):
    """Raised when user authentication fails or session is missing."""

    status_code = 401
    error_code = "UNAUTHORIZED"


class AuthorizationError(ApiError):
    """Raised when an authenticated user lacks access to a resource."""

    status_code = 403
    error_code = "FORBIDDEN"


class NotFoundError(ApiError):
    """Raised when a requested record or endpoint does not exist."""

    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(ApiError):
    """Raised on duplicate or conflicting state (e.g., duplicate email/budget)."""

    status_code = 409
    error_code = "CONFLICT"


def success_response(
    data: Any = None,
    message: str = "Success",
    status_code: int = 200,
    meta: dict[str, Any] | None = None,
) -> tuple[Response, int]:
    """Return a consistent JSON success payload."""
    payload: dict[str, Any] = {
        "success": True,
        "message": message,
        "data": data,
    }
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status_code


def error_response(
    message: str,
    status_code: int = 400,
    error_code: str = "ERROR",
    errors: Any = None,
) -> tuple[Response, int]:
    """Return a consistent JSON error payload."""
    payload: dict[str, Any] = {
        "success": False,
        "message": message,
        "error_code": error_code,
    }
    if errors is not None:
        payload["errors"] = errors
    return jsonify(payload), status_code
