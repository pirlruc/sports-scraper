"""The lock of the worker, taken by the writers that must not run during a crawl."""

from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from sports_api.present import ApiError
from sports_api.schedule import lock_key

WAIT = "3s"


def wait_for_the_worker(session: Session) -> None:
    """Take the lock of the worker until the transaction ends.

    A crawl holds events in memory and would undo a merge or an approval that it did not see.

    Args:
        session: Open database session.

    Raises:
        ApiError: A crawl holds the lock longer than the wait. The session is rolled back.
    """
    session.execute(select(func.set_config("lock_timeout", WAIT, True)))
    try:
        session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": lock_key("events")})
    except OperationalError as exc:
        session.rollback()
        raise ApiError(409, "catalog_busy", "a crawl is running, try again later") from exc
