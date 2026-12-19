"""Daily status updates. A source can cancel; age completes; silence unconfirms."""

import re
from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from sports_api.adapters_types import EventDraft
from sports_api.models import Event, EventSource
from sports_api.pipeline_changes import set_status
from sports_api.schedule import lisbon_slot

_CANCELLED = re.compile(
    r"\b(?:evento|prova|corrida|trail|edição|edicao)\s+(?:foi\s+|está\s+)?cancelad[oa]\b"
)

_DISCOVERY_GRACE = timedelta(days=15)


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
    return text_says_cancelled(draft.description)


def text_says_cancelled(text: str) -> bool:
    """Return whether a text says that the race itself is cancelled.

    Args:
        text: Page text.

    Returns:
        True for phrases such as ``a prova foi cancelada``.
    """
    return _CANCELLED.search(text.casefold()) is not None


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
    set_status(session, "completed", and_(Event.status != "cancelled", past_event), clock)
    # Search discovery reads its pages once a week, so its races may be silent for longer.
    discovered = (
        select(EventSource.id)
        .where(EventSource.event_id == Event.id, EventSource.source_id == "search_discovery")
        .exists()
    )
    late = min(cutoff, lisbon_slot(now) - _DISCOVERY_GRACE)
    silent = or_(Event.last_seen_at < late, and_(~discovered, Event.last_seen_at < cutoff))
    # A race that an operator approved has no source, so nothing can fall silent about it.
    sourced = select(EventSource.id).where(EventSource.event_id == Event.id).exists()
    unseen = and_(
        Event.status == "upcoming",
        Event.start_date > today,
        sourced,
        or_(Event.last_seen_at.is_(None), silent),
    )
    set_status(session, "unconfirmed", unseen, clock)
