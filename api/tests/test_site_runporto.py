"""Runporto pages."""

from sports_api.adapters import RunportoAdapter
from tests.pages import saved

_CALENDAR = "https://www.runporto.com/pt/novidades/calendario-de-provas-2027/"


def test_runporto_event_list_leads_to_the_calendar() -> None:
    """The event list has no dates, which is not a parser problem."""
    adapter = RunportoAdapter()
    home = saved("runporto_calendar.html", "https://www.runporto.com/pt/eventos/")
    assert adapter.next_pages(home) == [_CALENDAR]
    assert adapter.discover(home) == []
    assert adapter.is_empty_calendar(home)
    assert not adapter.is_empty_calendar(saved("runporto_calendar.html", _CALENDAR))


def test_runporto_calendar_reads_place_and_lengths() -> None:
    """The last part of a line is the lengths, or the name of a stage."""
    adapter = RunportoAdapter()
    page = saved("runporto_calendar.html", _CALENDAR)
    drafts = adapter.discover(page)
    assert adapter.count_cards(page) == 4
    assert [(d.name, d.municipality) for d in drafts] == [
        ("Corrida Fictícia", "V. N. Gaia"),
        ("Desafio Kids - 1ª Etapa", "Porto"),
        ("Corrida Sem Local", ""),
    ]
    assert [race.distance_km for race in drafts[0].distances] == [10, 6]
