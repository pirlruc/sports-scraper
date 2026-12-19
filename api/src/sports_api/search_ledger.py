"""The search budget. Each attempt is a row, so a restart cannot spend it twice."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.models_search import SearchQuery


def reserve(
    session: Session, day: date, limit: int, provider: str, text: str
) -> SearchQuery | None:
    """Take one query from the budget of a day, and commit before anything is sent.

    Args:
        session: Open database session. The job lock keeps other workers out.
        day: UTC day.
        limit: Most queries of that day, over all providers.
        provider: Name of the search API.
        text: Query text.

    Returns:
        The stored attempt, or None when the budget is spent.
    """
    used = session.scalar(
        select(func.count()).select_from(SearchQuery).where(SearchQuery.day == day)
    )
    if int(used or 0) >= limit:
        return None
    row = SearchQuery(day=day, provider=provider, query_text=text)
    session.add(row)
    session.commit()
    return row


def settle(session: Session, row: SearchQuery, results: int, fresh: int) -> None:
    """Store how much a query gave. The results themselves are never stored.

    Args:
        session: Open database session.
        row: The attempt.
        results: Addresses in the answer.
        fresh: Addresses not seen before.
    """
    row.results_count = results
    row.fresh_count = fresh
    session.commit()


def last_answered(session: Session) -> dict[str, date]:
    """Return the day each text last got an answer. A failed query stays due.

    Args:
        session: Open database session.

    Returns:
        Day by query text.
    """
    stmt = (
        select(SearchQuery.query_text, func.max(SearchQuery.day))
        .where(SearchQuery.results_count.is_not(None))
        .group_by(SearchQuery.query_text)
    )
    return dict(session.execute(stmt).all())
