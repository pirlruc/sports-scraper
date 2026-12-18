"""Daily status updates. A source can cancel; age completes; silence unconfirms."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import and_, or_, update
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
