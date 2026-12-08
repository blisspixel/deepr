"""Input validation utilities - pure Python, no cloud dependencies."""

import json
import re
from typing import Any

# Constants
MAX_PROMPT_LENGTH = 10000
MAX_METADATA_SIZE = 4096
# Current direct-API ids. The AWS, Azure, and GCP handlers copy this literal
# because those reference bundles do not install this package. A test rejects
# any drift and any entry whose recorded sunset is already past.
VALID_MODELS = [
    "gpt-6.2-sol",
    "gpt-6.1-terra",
    "gpt-6-luna",
    "gpt-6.2-astra",
]
VALID_STATUSES = ["queued", "running", "completed", "failed", "cancelled"]
UUID_PATTERN = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def validate_job_id(job_id: str) -> bool:
    """Validate job ID is a valid UUID."""
    if not job_id:
        return False
    return bool(UUID_PATTERN.match(job_id.lower()))


def sanitize_string(value: str, max_length: int = 1000) -> str:
    """Sanitize string input by truncating and stripping whitespace."""
    if not isinstance(value, str):
        return ""
    return value[:max_length].strip()


def validate_prompt(prompt: Any) -> tuple[bool, str | None, str | None]:
    """
    Validate prompt field.

    Returns:
        Tuple of (valid, sanitized_prompt, error_message)
    """
    if not prompt:
        return False, None, "Prompt required"
    if not isinstance(prompt, str):
        return False, None, "Prompt must be a string"
    if len(prompt) > MAX_PROMPT_LENGTH:
        return False, None, f"Prompt exceeds maximum length of {MAX_PROMPT_LENGTH}"
    return True, sanitize_string(prompt, MAX_PROMPT_LENGTH), None


def validate_model(model: str | None) -> tuple[bool, str, str | None]:
    """
    Validate model field.

    Returns:
        Tuple of (valid, model_or_default, error_message)
    """
    if model is None:
        return True, "gpt-6.2-sol", None
    from deepr.routing.deprecation import model_submission_error

    error = model_submission_error(model, VALID_MODELS)
    if error is not None:
        return False, "", error["error"]
    return True, model, None


def validate_priority(priority: Any) -> tuple[bool, int, str | None]:
    """
    Validate priority field.

    Returns:
        Tuple of (valid, priority_or_default, error_message)
    """
    if priority is None:
        return True, 3, None
    if not isinstance(priority, int) or priority < 1 or priority > 5:
        return False, 0, "Priority must be an integer between 1 and 5"
    return True, priority, None


def validate_enable_web_search(value: Any) -> tuple[bool, bool, str | None]:
    """
    Validate enable_web_search field.

    Returns:
        Tuple of (valid, value_or_default, error_message)
    """
    if value is None:
        return True, True, None
    if not isinstance(value, bool):
        return False, False, "enable_web_search must be a boolean"
    return True, value, None


def validate_metadata(metadata: Any) -> tuple[bool, dict, str | None]:
    """
    Validate metadata field.

    Returns:
        Tuple of (valid, metadata_or_default, error_message)
    """
    if metadata is None:
        return True, {}, None
    if not isinstance(metadata, dict):
        return False, {}, "Metadata must be an object"
    if len(json.dumps(metadata)) > MAX_METADATA_SIZE:
        return False, {}, f"Metadata exceeds maximum size of {MAX_METADATA_SIZE} bytes"
    return True, metadata, None


def validate_status_filter(status: str | None) -> tuple[bool, str | None, str | None]:
    """
    Validate status filter parameter.

    Returns:
        Tuple of (valid, sanitized_status, error_message)
    """
    if not status:
        return True, None, None
    status = sanitize_string(status, 20)
    if status not in VALID_STATUSES:
        return False, None, f"Invalid status. Valid options: {', '.join(VALID_STATUSES)}"
    return True, status, None


def validate_limit(limit_str: str | None, max_limit: int = 1000) -> tuple[bool, int, str | None]:
    """
    Validate limit parameter.

    Returns:
        Tuple of (valid, limit_value, error_message)
    """
    if not limit_str:
        return True, 100, None
    try:
        limit = min(int(limit_str), max_limit)
        if limit < 1:
            limit = 1
        return True, limit, None
    except ValueError:
        return False, 0, "Invalid limit parameter"


def validate_job_request(body: dict[str, Any]) -> tuple[bool, dict[str, Any], str | None]:
    """
    Validate complete job submission request.

    Args:
        body: Request body dictionary

    Returns:
        Tuple of (valid, validated_data, error_message)
    """
    # Validate prompt
    valid, prompt, error = validate_prompt(body.get("prompt"))
    if not valid:
        return False, {}, error

    # Validate model
    valid, model, error = validate_model(body.get("model"))
    if not valid:
        return False, {}, error

    # Validate priority
    valid, priority, error = validate_priority(body.get("priority"))
    if not valid:
        return False, {}, error

    # Validate web search flag
    valid, enable_web_search, error = validate_enable_web_search(body.get("enable_web_search"))
    if not valid:
        return False, {}, error

    # Validate metadata
    valid, metadata, error = validate_metadata(body.get("metadata"))
    if not valid:
        return False, {}, error

    return (
        True,
        {
            "prompt": prompt,
            "model": model,
            "priority": priority,
            "enable_web_search": enable_web_search,
            "metadata": metadata,
        },
        None,
    )
