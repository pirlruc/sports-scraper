"""What a source may correct on a stored event."""

from sqlalchemy.orm import Session

from sports_api.adapters import TrilhoPerdidoAdapter
from sports_api.models import Event
from sports_api.pipeline import upsert_event
from tests.crawlkit import listed
from tests.pages import saved


def test_the_only_source_corrects_name_type_and_place(session: Session) -> None:
    """Names stored by an older parser are repaired. The address stays."""
    old = listed(0)
    old.name = "20 dez 2026 Alfa Trail Running Faro"
    event = upsert_event(session, old)
    slug = event.slug
    fixed = listed(0)
    fixed.name, fixed.event_type, fixed.municipality = "ALFA DO MONTE", "walk", "Baltar, Paredes"
    assert upsert_event(session, fixed).id == event.id
    assert (event.name, event.event_type, event.slug) == ("Alfa do Monte", "walk", slug)
    assert (event.municipality, event.district, event.region) == ("Paredes", "Porto", "mainland")
    assert "running" not in event.search_text


def test_two_sources_keep_the_stored_name(session: Session) -> None:
    """With a second source, neither one may rename the race."""
    event = upsert_event(session, listed(0))
    second = listed(0)
    second.source_id, second.external_id, second.name = "xistarca", "x", "Alfa!"
    assert upsert_event(session, second).id == event.id
    assert session.query(Event).one().name == "Alfa"


def test_a_phase_without_a_start_opens_when_first_seen(session: Session) -> None:
    """The stored start does not move on later visits."""
    adapter = TrilhoPerdidoAdapter()
    url = "https://www.trilhoperdido.com/evento/Trail-Ficticio-2027"

    def visit() -> Event:
        """Store the saved event page."""
        draft = adapter.detail(saved("trilhoperdido_event.html", url))
        assert draft is not None
        return upsert_event(session, draft)

    event = visit()
    session.flush()
    first = {window.id: window.opens_at for window in event.windows}
    assert all(window.opens_at <= window.closes_at for window in event.windows)
    visit()
    assert {window.id: window.opens_at for window in event.windows} == first
