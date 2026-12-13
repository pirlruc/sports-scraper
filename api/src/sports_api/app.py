"""Versioned HTTP API. Reads are public. Writes require the operator key."""

from collections.abc import Callable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from sports_api.db import make_engine, make_session_factory
from sports_api.present import ApiError, _api_error
from sports_api.routes import router
from sports_api.settings import Settings


def create_app(settings: Settings, factory: Callable[[], Session] | None = None) -> FastAPI:
    """Build the API.

    Args:
        settings: Process settings. The key must already be validated.
        factory: Optional session factory for tests.

    Returns:
        A FastAPI application.
    """
    app = FastAPI(
        title="sports-scraper",
        version="0.1.0",
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origin_list(),
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["X-API-Key", "Content-Type"],
    )
    app.state.settings = settings
    app.state.sessions = factory or make_session_factory(make_engine(settings))
    app.add_exception_handler(ApiError, _api_error)
    app.include_router(router)
    return app
