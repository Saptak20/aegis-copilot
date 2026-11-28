"""Shared validators for the AEGIS Triage Agent contracts."""

from typing import Any


def non_empty_str_validator(value: Any) -> str:
    """Validate that a string is non-empty and not whitespace-only.

    Args:
        value: The value to validate.

    Returns:
        The original string if valid.

    Raises:
        ValueError: If the value is not a string, is empty, or is whitespace-only.
    """
    if not isinstance(value, str):
        raise ValueError("must be a string")
    if not value.strip():
        raise ValueError("must not be empty or whitespace-only")
    return value