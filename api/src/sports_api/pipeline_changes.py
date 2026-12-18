"""Event change detection and EventChange row emission."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from sports_api.models import Event, EventChange
from sports_api.pipeline_children import ChildChanges


@dataclass(frozen=True)
class EventSnapshot:
    """Fields monitored for downstream change notifications."""

    start_date: date
    status: str
    regulamento_url: str
    guia_do_atleta_url: str
    results_url: str
    news_url: str
    price_min_cents: int | None
    price_max_cents: int | None


def snapshot_event(event: Event) -> EventSnapshot:
    """Capture mutable fields before merging an update.

    Args:
        event: Existing Event ORM row.

    Returns:
        Frozen snapshot of tracked fields.
    """
    return EventSnapshot(
        start_date=event.start_date,
        status=event.status,
        regulamento_url=event.regulamento_url,
        guia_do_atleta_url=event.guia_do_atleta_url,
        results_url=event.results_url,
        news_url=event.news_url,
        price_min_cents=event.price_min_cents,
        price_max_cents=event.price_max_cents,
    )


def record_event_changes(
    session: Session,
    event: Event,
    before: EventSnapshot,
    child_changes: ChildChanges,
) -> None:
    """Persist ``EventChange`` rows for every meaningful delta.

    Args:
        session: Open database session.
        event: Updated Event ORM row.
        before: Snapshot taken before merge.
        child_changes: Signals from distance/window sync.
    """
    _check_field(
        session,
        event,
        "date_changed",
        before.start_date.isoformat(),
        event.start_date.isoformat(),
    )
    _check_field(session, event, "status_changed", before.status, event.status)
    _check_added(session, event, "regulamento_added", before.regulamento_url, event.regulamento_url)
    _check_added(session, event, "guia_added", before.guia_do_atleta_url, event.guia_do_atleta_url)
    _check_added(session, event, "news_posted", before.news_url, event.news_url)
    _check_added(
        session,
        event,
        "results_published",
        before.results_url,
        event.results_url or child_changes.results_published,
    )
    if child_changes.gpx_added:
        session.add(
            EventChange(
                event_id=event.id, change_type="gpx_added", new_value=child_changes.gpx_added
            )
        )
    if child_changes.price_updated and (
        before.price_min_cents != event.price_min_cents
        or before.price_max_cents != event.price_max_cents
    ):
        session.add(
            EventChange(
                event_id=event.id,
                change_type="price_tier_updated",
                old_value=f"{before.price_min_cents}-{before.price_max_cents}",
                new_value=f"{event.price_min_cents}-{event.price_max_cents}",
            )
        )


def _check_field(session: Session, event: Event, change_type: str, old: str, new: str) -> None:
    """Record a change when ``old != new``."""
    if old != new:
        session.add(
            EventChange(event_id=event.id, change_type=change_type, old_value=old, new_value=new)
        )


def _check_added(session: Session, event: Event, change_type: str, old: str, new: str) -> None:
    """Record a change when a document/link is newly populated."""
    if not old and new:
        session.add(EventChange(event_id=event.id, change_type=change_type, new_value=new))
