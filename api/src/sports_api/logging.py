"""Structured logs that drop secrets before they are formatted."""

import logging

import structlog
from structlog.typing import EventDict, Processor, WrappedLogger

REDACTED = "[redacted]"
_SECRET_KEYS = frozenset(
    {
        "api_key",
        "authorization",
        "llm_api_key",
        "llm_default_api_key",
        "llm_worker_api_key",
        "llm_analysis_api_key",
        "llm_regulamento_api_key",
        "llm_prefill_api_key",
        "settings_key",
        "search_api_key",
        "x-api-key",
        "x-subscription-token",
    }
)


def configure_logging() -> None:
    """Install a JSON logger that redacts known secret fields."""
    processors: list[Processor] = [
        redact,
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ]
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )


def redact(_logger: WrappedLogger, _method: str, event: EventDict) -> EventDict:
    """Replace secret values in a log event.

    Args:
        _logger: Unused structlog logger.
        _method: Unused method name.
        event: Event dictionary.

    Returns:
        The event with secret fields replaced.
    """
    cleaned: EventDict = dict(event)
    for key in list(cleaned):
        if key.casefold() in _SECRET_KEYS:
            cleaned[key] = REDACTED
    return cleaned


def get_logger() -> structlog.stdlib.BoundLogger:
    """Return the process logger.

    Returns:
        A bound structlog logger.
    """
    return structlog.stdlib.get_logger()
