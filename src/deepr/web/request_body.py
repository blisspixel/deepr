"""Shared request parsing for dashboard API routes.

Routes read loosely typed JSON and query strings. Parsing them in one place
keeps a malformed request a client error with a stable shape instead of an
unhandled exception inside a route.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

_BODY_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
INVALID_JSON_BODY = "INVALID_JSON_BODY"


def invalid_json_body_error(request: Any) -> tuple[dict[str, str], int] | None:
    """Return an error payload when a mutating API request has a bad body.

    An empty body is allowed; routes treat it as an empty object and report
    their own missing fields. A body that is present must be declared as
    JSON and must decode to an object.
    """
    if request.method not in _BODY_METHODS or not request.path.startswith("/api/"):
        return None
    if not request.get_data(cache=True):
        return None
    if not request.is_json:
        return {"error": "Request body must be sent as application/json", "error_code": INVALID_JSON_BODY}, 415
    if not isinstance(request.get_json(silent=True), dict):
        return {"error": "Request body must be a JSON object", "error_code": INVALID_JSON_BODY}, 400
    return None


def json_object(request: Any) -> dict[str, Any]:
    """Return the request's JSON object, or an empty one when absent."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def text_field(data: Mapping[str, Any], name: str) -> str:
    """Return a stripped string field, or an empty string for any non-string.

    ``str(None)`` is the four-letter prompt ``"None"``. A field that must be
    text is never coerced from another JSON type.
    """
    value = data.get(name)
    return value.strip() if isinstance(value, str) else ""


def bounded_int(value: object, *, default: int, minimum: int, maximum: int) -> int:
    """Parse a whole number and clamp it into an inclusive range."""
    if isinstance(value, bool):
        return default
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    return max(minimum, min(number, maximum))


def page_window(args: Mapping[str, Any], *, default_limit: int, max_limit: int) -> tuple[int, int]:
    """Return a ``(limit, offset)`` pair that can never be negative or unbounded."""
    limit = bounded_int(args.get("limit", default_limit), default=default_limit, minimum=1, maximum=max_limit)
    offset = bounded_int(args.get("offset", 0), default=0, minimum=0, maximum=10_000_000)
    return limit, offset


def config_update_error(data: Mapping[str, Any], *, allowed_models: Any) -> str | None:
    """Return why a dashboard settings update is invalid, if it is."""
    model = data.get("default_model")
    if "default_model" in data and (not isinstance(model, str) or model not in allowed_models):
        return "Invalid model"
    priority = data.get("default_priority", 3)
    if isinstance(priority, bool) or not isinstance(priority, int) or not 1 <= priority <= 10:
        return "default_priority must be a whole number from 1 to 10"
    if not isinstance(data.get("enable_web_search", False), bool):
        return "enable_web_search must be true or false"
    return None
