"""Upsert multi-tier enrollment windows for a stored race distance."""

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
    session: Session, event: Event, distance: RaceDistance, item: DistanceDraft
) -> bool:
    """Upsert all enrollment windows for a distance and report price changes.

    Args:
        session: Open database session.
        event: Parent event.
        distance: Stored race distance.
        item: Incoming distance draft.

    Returns:
        True when any enrollment window was inserted or changed price.
    """
    changed = False
    for tier in _effective_windows(item):
        window = session.scalars(
            select(EnrollmentWindow).where(
                EnrollmentWindow.race_distance_id == distance.id,
                EnrollmentWindow.phase_name == tier.phase_name,
            )
        ).first()
        if window is None:
            session.add(
                EnrollmentWindow(
                    event_id=event.id,
                    race_distance_id=distance.id,
                    phase_name=tier.phase_name,
                    opens_at=tier.opens_at or min(datetime.now(UTC), tier.closes_at),
                    closes_at=tier.closes_at,
                    price_cents=tier.price_cents,
                    federated_price_cents=tier.federated_price_cents,
                    insurance_cents=tier.insurance_cents,
                )
            )
            changed = True
            continue
        if window.price_cents != tier.price_cents:
            changed = True
        window.opens_at = tier.opens_at or window.opens_at
        window.closes_at = tier.closes_at
        window.price_cents = tier.price_cents
        window.federated_price_cents = tier.federated_price_cents
        window.insurance_cents = tier.insurance_cents
    return changed
