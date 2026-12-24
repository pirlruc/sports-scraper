"""The race page of Portugal Running, with an invented race."""

from datetime import date
from pathlib import Path

from sports_api.adapters_eventon import PortugalRunningAdapter
from sports_api.httpclient import FetchResult

_EVENT = Path(__file__).parent / "fixtures" / "eventon_event.html"


def _page(body: bytes) -> FetchResult:
    """Build a page from bytes."""
    url = "https://www.portugalrunning.com/eventos/rota-do-cavalo-de-ferro/"
    return FetchResult(url, 200, body, "", False)


def test_reads_the_offers_of_an_event_without_their_price() -> None:
    """The structured price ignores the phases, so storing it would be a wrong claim."""
    adapter = PortugalRunningAdapter(enabled=True)
    draft = adapter.detail(_page(_EVENT.read_bytes()))
    assert draft is not None
    assert [(race.name, race.distance_km) for race in draft.distances] == [
        ("Trail Curto", 12.0),
        ("Caminhada", 8.0),
    ]
    assert all(race.price_cents is None and not race.windows for race in draft.distances)
    assert draft.registration_url == "https://inscricoes.example.test/rota"
    assert draft.regulamento_url == "https://docs.example.test/regulamento.pdf"
    assert draft.end_date == date(2027, 2, 21)


def test_falls_back_to_the_text_of_the_page() -> None:
    """A page without structured data is still read. One without a day is no event."""
    adapter = PortugalRunningAdapter(enabled=True)
    text = adapter.detail(_page(b"<main><h1>Trail 9 km</h1><p>12/09/2027</p></main>"))
    assert text is not None and text.start_date == date(2027, 9, 12)
    assert adapter.detail(_page(b"<main><h1>Trail</h1></main>")) is None
