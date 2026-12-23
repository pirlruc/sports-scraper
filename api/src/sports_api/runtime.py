"""Settings and session factory bound for the current request."""

from collections.abc import Callable, Iterator
from contextvars import ContextVar, Token
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.db import open_factory_session

_settings: ContextVar[Settings | None] = ContextVar("sports_settings", default=None)
_sessions: ContextVar[Callable[[], Session] | None] = ContextVar("sports_sessions", default=None)


Clock = Callable[[], datetime]
_clock: ContextVar[Clock | None] = ContextVar("sports_clock", default=None)


def bind_clock(clock: Clock | None) -> Token[Clock | None]:
    """Remember the clock that routes read, so a test can fix the day (APP-TEST-001).

    Args:
        clock: Returns the current time. None means the system clock.

    Returns:
        A token for ``reset_clock``.
    """
    return _clock.set(clock)


def reset_clock(token: Token[Clock | None]) -> None:
    """Restore the clock that ``bind_clock`` replaced.

    Args:
        token: Token from ``bind_clock``.
    """
    _clock.reset(token)


def current_time() -> datetime:
    """Return the time of this request, from the bound clock or the system.

    Returns:
        An aware datetime in UTC.
    """
    clock = _clock.get()
    return clock() if clock is not None else datetime.now(UTC)


def bind(
    settings: Settings, sessions: Callable[[], Session]
) -> tuple[Token[Settings | None], Token[Callable[[], Session] | None]]:
    """Remember settings and the session factory for downstream dependencies.

    Args:
        settings: Process settings.
        sessions: Factory that opens one session.

    Returns:
        Tokens used to restore the previous values.
    """
    return _settings.set(settings), _sessions.set(sessions)


def reset(
    settings_token: Token[Settings | None],
    sessions_token: Token[Callable[[], Session] | None],
) -> None:
    """Restore the context that ``bind`` replaced.

    Args:
        settings_token: Token from ``bind``.
        sessions_token: Token from ``bind``.
    """
    _settings.reset(settings_token)
    _sessions.reset(sessions_token)


def current_settings() -> Settings:
    """Return the settings bound for this request.

    Returns:
        The bound settings.

    Raises:
        RuntimeError: No request has bound settings.
    """
    found = _settings.get()
    if found is None:
        raise RuntimeError("settings are not bound")
    return found


def open_session() -> Iterator[Session]:
    """Yield a database session for one request.

    Yields:
        An open session.

    Raises:
        RuntimeError: No request has bound a session factory.
    """
    factory = _sessions.get()
    if factory is None:
        raise RuntimeError("database sessions are not bound")
    with open_factory_session(factory) as session:
        yield session
