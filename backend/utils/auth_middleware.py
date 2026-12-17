"""Authentication and authorization middleware decorators."""

from functools import wraps
from typing import Any, Callable

from flask import g, session

from backend.utils.responses import AuthenticationError


def get_current_user_id() -> int | None:
    """Return the authenticated user's ID from the current Flask session."""
    user_id = session.get("user_id")
    if isinstance(user_id, int) and user_id > 0:
        return user_id
    return None


def login_required(view_func: Callable[..., Any]) -> Callable[..., Any]:
    """Protect API endpoints by requiring an active authenticated user session."""

    @wraps(view_func)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user_id = get_current_user_id()
        if user_id is None:
            raise AuthenticationError("Authentication required. Please log in to continue.")
        g.current_user_id = user_id
        return view_func(*args, **kwargs)

    return wrapped
