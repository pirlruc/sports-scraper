"""Daily status updates. A source can cancel; age completes; silence unconfirms."""

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, or_, update
from sqlalchemy.orm import Session

from sports_api.adapters import EventDraft
from sports_api.models import Event
from sports_api.schedule import lisbon_slot

_CANCELLED = re.compile(
    r"\b(?:evento|prova|corrida|trail|edição|edicao)\s+(?:foi\s+|está\s+)?cancelad[oa]\b"
)


def source_says_cancelled(draft: EventDraft) -> bool:
    """Return whether the page says the event was cancelled.

    Args:
        draft: Parsed event.

    Returns:
        True when the name contains ``cancelad``, or the description says the race
        itself is cancelled. Policy text about cancelled enrollments does not count.
    """
    if "cancelad" in draft.name.casefold():
        return True
    return _CANCELLED.search(draft.description.casefold()) is not None


def mark_calendar(session: Session, now: datetime, grace: timedelta = timedelta(days=3)) -> None:
    """Complete past events and unconfirm futures no source has listed for a while.

    Args:
        session: Open database session.
        now: Current clock.
        grace: How long an event may go unseen. Use more than two sync intervals.
    """
    clock = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
    today = clock.astimezone(UTC).date()
    cutoff = lisbon_slot(now) - grace
    past_event = or_(
        and_(Event.end_date.is_not(None), Event.end_date < today),
        and_(Event.end_date.is_(None), Event.start_date < today),
    )
    session.execute(
        update(Event).where(Event.status != "cancelled", past_event).values(status="completed")
    )
    session.execute(
        update(Event)
        .where(
            Event.status == "upcoming",
            Event.start_date > today,
            or_(Event.last_seen_at.is_(None), Event.last_seen_at < cutoff),
        )
        .values(status="unconfirmed")
    )
