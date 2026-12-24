"""Upsert distances and multi-tier enrollment windows with stable IDs."""

import re
import uuid
from dataclasses import replace

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft
from sports_api.modalities import is_youth_name
from sports_api.models import Event, RaceDistance
from sports_api.pipeline_windows import sync_windows
from sports_api.textutil import distance_bucket, normalize_name
from sports_api.urls import safe_http_url

_WALK = "walk"
# "42 km" says less than a stored "Longo", so it does not rename it.
_BARE_LENGTH = re.compile(r"^\d+(?:[.,]\d+)?\s*km?$", re.IGNORECASE)


def replace_children(
    session: Session,
    event: Event,
    draft_distances: list[DistanceDraft],
    *,
    complete: bool = False,
) -> None:
    """Upsert distances stably by name or km tolerance.

    Stored distances that are missing from the draft are switched off only when
    the page lists every distance and no other source contributes to the event.

    Args:
        session: Open database session.
        event: Stored event.
        draft_distances: Distances from the latest page.
        complete: The page lists every distance of the event.
    """
    if not draft_distances:
        return
    existing = list(
        session.scalars(select(RaceDistance).where(RaceDistance.event_id == event.id)).all()
    )
    matched_ids: set[uuid.UUID] = set()
    used_names: set[str] = {row.normalized_name for row in existing}
    sole = complete and event.source_count <= 1
    for item in _unique_drafts(draft_distances):
        row = _store_distance(session, event, item, existing, matched_ids, used_names)
        sync_windows(session, event, row, item, complete=sole)
        matched_ids.add(row.id)
        used_names.add(row.normalized_name)
    if sole:
        _deactivate_unmatched(existing, matched_ids)


def add_unlisted(
    session: Session, event: Event, drafts: list[DistanceDraft]
) -> list[tuple[RaceDistance, DistanceDraft]]:
    """Add the distances that the event does not have. Stored ones are left alone.

    Args:
        session: Open database session.
        event: Stored event.
        drafts: Distances from a document. An empty sub-discipline means unknown.

    Returns:
        The stored distances that the document also has, with what it says about them.
    """
    stmt = select(RaceDistance).where(RaceDistance.event_id == event.id)
    free = list(session.scalars(stmt.order_by(RaceDistance.distance_km, RaceDistance.id)))
    used_names = {row.normalized_name for row in free}
    known: list[tuple[RaceDistance, DistanceDraft]] = []
    for item in _unique_drafts(drafts):
        row = match_stored(free, normalize_name(item.name), item.distance_km, item.sub_discipline)
        if row is None:
            _add_unlisted(session, event, item, used_names)
            continue
        free.remove(row)
        if row.is_active:
            known.append((row, item))
    return known


def _add_unlisted(
    session: Session, event: Event, item: DistanceDraft, used_names: set[str]
) -> None:
    """Add one distance with its phases. An unknown kind is the one of the event."""
    kind = item.sub_discipline or event.sub_discipline or event.event_type
    named = _ensure_unique_name(replace(item, sub_discipline=kind), used_names)
    added = _add_distance(session, event, named)
    used_names.add(added.normalized_name)
    sync_windows(session, event, added, named)


def match_stored(
    free: list[RaceDistance], key: str, distance_km: float, sub_discipline: str = ""
) -> RaceDistance | None:
    """Find a distance among the stored ones, by name and then by length.

    Args:
        free: Stored distances that are not taken yet.
        key: Normalized name.
        distance_km: Length.
        sub_discipline: Kind of race. Empty means unknown.

    Returns:
        The stored distance, or None.
    """
    for row in free:
        if row.normalized_name == key:
            return row
    near = max(0.5, 0.05 * distance_km)
    for row in free:
        # A walk is not a run of the same length.
        same_kind = (sub_discipline == _WALK) == (row.sub_discipline == _WALK)
        if (same_kind or not sub_discipline) and abs(row.distance_km - distance_km) <= near:
            return row
    return None


def _deactivate_unmatched(existing: list[RaceDistance], matched_ids: set[uuid.UUID]) -> None:
    """Soft-deactivate any stored distances not matched in the latest scrape."""
    for distance in existing:
        if distance.id not in matched_ids:
            distance.is_active = False


