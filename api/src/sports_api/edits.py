"""Corrections of an event by an operator."""

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from sports_api.circuits import typed_circuits
from sports_api.editions import edition_and_key
from sports_api.gazetteer import fill_missing
from sports_api.locks import LOCKS, SINGLE_LOCKS, locks_of, stored_span
from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.pipeline_changes import tracked
from sports_api.pipeline_merge import coords_precision
from sports_api.places import find_municipality, region_of
from sports_api.present import ApiError, _event_or_404
from sports_api.schema_edit import DistanceEdit, EventEdit, EventFactsEdit, PhaseEdit
from sports_api.schema_edit_out import (
    DistanceEditOut,
    DistanceFacts,
    EventEditOut,
    EventFacts,
    PhaseFacts,
)
from sports_api.submissions import _reject_pii
from sports_api.textutil import distance_bucket, normalize_name
from sports_api.urls import require_http_url

_WAIT = "3s"


def editable(session: Session, event_id: str) -> EventEditOut:
    """Return what an operator can correct on an event.

    Args:
        session: Open database session.
        event_id: Id or slug.

    Returns:
        The stored values and which of them are locked.
    """
    event = _event_or_404(session, event_id)
    distances = session.scalars(
        select(RaceDistance)
        .where(RaceDistance.event_id == event.id)
        .order_by(RaceDistance.is_active.desc(), RaceDistance.distance_km, RaceDistance.id)
    )
    return EventEditOut(
        id=event.id,
        slug=event.slug,
        locked_fields=sorted(event.locked_fields),
        facts=EventFacts.model_validate(event),
        distances=[
            DistanceEditOut(
                id=row.id,
                is_locked=row.is_locked,
                facts=DistanceFacts.model_validate(row),
                phases=[PhaseFacts.model_validate(phase) for phase in _phases(session, row.id)],
            )
            for row in distances
        ],
    )


def _phases(session: Session, distance_id: uuid.UUID) -> list[EnrollmentWindow]:
    """Load the phases of a distance in the order in which they close."""
    stmt = select(EnrollmentWindow).where(EnrollmentWindow.race_distance_id == distance_id)
    return list(session.scalars(stmt.order_by(EnrollmentWindow.closes_at, EnrollmentWindow.id)))


def edit_event(
    session: Session, event_id: str, body: EventEdit, now: datetime | None = None
) -> EventEditOut:
    """Correct an event, and lock what was corrected against the sources.

    Args:
        session: Open database session. It is committed.
        event_id: Id or slug. The slug does not change with the name.
        body: The corrections.
        now: Clock for a new phase that gives no opening time. The current time when omitted.

    Returns:
        The event after the edit.

    Raises:
        ApiError: The event does not exist, a value is not valid, another event has this
            name, day, and town, or a crawl is writing this event.
    """
    event = _event_or_404(session, event_id)
    session.execute(select(func.set_config("lock_timeout", _WAIT, True)))
    try:
        with tracked(session, event, by_operator=True):
            _edit_facts(event, body)
            for item in body.distances:
                _edit_distance(session, event, item, now or datetime.now(UTC))
            if body.distances:
                event.price_min_cents, event.price_max_cents = stored_span(session, event.id)
        session.commit()
    except OperationalError as exc:
        session.rollback()
        raise ApiError(409, "event_busy", "a crawl is writing this event, try again") from exc
    except IntegrityError as exc:
        session.rollback()
        raise ApiError(409, "duplicate_event", "an event has this name, day, and town") from exc
    return editable(session, str(event.id))


def _edit_facts(event: Event, body: EventEdit) -> None:
    """Write the corrected facts, and what follows from them."""
    given = body.facts.model_fields_set
    _write(event, body.facts, given.intersection(SINGLE_LOCKS))
    if "circuits" in given:
        event.circuits = typed_circuits(_clean("circuits", name) for name in body.facts.circuits)
    if "name" in given:
        _rename(event, body.facts.name)
    if given.intersection(LOCKS["event_type"]):
        _retype(event, body.facts, given)
    if given.intersection(LOCKS["place"]):
        _write(event, body.facts, given.intersection(LOCKS["place"]))
        _settle_place(event)
    if given.intersection(LOCKS["dates"]):
        _move(event, body.facts, given)
    said = f"{event.name} {event.municipality} {event.district} {event.organizer_name}"
    words = [*event.search_text.split(), *normalize_name(said).split()]
    event.search_text = " ".join(dict.fromkeys(words))
    held = {*event.locked_fields, *locks_of(given)}
    event.locked_fields = sorted(held.difference(body.unlock))


def _write(row: object, facts: BaseModel, names: Iterable[str]) -> None:
    """Copy corrected values. A link must be one, and a text must not hold contacts."""
    for name in sorted(names):
        value: object = getattr(facts, name)
        if isinstance(value, str):
            value = _clean(name, value)
        setattr(row, name, value)


def _clean(name: str, value: str) -> str:
    """Return a text or a link that can be published."""
    if name.endswith("_url"):
        return require_http_url(value, name, ApiError)
    _reject_pii(value, name)
    return value.strip()


