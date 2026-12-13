"""Structured logs that drop secrets before they are formatted."""

import logging
from typing import Any, cast

import structlog

REDACTED = "[redacted]"
_SECRET_KEYS = frozenset({"api_key", "authorization", "llm_api_key", "x-api-key"})


def configure_logging() -> None:
    """Install a JSON logger that redacts known secret fields."""
    structlog.configure(
        processors=cast(
            Any,
            [
                redact,
                structlog.processors.add_log_level,
                structlog.processors.JSONRenderer(),
            ],
        ),
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )


def redact(_logger: Any, _method: str, event: dict[str, Any]) -> dict[str, Any]:
    """Replace secret values in a log event.

    Args:
        _logger: Unused structlog logger.
        _method: Unused method name.
        event: Event dictionary.

    Returns:
        The event with secret fields replaced.
    """
    cleaned: dict[str, Any] = dict(event)
    for key in list(cleaned):
        if key.casefold() in _SECRET_KEYS:
            cleaned[key] = REDACTED
    return cleaned


def get_logger() -> Any:
    """Return the process logger.

    Returns:
        A bound structlog logger.
    """
    return structlog.get_logger()
