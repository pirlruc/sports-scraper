"""Daily call budget of the language model. It is in the database, so a restart keeps it."""

from datetime import UTC, date, datetime

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from sports_api.models_search import LlmUsage


def consume_llm_slot(session: Session, limit: int, *, today: date | None = None) -> bool:
    """Take one call from the budget of a day, on a connection of its own.

    The call is paid for even when the work around it is rolled back.

    Args:
        session: Work session. Only its engine is used.
        limit: Maximum calls per UTC day.
        today: Optional day for tests.

    Returns:
        True when the call is allowed.
    """
    if limit <= 0:
        return False
    day = today or datetime.now(UTC).date()
    taken = pg_insert(LlmUsage).values(day=day, calls=1)
    stmt = taken.on_conflict_do_update(
        index_elements=[LlmUsage.day],
        set_={"calls": LlmUsage.calls + 1},
        where=LlmUsage.calls < limit,
    ).returning(LlmUsage.calls)
    with session.get_bind().engine.begin() as link:
        return link.execute(stmt).first() is not None
