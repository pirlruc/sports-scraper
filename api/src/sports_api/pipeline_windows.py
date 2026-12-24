"""Upsert multi-tier enrollment windows for a stored race distance."""

from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, WindowDraft
from sports_api.models import EnrollmentWindow, Event, RaceDistance


def _effective_windows(item: DistanceDraft) -> list[WindowDraft]:
    """Return multi-tier windows or synthesize one from legacy single-window fields."""
    if item.windows:
        return item.windows
    if item.price_cents is None or item.opens_at is None or item.closes_at is None:
        return []
    return [
        WindowDraft(
            phase_name=item.phase_name,
            opens_at=item.opens_at,
            closes_at=item.closes_at,
            price_cents=item.price_cents,
        )
    ]


def sync_windows(
    session: Session,
    event: Event,
    distance: RaceDistance,
    item: DistanceDraft,
    *,
    complete: bool = False,
) -> None:
    """Upsert the enrollment windows of a distance.

    A price the page does not state keeps the stored one.

    Args:
        session: Open database session.
        event: Parent event.
        distance: Stored race distance.
        item: Incoming distance draft.
        complete: The page is the only source and lists everything. Phases it dropped
            before they closed were renamed or withdrawn, so they are deleted.
    """
    stored = {
        row.phase_name: row
        for row in session.scalars(
            select(EnrollmentWindow).where(EnrollmentWindow.race_distance_id == distance.id)
        )
    }
    tiers = _effective_windows(item)
    for tier in tiers:
        window = stored.pop(tier.phase_name, None)
        if window is None:
            session.add(_new_window(event, distance, tier))
        else:
            _update_window(window, tier)
    if complete and item.windows:
        _drop_open(session, stored.values())


def add_first_windows(
    session: Session, event: Event, distance: RaceDistance, item: DistanceDraft
) -> None:
    """Add the phases of a document to a distance that has none.

    Args:
        session: Open database session.
        event: Parent event.
        distance: Stored race distance.
        item: What the document says about it.
    """
    stmt = select(EnrollmentWindow.id).where(EnrollmentWindow.race_distance_id == distance.id)
    if session.scalars(stmt).first() is None:
        sync_windows(session, event, distance, item)


def _new_window(event: Event, distance: RaceDistance, tier: WindowDraft) -> EnrollmentWindow:
    """Build the row of a phase not seen before."""
    return EnrollmentWindow(
        event_id=event.id,
        race_distance_id=distance.id,
        phase_name=tier.phase_name,
        opens_at=tier.opens_at or min(datetime.now(UTC), tier.closes_at),
        closes_at=tier.closes_at,
        price_cents=tier.price_cents,
        federated_price_cents=tier.federated_price_cents,
        insurance_cents=tier.insurance_cents,
    )


def _update_window(window: EnrollmentWindow, tier: WindowDraft) -> None:
    """Update a phase. Zero is a price, None is silence."""
    # A page can bring the end forward and not say when the phase began.
    window.opens_at = tier.opens_at or min(window.opens_at, tier.closes_at)
    window.closes_at = tier.closes_at
    window.price_cents = tier.price_cents
    if tier.federated_price_cents is not None:
        window.federated_price_cents = tier.federated_price_cents
    if tier.insurance_cents is not None:
        window.insurance_cents = tier.insurance_cents


def _drop_open(session: Session, windows: Iterable[EnrollmentWindow]) -> None:
    """Delete phases that have not closed. Closed ones are the price history."""
    now = datetime.now(UTC)
    for window in windows:
        if window.closes_at > now:
            session.delete(window)
