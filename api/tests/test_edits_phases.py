"""Phases and distances that cannot be stored are refused."""

import uuid
from datetime import UTC, datetime

import pytest
from editkit import CLOSES, crawled, edited
from sqlalchemy.orm import Session

from sports_api.edits import edit_event
from sports_api.models import Event
from sports_api.present import ApiError
from sports_api.schema_edit import EventEdit


def _phase(name: str, cents: int) -> dict[str, object]:
    """Return a phase that closes with the one of the source."""
    return {"phase_name": name, "closes_at": CLOSES.isoformat(), "price_cents": cents}


def _refused(session: Session, event: Event, distance: dict[str, object]) -> str:
    """Return the code of a refused edit."""
    with pytest.raises(ApiError) as caught:
        edited(session, event, {"distances": [distance]})
    session.rollback()
    return caught.value.code


def _first(session: Session, event: Event) -> str:
    """Return the id of the only distance."""
    (row,) = edited(session, event, {}).distances
    return str(row.id)


def test_wrong_distances_are_refused(session: Session) -> None:
    """A distance needs its event, a name, a length, and phases that can be told apart."""
    event = crawled(session)
    twice = [_phase("A", 1), _phase("A", 2)]
    assert _refused(session, event, {"id": str(uuid.uuid4())}) == "not_found"
    assert _refused(session, event, {"facts": {"name": "Só nome"}}) == "bad_distance"
    same: dict[str, object] = {"facts": {"name": "10 KM", "distance_km": 10}}
    assert _refused(session, event, same) == "duplicate_distance"
    assert _refused(session, event, {"id": _first(session, event), "phases": twice}) == "bad_phases"


@pytest.mark.parametrize(
    "times",
    [
        {"closes_at": "2027-05-01T22:00:00"},
        {"closes_at": "2027-05-01T22:00:00Z", "opens_at": "2027-04-01T22:00:00"},
        {"closes_at": "2027-05-01T22:00:00Z", "opens_at": "2027-06-01T22:00:00Z"},
    ],
)
def test_a_phase_needs_times_in_order(session: Session, times: dict[str, str]) -> None:
    """A time without a zone would move by an hour in summer."""
    event = crawled(session)
    phase = {"phase_name": "A", "price_cents": 1, **times}
    with pytest.raises(ValueError, match=r"time zone|closes before"):
        edited(session, event, {"distances": [{"phases": [phase]}]})


def test_a_phase_without_an_opening_time_keeps_the_stored_one(session: Session) -> None:
    """Correcting the price must not move when the phase opened."""
    event = crawled(session)
    (distance,) = edited(session, event, {}).distances
    (phase,) = distance.phases
    before = phase.opens_at
    patch: dict[str, object] = {
        "phase_name": phase.phase_name,
        "closes_at": CLOSES.isoformat(),
        "price_cents": 1234,
    }
    body: dict[str, object] = {"distances": [{"id": str(distance.id), "phases": [patch]}]}
    after = edited(session, event, body).distances[0].phases[0]
    assert (after.price_cents, after.opens_at) == (1234, before)


def test_a_new_phase_without_an_opening_time_opens_at_the_given_time(session: Session) -> None:
    """The clock is an argument, so the day of a test is its own."""
    event = crawled(session)
    (distance,) = edited(session, event, {}).distances
    now = datetime(2027, 2, 1, 9, 0, tzinfo=UTC)
    phases = [*(item.model_dump(mode="json") for item in distance.phases), _phase("Nova", 99)]
    body = EventEdit.model_validate({"distances": [{"id": str(distance.id), "phases": phases}]})
    edit_event(session, str(event.id), body, now)
    later = edited(session, event, {}).distances[0].phases
    assert {item.phase_name: item.opens_at for item in later}["Nova"] == now
    assert len(later) == 2
