"""Two sources that disagree do not move a race back and forth on every crawl."""

from sqlalchemy.orm import Session
from test_change_tracking import LONG_AGO, settled
from test_pipeline import _draft

from sports_api.adapters import EventDraft
from sports_api.models import EventChange, RaceDistance
from sports_api.pipeline import upsert_event


def _other(cents: int) -> EventDraft:
    """Return what a second source says: another phase, price, name, and length."""
    draft = _draft("lap2go")
    (distance,) = draft.distances
    distance.name, distance.distance_km = "Trail Curto", 18.3
    distance.phase_name, distance.price_cents = "Tardia", cents
    return draft


def test_the_prices_are_those_of_both(session: Session) -> None:
    """The span covers every stored phase, in whatever order the sources are read."""
    event = settled(session, _draft("atrp"))
    for _crawl in range(2):
        upsert_event(session, _other(2000))
        assert (event.price_min_cents, event.price_max_cents) == (1500, 2000)
        upsert_event(session, _draft("atrp"))
        assert (event.price_min_cents, event.price_max_cents) == (1500, 2000)


def test_reading_both_again_reports_nothing(session: Session) -> None:
    """Neither the prices nor the name and the length of the distance move."""
    settled(session, _draft("atrp"))
    event = settled(session, _other(2000))
    session.query(EventChange).delete()
    session.commit()
    upsert_event(session, _draft("atrp"))
    upsert_event(session, _other(2000))
    session.commit()
    assert session.query(EventChange).count() == 0
    distance = session.query(RaceDistance).one()
    assert (distance.name, distance.distance_km) == ("Curto", 18)
    assert event.updated_at == LONG_AGO


def test_the_only_source_can_correct_a_distance(session: Session) -> None:
    """Nobody disagrees with it."""
    settled(session, _draft("atrp"))
    draft = _draft("atrp")
    draft.distances[0].name, draft.distances[0].distance_km = "Trail Curto", 18.3
    upsert_event(session, draft)
    distance = session.query(RaceDistance).one()
    assert (distance.name, distance.distance_km) == ("Trail Curto", 18.3)
