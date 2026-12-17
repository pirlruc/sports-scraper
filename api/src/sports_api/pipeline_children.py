"""Upsert distances and enrollment windows without deleting referenced rows."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft
from sports_api.models import EnrollmentWindow, Event, RaceDistance, RaceResult
from sports_api.textutil import distance_bucket, normalize_name


def replace_children(session: Session, event: Event, draft_distances: list[DistanceDraft]) -> None:
    """Upsert distances by name and drop only unused rows.

    Args:
        session: Open database session.
        event: Stored event.
        draft_distances: Distances from the latest page.
    """
    if not draft_distances:
        return
    kept = {_store_distance(session, event, item) for item in draft_distances}
    for distance in session.scalars(
        select(RaceDistance).where(RaceDistance.event_id == event.id)
    ).all():
        if distance.normalized_name in kept or _distance_has_results(session, distance.id):
            continue
        session.query(EnrollmentWindow).filter(
            EnrollmentWindow.race_distance_id == distance.id
        ).delete()
        session.delete(distance)


def _store_distance(session: Session, event: Event, item: DistanceDraft) -> str:
    """Store distance."""
    key = normalize_name(item.name)
    distance = session.scalars(
        select(RaceDistance).where(
            RaceDistance.event_id == event.id,
            RaceDistance.normalized_name == key,
        )
    ).first()
    if distance is None:
        _add_distance(session, event, item)
        return key
    distance.distance_km = item.distance_km
    distance.distance_bucket = distance_bucket(item.sub_discipline, item.distance_km)
    distance.sub_discipline = item.sub_discipline
    _upsert_window(session, event, distance, item)
    return key


def _upsert_window(
    session: Session, event: Event, distance: RaceDistance, item: DistanceDraft
) -> None:
    """Upsert window."""
    if item.price_cents is None or item.opens_at is None or item.closes_at is None:
        return
    window = session.scalars(
        select(EnrollmentWindow).where(
            EnrollmentWindow.race_distance_id == distance.id,
            EnrollmentWindow.phase_name == item.phase_name,
        )
    ).first()
    if window is None:
        session.add(
            EnrollmentWindow(
                event_id=event.id,
                race_distance_id=distance.id,
                phase_name=item.phase_name,
                opens_at=item.opens_at,
                closes_at=item.closes_at,
                price_cents=item.price_cents,
            ),
        )
        return
    window.opens_at = item.opens_at
    window.closes_at = item.closes_at
    window.price_cents = item.price_cents


def _distance_has_results(session: Session, distance_id: uuid.UUID) -> bool:
    """Distance has results."""
    stmt = select(RaceResult.id).where(RaceResult.race_distance_id == distance_id)
    return session.scalars(stmt).first() is not None


def _add_distance(session: Session, event: Event, item: DistanceDraft) -> None:
    """Add distance."""
    distance = RaceDistance(
        event_id=event.id,
        name=item.name,
        normalized_name=normalize_name(item.name),
        sub_discipline=item.sub_discipline,
        distance_km=item.distance_km,
        distance_bucket=distance_bucket(item.sub_discipline, item.distance_km),
        elevation_gain_m=item.elevation_gain_m,
        elevation_loss_m=item.elevation_loss_m,
        gpx_url=item.gpx_url,
        itra_points=item.itra_points,
        utmb_index_category=item.utmb_index_category,
        spots_remaining=item.spots_remaining,
    )
    session.add(distance)
    session.flush()
    if item.price_cents is None or item.opens_at is None or item.closes_at is None:
        return
    session.add(
        EnrollmentWindow(
            event_id=event.id,
            race_distance_id=distance.id,
            phase_name=item.phase_name,
            opens_at=item.opens_at,
            closes_at=item.closes_at,
            price_cents=item.price_cents,
        ),
    )
