"""Xistarca pages."""

from datetime import date

from sports_api.adapters import EventDraft, XistarcaAdapter
from sports_api.httpclient import FetchResult
from tests.pages import prices, saved


def test_calendar_has_place_and_lengths() -> None:
    """Cards give the race day, the municipality, and every length."""
    adapter = XistarcaAdapter()
    page = saved("xistarca_list.html", "https://xistarca.pt/eventos/")
    drafts = adapter.discover(page)
    assert (len(drafts), adapter.count_cards(page)) == (1, 2)
    assert (drafts[0].start_date, drafts[0].municipality) == (date(2026, 12, 19), "Montijo")
    assert [race.distance_km for race in drafts[0].distances] == [0.5, 5, 10]


def _event() -> EventDraft:
    """Parse the saved event page."""
    url = "https://xistarca.pt/eventos/trail-ficticio-2027/"
    draft = XistarcaAdapter().detail(saved("xistarca_event.html", url))
    assert draft is not None
    return draft


def test_event_page_has_its_header_fields() -> None:
    """The first place is the municipality, and the table lists every race."""
    draft = _event()
    assert draft.distances_complete
    assert (draft.start_date, draft.municipality) == (date(2027, 4, 10), "Torres Vedras")
    assert draft.registration_url == "https://inscricoes.example.test/trail"
    assert draft.regulamento_url == "https://xistarca.pt/wp-content/regulamento.pdf"


def test_event_page_prices_each_race() -> None:
    """Two races of the same length keep their own price."""
    ultra, relay, kids = _event().distances
    assert (ultra.name, relay.name, kids.distance_km) == ("Ultra Trail", "Estafeta Trail", 0.5)
    assert ultra.start_datetime is not None and kids.start_datetime is None
    assert prices(ultra) == [
        (None, date(2027, 1, 4), 2000),
        (date(2027, 1, 5), date(2027, 4, 10), 4500),
    ]
    assert prices(relay) == [(None, date(2027, 1, 4), 4000)]
    assert prices(kids) == []


def test_page_without_a_header_is_not_an_event() -> None:
    """A page without the date list gives nothing."""
    page = FetchResult("https://xistarca.pt/eventos/x", 200, b"<h1>Loja</h1>", "", False)
    assert XistarcaAdapter().detail(page) is None