def _unique_drafts(draft_distances: list[DistanceDraft]) -> list[DistanceDraft]:
    """Deduplicate identical distances and disambiguate colliding normalized names."""
    seen_pairs: set[tuple[str, str]] = set()
    used_names: set[str] = set()
    unique: list[DistanceDraft] = []
    for item in draft_distances:
        pair = (normalize_name(item.name), item.sub_discipline)
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)
        candidate = _ensure_unique_name(item, used_names)
        used_names.add(normalize_name(candidate.name))
        unique.append(candidate)
    return unique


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
    used_names: set[str],
) -> RaceDistance:
    """Insert or update a single distance."""
    distance = _find_match(item, existing, matched_ids)
    if distance is None:
        item = _ensure_unique_name(item, used_names)
        distance = _add_distance(session, event, item)
        existing.append(distance)
        return distance
    _apply_distance_fields(distance, item, event)
    return distance


def _ensure_unique_name(item: DistanceDraft, used_names: set[str]) -> DistanceDraft:
    """Guarantee a newly inserted distance name does not collide with ``used_names``."""
    if normalize_name(item.name) not in used_names:
        return item
    candidate = f"{item.name} ({item.sub_discipline})"
    if normalize_name(candidate) not in used_names:
        return replace(item, name=candidate)
    suffix = 2
    while normalize_name(f"{item.name} {suffix}") in used_names:
        suffix += 1
    return replace(item, name=f"{item.name} {suffix}")


def _adopt_distance(distance: RaceDistance, item: DistanceDraft) -> None:
    """Follow the only source when it corrects the name, the length, or the kind."""
    if not _BARE_LENGTH.match(item.name):
        distance.name = item.name
    distance.distance_km = item.distance_km
    distance.distance_bucket = distance_bucket(item.sub_discipline, item.distance_km)
    distance.sub_discipline = item.sub_discipline


def _apply_distance_fields(distance: RaceDistance, item: DistanceDraft, event: Event) -> None:
    """Update a distance. A value the page does not state keeps the stored one."""
    if event.source_count <= 1:
        # Two sources that name a distance differently would rename it on every crawl.
        _adopt_distance(distance, item)
    if item.surface_type != "mixed":
        distance.surface_type = item.surface_type
    distance.is_youth = distance.is_youth or _is_youth(event.name, item)
    distance.start_datetime = item.start_datetime or distance.start_datetime
    distance.utmb_index_category = item.utmb_index_category or distance.utmb_index_category
    _apply_metrics(distance, item)
    _apply_links(distance, item)
    distance.is_active = True


def _is_youth(event_name: str, item: DistanceDraft) -> bool:
    """Return whether the race, or the whole event, is for children or juniors."""
    return item.is_youth or is_youth_name(item.name) or is_youth_name(event_name)


def _apply_metrics(distance: RaceDistance, item: DistanceDraft) -> None:
    """Update the numeric fields the draft states. Zero is a value, None is not."""
    distance.elevation_gain_m = _stated(item.elevation_gain_m, distance.elevation_gain_m)
    distance.elevation_loss_m = _stated(item.elevation_loss_m, distance.elevation_loss_m)
    distance.max_altitude_m = _stated(item.max_altitude_m, distance.max_altitude_m)
    distance.cutoff_minutes = _stated(item.cutoff_minutes, distance.cutoff_minutes)
    distance.aid_stations_count = _stated(item.aid_stations_count, distance.aid_stations_count)
    distance.itra_points = _stated(item.itra_points, distance.itra_points)
    distance.min_age = _stated(item.min_age, distance.min_age)
    distance.max_participants = _stated(item.max_participants, distance.max_participants)
    distance.spots_remaining = _stated(item.spots_remaining, distance.spots_remaining)


def _stated(incoming: int | None, stored: int | None) -> int | None:
    """Prefer the incoming number when the page states one."""
    return stored if incoming is None else incoming


def _apply_links(distance: RaceDistance, item: DistanceDraft) -> None:
    """Update links and the results date when the draft states them."""
    distance.gpx_url = safe_http_url(item.gpx_url) or distance.gpx_url
    distance.course_map_url = safe_http_url(item.course_map_url) or distance.course_map_url
    distance.results_url = safe_http_url(item.results_url) or distance.results_url
    distance.results_published_at = item.results_published_at or distance.results_published_at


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
        is_youth=_is_youth(event.name, item),
        min_age=item.min_age,
        spots_remaining=item.spots_remaining,
        results_url=safe_http_url(item.results_url),
        results_published_at=item.results_published_at,
        is_active=True,
    )
    session.add(distance)
    session.flush()
    return distance
