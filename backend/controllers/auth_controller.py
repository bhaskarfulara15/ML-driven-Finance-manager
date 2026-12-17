"""HTTP controllers for user authentication, profile, password, and preferences."""

from flask import g, request, session

from backend.services import auth_service
from backend.utils.responses import success_response
from backend.utils.validators import require_json_body


def register_controller():
    """Handle POST /api/auth/register."""
    payload = require_json_body(request.get_json(silent=True))
    user = auth_service.register_user(payload)

    session.clear()
    session.permanent = True
    session["user_id"] = int(user["user_id"])
    session["user_email"] = user["email"]

    return success_response(
        data={"user": user},
        message="Account registered successfully.",
        status_code=201,
    )


def login_controller():
    """Handle POST /api/auth/login."""
    payload = require_json_body(request.get_json(silent=True))
    user = auth_service.authenticate_user(payload)

    session.clear()
    session.permanent = True
    session["user_id"] = int(user["user_id"])
    session["user_email"] = user["email"]

    return success_response(
        data={"user": user},
        message="Logged in successfully.",
    )


def logout_controller():
    """Handle POST /api/auth/logout."""
    session.clear()
    return success_response(data=None, message="Logged out successfully.")


def current_user_controller():
    """Handle GET /api/auth/me for session verification."""
    profile_data = auth_service.get_user_profile(g.current_user_id)
    return success_response(
        data=profile_data,
        message="Authenticated session is active.",
    )


def get_profile_controller():
    """Handle GET /api/auth/profile."""
    profile_data = auth_service.get_user_profile(g.current_user_id)
    return success_response(
        data=profile_data,
        message="Profile retrieved successfully.",
    )


def update_profile_controller():
    """Handle PUT /api/auth/profile."""
    payload = require_json_body(request.get_json(silent=True))
    updated_user = auth_service.update_user_profile(g.current_user_id, payload)
    return success_response(
        data={"user": updated_user},
        message="Profile updated successfully.",
    )


def change_password_controller():
    """Handle PUT /api/auth/change-password."""
    payload = require_json_body(request.get_json(silent=True))
    auth_service.change_user_password(g.current_user_id, payload)
    return success_response(
        data=None,
        message="Password changed successfully.",
    )


def get_preferences_controller():
    """Handle GET /api/auth/preferences."""
    preferences = auth_service.get_preferences(g.current_user_id)
    return success_response(
        data={"preferences": preferences},
        message="Preferences retrieved successfully.",
    )


def update_preferences_controller():
    """Handle PUT /api/auth/preferences."""
    payload = require_json_body(request.get_json(silent=True))
    preferences = auth_service.update_preferences(g.current_user_id, payload)
    return success_response(
        data={"preferences": preferences},
        message="Preferences updated successfully.",
    )
