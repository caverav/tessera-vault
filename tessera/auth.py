from __future__ import annotations

from functools import wraps
from typing import Callable

from flask import abort, g, request

from .models import User


def _load_user_from_request() -> User | None:
    token = request.headers.get("X-Api-Token")
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth.removeprefix("Bearer ").strip()
    if not token:
        return None
    return User.query.filter_by(api_token=token).first()


def require_auth(func: Callable) -> Callable:
    @wraps(func)
    def wrapper(*args, **kwargs):
        user = _load_user_from_request()
        if user is None:
            abort(401, description="authentication required")
        g.current_user = user
        return func(*args, **kwargs)

    return wrapper


def require_role(*roles: str) -> Callable:
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            user = getattr(g, "current_user", None)
            if user is None or user.role not in roles:
                abort(403, description="insufficient role")
            return func(*args, **kwargs)

        return wrapper

    return decorator


def current_user() -> User:
    user = getattr(g, "current_user", None)
    if user is None:
        abort(401)
    return user
