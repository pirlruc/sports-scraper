"""Race series: the editions that share a name."""

import base64
import binascii
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.editions import series_key
from sports_api.models import Event
from sports_api.schema_series import SeriesOut

_PREFIX = "series\x1f"


def encode_series_cursor(key: str) -> str:
    """Encode the last key of a page.

    Args:
        key: Series key.

    Returns:
        A URL-safe cursor.
    """
    return base64.urlsafe_b64encode(f"{_PREFIX}{key}".encode()).decode()


def decode_series_cursor(cursor: str) -> str:
    """Decode a cursor made by ``encode_series_cursor``.

    Args:
        cursor: Value from a previous page.

    Returns:
        The last key of that page.

    Raises:
        ValueError: The cursor belongs to another list or was changed.
    """
    try:
        raw = base64.b64decode(cursor.encode(), altchars=b"-_", validate=True).decode()
    except (binascii.Error, UnicodeError) as exc:
        raise ValueError("cursor is not base64") from exc
    if not raw.startswith(_PREFIX) or "\x00" in raw:
        raise ValueError("cursor is for another list")
    return raw.removeprefix(_PREFIX)


def list_series(
    session: Session, query: str, limit: int, cursor: str
) -> tuple[list[SeriesOut], str | None, int]:
    """List series in key order.

    Args:
        session: Open database session.
        query: Text to find in the key. Blank lists every series.
        limit: Page size.
        cursor: Value from a previous page, or blank.

    Returns:
        The series, the next cursor, and the number of series that match.

    Raises:
        ValueError: The cursor is not valid.
    """
    after = decode_series_cursor(cursor) if cursor else ""
    wanted = series_key(query)
    if query.strip() and not wanted:
        return [], None, 0
    matching = [Event.series_key != ""]
    if wanted:
        matching.append(Event.series_key.contains(wanted, autoescape=True))
    total = session.scalar(select(func.count(Event.series_key.distinct())).where(*matching)) or 0
    keys = session.scalars(
        select(Event.series_key)
        .where(*matching, Event.series_key > after)
        .group_by(Event.series_key)
        .order_by(Event.series_key)
        .limit(limit + 1)
    ).all()
    page = keys[:limit]
    following = encode_series_cursor(page[-1]) if len(keys) > limit else None
    return _summaries(session, page), following, total


def _summaries(session: Session, keys: Sequence[str]) -> list[SeriesOut]:
    """Load the editions of the keys and describe each series."""
    grouped: dict[str, list[Event]] = {key: [] for key in keys}
    rows = session.scalars(
        select(Event).where(Event.series_key.in_(keys)).order_by(Event.start_date, Event.id)
    )
    for row in rows:
        grouped[row.series_key].append(row)
    return [_summary(key, events) for key, events in grouped.items()]


def _summary(key: str, events: list[Event]) -> SeriesOut:
    """Describe one series from its editions, oldest first."""
    latest = events[-1]
    years = [event.edition_year for event in events]
    return SeriesOut(
        series_key=key,
        name=latest.name,
        editions=len(events),
        first_year=min(years),
        last_year=max(years),
        municipalities=sorted({event.municipality for event in events if event.municipality}),
        latest_event_id=str(latest.id),
        latest_slug=latest.slug,
        latest_start_date=latest.start_date.isoformat(),
    )
