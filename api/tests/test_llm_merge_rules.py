"""What the model says fills gaps, and survives the next crawl."""

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.llm_merge import apply_llm_extraction
from sports_api.llm_schema import LlmExtractionOut
from sports_api.llm_wire import Json
from sports_api.models import EnrollmentWindow, Event, RaceDistance
from sports_api.pipeline import upsert_event
from tests.test_pipeline import _draft

LISBON = ZoneInfo("Europe/Lisbon")


def _phase(cents: int, closes: str = "2026-05-01", **more: Json) -> dict[str, Json]:
    """Return a phase as a model writes it."""
    return {"phase_name": "Fase 1", "closes_at": closes, "price_cents": cents, **more}


def _road(session: Session) -> Event:
    """Store a race of unknown type with one distance and no price."""
    draft = _draft("atrp")
    draft.name, draft.event_type, draft.sub_discipline = "Prova Ficticia", "road", "road"
    draft.distances[0].name, draft.distances[0].distance_km = "10 km", 10
    draft.distances[0].sub_discipline, draft.distances[0].price_cents = "road", None
    return upsert_event(session, draft)


def _say(session: Session, event: Event, **answer: Json) -> None:
    """Apply an answer of the model."""
    apply_llm_extraction(session, event, LlmExtractionOut.model_validate(answer))
    session.flush()


def test_a_summary_distance_grows_into_the_three_of_the_regulations(session: Session) -> None:
    """The stored one keeps its values, and all three have a price."""
    event = _road(session)
    _say(
        session,
        event,
        distances=[
            {"name": "Corrida", "distance_km": 10.3, "windows": [_phase(1200)]},
            {"name": "Meia", "distance_km": 21.1, "windows": [_phase(2000)]},
            {"name": "Caminhada", "distance_km": 10, "sub_discipline": "walk"},
            {"name": "Meia", "distance_km": 21.1},
        ],
    )
    rows = session.scalars(select(RaceDistance).order_by(RaceDistance.name)).all()
    assert [(row.name, row.distance_km, row.sub_discipline) for row in rows] == [
        ("10 km", 10, "road"),
        ("Caminhada", 10, "walk"),
        ("Meia", 21.1, "road"),
    ]
    prices = session.scalars(select(EnrollmentWindow.price_cents)).all()
    assert sorted(prices) == [1200, 2000]
    assert (event.price_min_cents, event.price_max_cents) == (1200, 2000)


def test_stored_prices_are_not_replaced(session: Session) -> None:
    """The timing site knows the price better than the regulations."""
    event = upsert_event(session, _draft("atrp"))
    _say(session, event, distances=[{"name": "Curto", "distance_km": 18, "windows": [_phase(9)]}])
    assert session.scalars(select(EnrollmentWindow.price_cents)).all() == [1500]
    assert event.price_min_cents == 1500


def test_a_type_survives_the_next_crawl(session: Session) -> None:
    """Only a race of unknown type gets one, and only a new name takes it away."""
    event = _road(session)
    _say(session, event, event_type="trail")
    assert (event.event_type, event.sub_discipline) == ("trail", "trail")
    _road(session)
    assert event.event_type == "trail"
    _say(session, event, event_type="walk")
    assert event.event_type == "trail"
    draft = _draft("atrp")
    draft.name, draft.event_type, draft.sub_discipline = "Corrida Ficticia", "road", "road"
    assert upsert_event(session, draft).event_type == "road"


def test_times_without_a_zone_are_lisbon_times() -> None:
    """A phase that closes on a day closes when it ends. A phase in reverse is dropped."""
    answer = LlmExtractionOut.model_validate(
        {
            "distances": [
                {
                    "name": f"{'Longa ' * 40}",
                    "distance_km": 5,
                    "windows": [
                        _phase(1, opens_at="2026-04-01T10:00:00"),
                        _phase(2, "2026-05-01T12:00:00"),
                        _phase(3, "2026-05-01T12:00:00Z"),
                        _phase(4, opens_at="2026-06-01T10:00:00"),
                    ],
                }
            ]
        }
    )
    (distance,) = answer.distances
    assert len(distance.name) <= 120
    assert [window.price_cents for window in distance.windows] == [1, 2, 3]
    first, second, third = distance.windows
    assert first.opens_at == datetime(2026, 4, 1, 10, tzinfo=LISBON)
    assert first.closes_at == datetime(2026, 5, 1, 23, 59, 59, tzinfo=LISBON)
    assert second.closes_at.utcoffset() != third.closes_at.utcoffset()
