"""Phases and distances that cannot be stored are refused."""

import uuid

import pytest
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.present import ApiError
from tests.editkit import CLOSES, crawled, edited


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
