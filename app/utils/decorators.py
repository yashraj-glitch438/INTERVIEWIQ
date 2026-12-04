"""Route decorators for API authentication and ownership checks."""

from __future__ import annotations

from functools import wraps
from typing import Callable

from flask_login import current_user

from app.utils.responses import error_response


def api_login_required(fn: Callable) -> Callable:
    """Protect JSON API endpoints and return 401 JSON instead of redirecting."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return error_response("Authentication required", 401)
        return fn(*args, **kwargs)

    return wrapper
