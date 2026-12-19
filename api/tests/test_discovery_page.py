"""What search discovery accepts from an unknown page, and why it turns pages down."""

from datetime import date

import pytest

from sports_api.adapters_discovery import DiscoveryAdapter
from sports_api.discovery_page import Verdict, verify
from sports_api.httpclient import FetchResult

TODAY = date(2027, 1, 10)


def _read(body: str, url: str = "https://trilhos.example.pt/prova", minimum: int = 6) -> Verdict:
    """Judge a page with the given body."""
    page = FetchResult(url, 200, f"<html><body>{body}</body></html>".encode(), "", False)
    return verify(page, TODAY, minimum)


WRITTEN = """<h1>Trail de Vila do Conde</h1><p>Publicado a 12 de janeiro de 2027</p>
<p>Data: 14 de março de 2027</p><p>Trail Longo - 20 km</p>
<a href="/inscricoes">Inscrições até 1 de março de 2027</a>
<a href="/reg.pdf">Regulamento</a><p>Organização: Nome Fictício</p>"""
REG = '<a href="/r">Regulamento</a>'
LD = (
    '<script type="application/ld+json">{"@type":"Event","name":"Corrida %s",'
    '"startDate":"%s","location":{"name":"Faro"}}</script>'
)


def test_a_written_page_gives_one_race_without_people() -> None:
    """The race day is the labelled one, not the publication or the deadline."""
    draft = _read(WRITTEN).draft
    assert draft is not None
    assert (draft.start_date, draft.municipality) == (date(2027, 3, 14), "Vila do Conde")
    assert [item.distance_km for item in draft.distances] == [20]
    assert draft.regulamento_url == "https://trilhos.example.pt/reg.pdf"
    assert (draft.organizer_name, draft.description) == ("", "")
    assert draft.external_id.endswith(":2027")


def test_structured_data_comes_before_the_text() -> None:
    """The address stays the one that was read, whatever the data claims."""
    draft = _read(LD % ("do Sol", "2027-05-01") + "<p>A prova foi cancelada.</p> 10 km").draft
    assert draft is not None
    assert (draft.start_date, draft.municipality) == (date(2027, 5, 1), "Faro")
    assert draft.official_url == "https://trilhos.example.pt/prova"
    assert draft.description == "prova cancelada"


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (LD % ("A", "2027-05-01") + LD % ("B", "2027-06-01"), "listing"),
        (LD % ("do Sol", "2026-05-01"), "past"),
        (LD % ("de BTT", "2027-05-01"), "not_race"),
        ("<h1>Corrida de Faro</h1><p>12/03/2027</p><p>19/03/2027</p>", "ambiguous_date"),
        ("<h1>Corrida de Faro</h1><p>Em breve</p>", "no_date"),
        ("<h1>Corrida de Faro</h1><p>Data: 12/03/2026</p><p>19/03/2027</p>", "past"),
        ("<h1>Corrida do Sol</h1><p>Data: 12/03/2027</p>", "no_municipality"),
        ("<h1>Noite de Fado</h1><p>Data: 12/03/2027</p>", "not_race"),
        ("<h1>Corrida de Faro</h1><p>Data: 12/03/2027</p>", "low_confidence"),
    ],
)
def test_pages_that_are_turned_down(body: str, reason: str) -> None:
    """Every reason has a code that the operator page counts."""
    assert _read(body) == Verdict(reason=reason)


def test_a_town_that_also_exists_abroad() -> None:
    """Prices in reais say Brazil, unless the page also says Portugal."""
    body = "<h1>Corrida de Santarém</h1><p>Data: 12/03/2027</p><p>R$ 50</p>"
    assert _read(body, "https://corrida.example.com/").reason == "foreign"
    both = f"{body}<p>Brasil +55 Portugal +351</p><p>Corrida - 10 km</p>" + REG
    assert _read(both, "https://corrida.example.com/").draft is not None


def test_the_threshold_is_inclusive_and_files_are_not_pages() -> None:
    """The same page passes at its score and fails one point above."""
    body = "<h1>Corrida de Faro</h1><p>Data: 12/03/2027</p><p>Corrida - 10 km</p>"
    assert _read(body, minimum=5).draft is not None
    assert _read(body, minimum=6).reason == "low_confidence"
    page = FetchResult("https://example.pt/a", 200, b"%PDF-1.7 <a>", "", False)
    assert verify(page, TODAY, 6).reason == "not_html"
    assert DiscoveryAdapter(minimum=1).discover(page) == []