def _rename(event: Event, name: str) -> None:
    """Give an event its name, and the key that joins its editions."""
    event.name, event.display_name = _clean("name", name), ""
    if len(event.name) < 3:
        raise ApiError(400, "bad_name", "name must be 3..300 characters")
    event.normalized_name = normalize_name(event.name)
    _, event.series_key = edition_and_key(event.name)


def _retype(event: Event, facts: EventFactsEdit, given: set[str]) -> None:
    """Set the type. Without a sub-discipline it is the type itself."""
    if "event_type" in given:
        event.event_type = event.sub_discipline = facts.event_type
    if "sub_discipline" in given:
        event.sub_discipline = facts.sub_discipline


def _settle_place(event: Event) -> None:
    """Use the official names of a known municipality, and put the event on the map there."""
    region = event.region if event.region != "mainland" else ""
    place = find_municipality(event.municipality, region)
    if place is not None:
        event.municipality, event.district = place.name, place.district
        event.region = region_of(place.district)
    event.district, event.latitude, event.longitude = fill_missing(
        event.district, None, None, event.municipality
    )
    event.coords_precision = coords_precision(False, event.latitude, event.longitude)


def _move(event: Event, facts: EventFactsEdit, given: set[str]) -> None:
    """Move an event. A new first day alone keeps how many days the event lasts."""
    length = (event.end_date or event.start_date) - event.start_date
    if "start_date" in given:
        event.start_date = facts.start_date
        event.end_date = facts.start_date + length
    if "end_date" in given:
        event.end_date = facts.end_date or event.start_date
    if event.end_date is not None and event.end_date < event.start_date:
        raise ApiError(400, "bad_dates", "end_date cannot precede start_date")
    event.edition_year = event.start_date.year


def _edit_distance(session: Session, event: Event, item: DistanceEdit, now: datetime) -> None:
    """Correct or add one distance, and lock it."""
    given = item.facts.model_fields_set
    row = _new_distance(session, event, item) if item.id is None else _known(session, event, item)
    _write(row, item.facts, given)
    if "name" in given:
        row.display_name = ""
    row.distance_bucket = distance_bucket(row.sub_discipline, row.distance_km)
    row.is_locked = not item.unlock
    session.flush()
    if item.phases is not None:
        _replace_phases(session, row, item.phases, now)


def _known(session: Session, event: Event, item: DistanceEdit) -> RaceDistance:
    """Load a distance of the event."""
    row = session.get(RaceDistance, item.id)
    if row is None or row.event_id != event.id:
        raise ApiError(404, "not_found", "distance was not found")
    return row


def _new_distance(session: Session, event: Event, item: DistanceEdit) -> RaceDistance:
    """Start a distance. Its first name is the key by which a source finds it later."""
    if not {"name", "distance_km"} <= item.facts.model_fields_set:
        raise ApiError(400, "bad_distance", "a new distance needs a name and a length")
    key = normalize_name(item.facts.name)
    taken = select(RaceDistance.id).where(
        RaceDistance.event_id == event.id, RaceDistance.normalized_name == key
    )
    if session.scalars(taken).first() is not None:
        raise ApiError(409, "duplicate_distance", "the event has a distance with this name")
    row = RaceDistance(
        event_id=event.id,
        name=item.facts.name,
        normalized_name=key,
        distance_km=item.facts.distance_km,
        sub_discipline=event.sub_discipline or event.event_type,
    )
    session.add(row)
    return row


def _stored_opening(phase: EnrollmentWindow | None, now: datetime) -> datetime:
    """Return the opening time of a stored phase, or now for a new one."""
    return now if phase is None else phase.opens_at


def _fill_phase(phase: EnrollmentWindow, item: PhaseEdit, opens_at: datetime) -> None:
    """Copy the values of an edited phase. A phase never opens after it closes."""
    phase.phase_name = item.phase_name
    phase.opens_at = min(opens_at, item.closes_at)
    phase.closes_at = item.closes_at
    phase.price_cents = item.price_cents
    phase.federated_price_cents = item.federated_price_cents
    phase.insurance_cents = item.insurance_cents


def _replace_phases(
    session: Session, row: RaceDistance, phases: list[PhaseEdit], now: datetime
) -> None:
    """Store exactly these phases. One that keeps its name keeps its id.

    A phase that gives no opening time keeps the stored one, so a correction of the price does
    not move it. A new phase without one opens now, or when it closes if that is earlier.
    """
    stored = {phase.phase_name: phase for phase in _phases(session, row.id)}
    if len({phase.phase_name for phase in phases}) < len(phases):
        raise ApiError(400, "bad_phases", "two phases of a distance have one name")
    for item in phases:
        phase = stored.pop(item.phase_name, None)
        opens_at = item.opens_at or _stored_opening(phase, now)
        if phase is None:
            phase = EnrollmentWindow(event_id=row.event_id, race_distance_id=row.id)
            session.add(phase)
        _reject_pii(item.phase_name, "phase_name")
        _fill_phase(phase, item, opens_at)
    for gone in stored.values():
        session.delete(gone)
