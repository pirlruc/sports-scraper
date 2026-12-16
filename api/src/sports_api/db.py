"""Database engine and session scope."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from sports_api.settings import Settings


def make_engine(settings: Settings) -> Engine:
    """Create a SQLAlchemy engine.

    Args:
        settings: Database URL.

    Returns:
        A new engine.
    """
    return create_engine(settings.database_url, pool_pre_ping=True)


def make_session_factory(engine: Engine) -> Callable[[], Session]:
    """Bind a session factory to an engine.

    Args:
        engine: Database engine.

    Returns:
        A session factory.
    """
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session_scope(settings: Settings) -> Iterator[Session]:
    """Yield a session and close it afterwards.

    Args:
        settings: Database URL.

    Yields:
        An open session.
    """
    engine = make_engine(settings)
    try:
        with open_factory_session(make_session_factory(engine)) as session:
            yield session
    finally:
        engine.dispose()


@contextmanager
def open_factory_session(factory: Callable[[], Session]) -> Iterator[Session]:
    """Yield one session from a factory and close it.

    Args:
        factory: Opens a session.

    Yields:
        An open session.
    """
    session = factory()
    try:
        yield session
    finally:
        session.close()
