"""Versioned HTTP API. Reads are public. Writes require the operator key."""

from collections.abc import Callable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from starlette.types import ASGIApp, Receive, Scope, Send

from sports_api.db import make_engine, make_session_factory
from sports_api.present import ApiError, _api_error
from sports_api.routes import router
from sports_api.routes_admin import admin_router
from sports_api.runtime import bind, reset
from sports_api.settings import Settings


class _BindRequest:
    """ASGI middleware that binds settings without reading ``scope`` values."""

    def __init__(
        self,
        app: ASGIApp,
        settings: Settings,
        sessions: Callable[[], Session],
    ) -> None:
        """Store the downstream app and the values routes need.

        Args:
            app: Downstream ASGI app.
            settings: Process settings.
            sessions: Session factory.
        """
        self.app = app
        self._settings = settings
        self._sessions = sessions

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Bind settings for the duration of one call.

        Args:
            scope: ASGI scope. It is forwarded and not read.
            receive: ASGI receive channel.
            send: ASGI send channel.
        """
        settings_token, sessions_token = bind(self._settings, self._sessions)
        try:
            await self.app(scope, receive, send)
        finally:
            reset(settings_token, sessions_token)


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
        version="1.4.0",
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origin_list(),
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["X-API-Key", "Content-Type"],
    )
    sessions = factory or make_session_factory(make_engine(settings))
    app.add_middleware(_BindRequest, settings=settings, sessions=sessions)
    app.add_exception_handler(ApiError, _api_error)
    app.include_router(router)
    app.include_router(admin_router)
    return app
