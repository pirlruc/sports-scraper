"""Daily call budget of each use of a model. It is in the database, so a restart keeps it."""

from datetime import UTC, date, datetime

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from sports_api.llm_profiles import ModelUse
from sports_api.models_llm import LlmUsage

_COLUMNS = {"worker": "calls", "analysis": "analysis_calls", "prefill": "prefill_calls"}


def consume_llm_slot(
    session: Session, limit: int, *, today: date | None = None, use: ModelUse = "worker"
) -> bool:
    """Take one call from the budget of a day, on a connection of its own.

    The call is paid for even when the work around it is rolled back.

    Args:
        session: Work session. Only its engine is used.
        limit: Maximum calls per UTC day.
        today: Optional day for tests.
        use: Whose budget is spent. Each use is counted apart.

    Returns:
        True when the call is allowed.
    """
    if limit <= 0:
        return False
    column = _COLUMNS[use]
    spent = LlmUsage.__table__.c[column]
    counts = {name: int(name == column) for name in _COLUMNS.values()}
    taken = pg_insert(LlmUsage).values(day=today or datetime.now(UTC).date(), **counts)
    stmt = taken.on_conflict_do_update(
        index_elements=[LlmUsage.day],
        set_={column: spent + 1},
        where=spent < limit,
    ).returning(spent)
    with session.get_bind().engine.begin() as link:
        return link.execute(stmt).first() is not None


def calls_today(session: Session, today: date) -> dict[str, int]:
    """Return how many calls each use made on a day.

    Args:
        session: Open database session.
        today: The UTC day.

    Returns:
        Calls by use.
    """
    row = session.get(LlmUsage, today, populate_existing=True)
    if row is None:
        return dict.fromkeys(_COLUMNS, 0)
    return {"worker": row.calls, "analysis": row.analysis_calls, "prefill": row.prefill_calls}
