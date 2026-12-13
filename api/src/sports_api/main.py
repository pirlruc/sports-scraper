"""Process entry for the HTTP API."""

from typing import Any

import uvicorn
from fastapi import FastAPI

from sports_api.app import create_app
from sports_api.logging import configure_logging
from sports_api.seed import seed_if_requested
from sports_api.settings import Settings, load_settings, validate_settings


def build(settings: Settings | None = None) -> FastAPI:
    """Validate settings and return the application.

    Args:
        settings: Optional settings. The environment is used when omitted.

    Returns:
        The FastAPI application.
    """
    loaded = settings or load_settings()
    validate_settings(loaded)
    configure_logging()
    seed_if_requested(loaded)
    return create_app(loaded)


def serve() -> None:
    """Start uvicorn on the configured bind host."""
    settings = load_settings()
    application = build(settings)
    uvicorn.run(application, host=settings.bind_host, port=8000)


def __getattr__(name: str) -> Any:
    """Build the ASGI app on first access so imports do not require a key.

    Args:
        name: Attribute requested by uvicorn.

    Returns:
        The application when `name` is `app`.

    Raises:
        AttributeError: Any other name.
    """
    if name == "app":
        return build()
    raise AttributeError(name)
