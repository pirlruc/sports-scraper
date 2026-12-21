"""An operator corrects distances and their phases."""

from sqlalchemy.orm import Session

from sports_api.llm_merge import apply_llm_extraction
from sports_api.llm_schema import LlmExtractionOut
from sports_api.models import Event
from sports_api.pipeline_changes import tracked
from sports_api.schema_edit_out import EventEditOut
from tests.editkit import CLOSES, crawled, draft, edited


def _phase(name: str, cents: int) -> dict[str, object]:
    """Return a phase that closes with the one of the source."""
    return {"phase_name": name, "closes_at": CLOSES.isoformat(), "price_cents": cents}


def _first(session: Session, event: Event) -> str:
    """Return the id of the only distance."""
    (row,) = edited(session, event, {}).distances
    return str(row.id)


def _after_crawl(session: Session, event: Event, price: int = 1000) -> EventEditOut:
    """Read the event after the source said its thing again."""
    crawled(session, draft(price=price))
    session.expire_all()
    return edited(session, event, {})


def test_a_corrected_distance_is_left_alone(session: Session) -> None:
    """A renamed distance is not added again, and its phases and price stay."""
    event = crawled(session)
    facts = {"name": "Corrida Principal", "distance_km": 12.5, "elevation_gain_m": 90}
    phases = [_phase("Fase 1", 1500), _phase("Final", 2000)]
    change = {"id": _first(session, event), "facts": facts, "phases": phases}
    edited(session, event, {"distances": [change]})
    (row,) = _after_crawl(session, event, price=700).distances
    assert (row.is_locked, row.facts.name, row.facts.distance_km) == (
        True,
        "Corrida Principal",
        12.5,
    )
    assert sorted(phase.price_cents for phase in row.phases) == [1500, 2000]
    session.refresh(event)
    assert (event.price_min_cents, event.price_max_cents) == (1500, 2000)


def test_a_removed_phase_and_distance_stay_away(session: Session) -> None:
    """The source lists both again at every crawl."""
    event = crawled(session)
    ident = _first(session, event)
    change = {"id": ident, "facts": {"is_active": False}, "phases": []}
    edited(session, event, {"distances": [change]})
    (row,) = _after_crawl(session, event).distances
    assert (row.facts.is_active, row.phases) == (False, [])


def test_a_phase_that_a_source_drops_is_put_back(session: Session) -> None:
    """A sole source deletes the phases it no longer lists, but not locked ones."""
    event = crawled(session)
    change = {"id": _first(session, event), "phases": [_phase("Minha", 900)]}
    before = edited(session, event, {"distances": [change]}).distances[0].phases
    assert _after_crawl(session, event).distances[0].phases == before


def test_an_added_distance_stays(session: Session) -> None:
    """The calendar lists every distance it knows, and this one is not among them."""
    event = crawled(session)
    walk = {"name": "Caminhada", "distance_km": 5, "sub_discipline": "walk"}
    edited(session, event, {"distances": [{"facts": walk, "phases": [_phase("Única", 500)]}]})
    out = _after_crawl(session, event)
    assert [(row.facts.name, row.facts.is_active) for row in out.distances] == [
        ("Caminhada", True),
        ("10 km", True),
    ]
    session.refresh(event)
    assert (event.price_min_cents, event.price_max_cents) == (500, 1000)


def test_an_unlocked_distance_follows_the_source(session: Session) -> None:
    """The next crawl writes its own length and price."""
    event = crawled(session)
    ident = _first(session, event)
    edited(session, event, {"distances": [{"id": ident, "facts": {"distance_km": 12}}]})
    edited(session, event, {"distances": [{"id": ident, "unlock": True}]})
    (row,) = _after_crawl(session, event, price=800).distances
    assert (row.is_locked, row.facts.distance_km) == (False, 10)
    assert [phase.price_cents for phase in row.phases] == [800]


def test_a_model_does_not_change_a_corrected_distance(session: Session) -> None:
    """A gap that the operator left open stays open."""
    event = crawled(session)
    edited(session, event, {"distances": [{"id": _first(session, event), "phases": []}]})
    said = {"name": "10 km", "distance_km": 10, "elevation_gain_m": 300}
    answer = LlmExtractionOut.model_validate({"distances": [said]})
    with tracked(session, event):
        apply_llm_extraction(session, event, answer)
    session.commit()
    (row,) = edited(session, event, {}).distances
    assert (row.facts.elevation_gain_m, row.phases) == (None, [])
