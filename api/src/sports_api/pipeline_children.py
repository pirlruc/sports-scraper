"""Upsert distances and multi-tier enrollment windows with stable IDs."""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, WindowDraft
from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.textutil import distance_bucket, normalize_name
from sports_api.urls import safe_http_url


@dataclass(frozen=True)
class ChildChanges:
    """Signals detected while syncing child distances and windows."""

    gpx_added: str = ""
    price_updated: bool = False
    results_published: str = ""


def replace_children(
    session: Session, event: Event, draft_distances: list[DistanceDraft]
) -> ChildChanges:
    """Upsert distances stably by name or km tolerance and soft-deactivate removed ones.

    Args:
        session: Open database session.
        event: Stored event.
        draft_distances: Distances from the latest page.

    Returns:
        Detected child change signals.
    """
    if not draft_distances:
        return ChildChanges()
    existing = list(
        session.scalars(select(RaceDistance).where(RaceDistance.event_id == event.id)).all()
    )
    matched_ids: set[uuid.UUID] = set()
    gpx_added = ""
    price_updated = False
    results_published = ""
    for item in draft_distances:
        row, delta = _store_distance(session, event, item, existing, matched_ids)
        matched_ids.add(row.id)
        gpx_added = gpx_added or delta.gpx_added
        price_updated = price_updated or delta.price_updated
        results_published = results_published or delta.results_published
    for distance in existing:
        if distance.id not in matched_ids:
            distance.is_active = False
    return ChildChanges(
        gpx_added=gpx_added,
        price_updated=price_updated,
        results_published=results_published,
    )


def _find_match(
    item: DistanceDraft,
    existing: list[RaceDistance],
    matched_ids: set[uuid.UUID],
) -> RaceDistance | None:
    """Match an existing distance by normalized name or distance_km tolerance."""
    key = normalize_name(item.name)
    for row in existing:
        if row.id not in matched_ids and row.normalized_name == key:
            return row
    tol = max(0.5, 0.05 * item.distance_km)
    for row in existing:
        if row.id not in matched_ids and abs(row.distance_km - item.distance_km) <= tol:
            return row
    return None


def _store_distance(
    session: Session,
    event: Event,
    item: DistanceDraft,
    existing: list[RaceDistance],
    matched_ids: set[uuid.UUID],
) -> tuple[RaceDistance, ChildChanges]:
    """Insert or update a single distance and its enrollment windows."""
    distance = _find_match(item, existing, matched_ids)
    if distance is None:
        distance = _add_distance(session, event, item)
        price_changed = _sync_windows(session, event, distance, item)
        return distance, ChildChanges(price_updated=price_changed)
    old_gpx = distance.gpx_url
    old_results = distance.results_url
    _apply_distance_fields(distance, item)
    price_changed = _sync_windows(session, event, distance, item)
    return distance, ChildChanges(
        gpx_added=distance.gpx_url if not old_gpx and distance.gpx_url else "",
        price_updated=price_changed,
        results_published=(
            distance.results_url if not old_results and distance.results_url else ""
        ),
    )


def _apply_distance_fields(distance: RaceDistance, item: DistanceDraft) -> None:
    """Update all distance columns from the incoming draft."""
    distance.name = item.name
    distance.distance_km = item.distance_km
    distance.distance_bucket = distance_bucket(item.sub_discipline, item.distance_km)
    distance.sub_discipline = item.sub_discipline
    distance.elevation_gain_m = item.elevation_gain_m
    distance.elevation_loss_m = item.elevation_loss_m
    distance.max_altitude_m = item.max_altitude_m
    distance.surface_type = item.surface_type
    distance.start_datetime = item.start_datetime
    distance.cutoff_minutes = item.cutoff_minutes
    distance.aid_stations_count = item.aid_stations_count
    distance.gpx_url = safe_http_url(item.gpx_url) or distance.gpx_url
    distance.course_map_url = safe_http_url(item.course_map_url) or distance.course_map_url
    distance.itra_points = item.itra_points
    distance.utmb_index_category = item.utmb_index_category
    distance.max_participants = item.max_participants
    distance.spots_remaining = item.spots_remaining
    distance.results_url = safe_http_url(item.results_url) or distance.results_url
    distance.results_published_at = item.results_published_at or distance.results_published_at
    distance.is_active = True


def _add_distance(session: Session, event: Event, item: DistanceDraft) -> RaceDistance:
    """Create a new ``RaceDistance`` row."""
    distance = RaceDistance(
        event_id=event.id,
        name=item.name,
        normalized_name=normalize_name(item.name),
        sub_discipline=item.sub_discipline,
        distance_km=item.distance_km,
        distance_bucket=distance_bucket(item.sub_discipline, item.distance_km),
        elevation_gain_m=item.elevation_gain_m,
        elevation_loss_m=item.elevation_loss_m,
        max_altitude_m=item.max_altitude_m,
        surface_type=item.surface_type,
        start_datetime=item.start_datetime,
        cutoff_minutes=item.cutoff_minutes,
        aid_stations_count=item.aid_stations_count,
        gpx_url=safe_http_url(item.gpx_url),
        course_map_url=safe_http_url(item.course_map_url),
        itra_points=item.itra_points,
        utmb_index_category=item.utmb_index_category,
        max_participants=item.max_participants,
        spots_remaining=item.spots_remaining,
        results_url=safe_http_url(item.results_url),
        results_published_at=item.results_published_at,
        is_active=True,
    )
    session.add(distance)
    session.flush()
    return distance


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


def _sync_windows(
    session: Session, event: Event, distance: RaceDistance, item: DistanceDraft
) -> bool:
    """Upsert all enrollment windows for ``distance`` and report price changes."""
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
                    opens_at=tier.opens_at,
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
        window.opens_at = tier.opens_at
        window.closes_at = tier.closes_at
        window.price_cents = tier.price_cents
        window.federated_price_cents = tier.federated_price_cents
        window.insurance_cents = tier.insurance_cents
    return changed
