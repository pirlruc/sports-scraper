"""Pages of the Coimbra association."""

from datetime import date

from sports_api.adapters import CoimbraAdapter
from tests.pages import saved


def test_coimbra_reads_both_card_layouts() -> None:
    """The place is labelled on the home page and last on the list."""
    adapter = CoimbraAdapter()
    page = saved("adac_list.html", "https://adac.pt/")
    trail, road = adapter.discover(page)
    assert adapter.count_cards(page) == 2
    assert (trail.municipality, trail.event_type) == ("Praia de Quiaios - Figueira da Foz", "trail")
    assert (road.municipality, road.start_date) == ("Camarneira", date(2026, 12, 19))


def test_coimbra_event_names_the_municipality() -> None:
    """The page has the municipality. The contact is not kept."""
    adapter = CoimbraAdapter()
    draft = adapter.detail(saved("adac_event.html", "https://adac.pt/calendario/corrida-ficticia/"))
    assert draft is not None
    assert (draft.municipality, draft.organizer_name) == ("Cantanhede", "Clube Fictício")
    assert draft.registration_url == "https://inscricoes.example.test/evento/1"
    assert adapter.detail(saved("aaporto.html", "https://adac.pt/x/")) is None
