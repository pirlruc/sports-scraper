"""Daily status updates. A source can cancel; age completes; silence unconfirms."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters import EventDraft
from sports_api.models import Event
from sports_api.schedule import lisbon_slot


def source_says_cancelled(draft: EventDraft) -> bool:
    """Return whether the page says the event was cancelled.

    Args:
        draft: Parsed event.

    Returns:
        True when the name or description contains ``cancelad``.
    """
    text = f"{draft.name} {draft.description}".casefold()
    return "cancelad" in text


def mark_calendar(session: Session, now: datetime) -> None:
    """Complete past events and unconfirm futures missed for three mornings.

    Args:
        session: Open database session.
        now: Current clock.
    """
    clock = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
    today = clock.astimezone(UTC).date()
    cutoff = lisbon_slot(now) - timedelta(days=3)
    for event in session.scalars(select(Event)).all():
        _mark_one(event, today, cutoff)


def _mark_one(event: Event, today: date, cutoff: datetime) -> None:
    """Mark one."""
    if event.status == "cancelled":
        return
    end = event.end_date or event.start_date
    if end < today:
        event.status = "completed"
        return
    seen = event.last_seen_at
    if event.start_date > today and (seen is None or seen < cutoff):
        event.status = "unconfirmed"
