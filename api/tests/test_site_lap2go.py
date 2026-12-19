"""Lap2Go pages."""

from datetime import date

from sports_api.adapters import Lap2GoAdapter
from sports_api.httpclient import FetchResult
from tests.pages import prices, saved

_LIST = "https://lap2go.com/pt/event/list"
_EVENT = "https://lap2go.com/pt/event/ss-ficticia-2027"


def test_calendar_keeps_running_and_drops_other_sports() -> None:
    """Icons decide. A ticket-only event needs a running name."""
    adapter = Lap2GoAdapter()
    page = saved("lap2go_list.html", _LIST)
    drafts = adapter.discover(page)
    assert [(item.name, item.municipality, item.event_type) for item in drafts] == [
        ("São Silvestre Fictícia", "Praia Inventada, Setúbal", "road"),
        ("Trail da Calheta Fictícia", "Calheta, Madeira", "trail"),
    ]
    assert (drafts[0].source_url, drafts[0].start_date) == (_EVENT, date(2027, 1, 9))
    assert adapter.count_cards(page) == 6


def test_event_page_has_prices_per_phase() -> None:
    """The single length belongs to the main race. Age groups keep the regular price."""
    draft = Lap2GoAdapter().detail(saved("lap2go_event.html", _EVENT))
    assert draft is not None
    assert (draft.organizer_name, draft.end_date) == ("Clube Fictício", date(2027, 1, 10))
    assert draft.registration_url == f"{_EVENT}/inscricao.html"
    assert draft.regulamento_url == f"{_EVENT}/regulamento.html"
    assert [(race.name, race.distance_km) for race in draft.distances] == [("Corrida", 10)]
    assert prices(draft.distances[0]) == [
        (date(2026, 11, 23), date(2026, 12, 20), 1250),
        (date(2026, 12, 21), date(2027, 1, 5), 1500),
    ]


def test_event_page_with_several_lengths_and_no_table() -> None:
    """Lengths without a price table are named after themselves."""
    body = (
        '<div class="evento-single-details"><p itemprop="name" content="Corrida X"></p>'
        '<p itemprop="startDate" content="09/01/2027"></p>'
        '<p itemprop="description" content="Provas de 5 km e 10 km"></p></div>'
    )
    draft = Lap2GoAdapter().detail(FetchResult(_EVENT, 200, body.encode(), "", False))
    assert draft is not None
    assert [race.name for race in draft.distances] == ["5 km", "10 km"]
    assert (draft.registration_url, draft.organizer_name) == ("", "")
    assert Lap2GoAdapter().detail(FetchResult(_EVENT, 200, b"<html></html>", "", False)) is None
