"""What search discovery remembers between runs."""

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, aliased

from sports_api.discovery_page import SOURCE_ID
from sports_api.discovery_urls import url_digest
from sports_api.models import Event, EventSource
from sports_api.models_search import SearchExamined

LINK_COLUMNS = (
    Event.official_url,
    Event.registration_url,
    Event.regulamento_url,
    Event.guia_do_atleta_url,
    Event.news_url,
    Event.results_url,
)


def known_digests(session: Session) -> set[str]:
    """Return the digest of every address the catalog already has.

    Args:
        session: Open database session.

    Returns:
        Digests of source pages and event links.
    """
    urls = set(session.scalars(select(EventSource.source_url)))
    for column in LINK_COLUMNS:
        urls.update(session.scalars(select(column).distinct()))
    return {url_digest(url) for url in urls if url}


def examined_digests(session: Session, now: datetime) -> set[str]:
    """Return the pages that need not be read again yet.

    Args:
        session: Open database session.
        now: Clock.

    Returns:
        Digests that have not expired.
    """
    stmt = select(SearchExamined.url_sha256).where(SearchExamined.expires_at > now)
    return set(session.scalars(stmt))


def remember(session: Session, digest: str, expires_at: datetime) -> None:
    """Skip a page until a given time.

    Args:
        session: Open database session.
        digest: Digest of its address.
        expires_at: When it may be read again.
    """
    stmt = pg_insert(SearchExamined).values(url_sha256=digest, expires_at=expires_at)
    session.execute(
        stmt.on_conflict_do_update(
            index_elements=[SearchExamined.url_sha256], set_={"expires_at": expires_at}
        )
    )


def purge(session: Session, now: datetime) -> None:
    """Delete what has expired.

    Args:
        session: Open database session.
        now: Clock.
    """
    session.execute(delete(SearchExamined).where(SearchExamined.expires_at <= now))


def listed_elsewhere(session: Session, event: Event) -> bool:
    """Return whether a calendar lists the event.

    Args:
        session: Open database session.
        event: Stored event.

    Returns:
        True when any source other than search discovery has it.
    """
    stmt = select(EventSource.id).where(
        EventSource.event_id == event.id, EventSource.source_id != SOURCE_ID
    )
    return session.scalars(stmt).first() is not None


def cede_to_calendars(session: Session) -> int:
    """Give up the races that a calendar now lists.

    Args:
        session: Open database session.

    Returns:
        How many races were handed over.
    """
    other = aliased(EventSource)
    listed = (
        select(other.id)
        .where(other.event_id == EventSource.event_id, other.source_id != SOURCE_ID)
        .exists()
    )
    rows = session.scalars(
        select(EventSource).where(EventSource.source_id == SOURCE_ID, listed)
    ).all()
    for row in rows:
        event = session.get_one(Event, row.event_id)
        session.delete(row)
        session.flush()
        counted = session.scalar(
            select(func.count()).select_from(EventSource).where(EventSource.event_id == event.id)
        )
        event.source_count = int(counted or 0)
    return len(rows)
