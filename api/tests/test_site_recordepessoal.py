"""Recorde Pessoal pages."""

from datetime import date

from sports_api.adapters import EventDraft, RecordePessoalAdapter
from tests.pages import prices, saved

_RECORDE = "https://www.recordepessoal.pt/eventos?pagina=-1&cat=trail"


def test_recorde_calendar_uses_the_category_and_skips_undated_cards() -> None:
    """The trail list marks its events as trail."""
    adapter = RecordePessoalAdapter()
    page = saved("recordepessoal_list.html", _RECORDE)
    draft = adapter.discover(page)[0]
    assert len(adapter.discover(page)) == 1
    assert adapter.count_cards(page) == 2
    assert (draft.municipality, draft.event_type) == ("Azabucho, Leiria", "trail")
    assert draft.source_url == "https://www.recordepessoal.pt/evento/trailficticio"


def _recorde_event() -> EventDraft:
    """Parse the saved event page."""
    url = "https://www.recordepessoal.pt/evento/icorrida"
    draft = RecordePessoalAdapter().detail(saved("recordepessoal_event.html", url))
    assert draft is not None
    return draft


def test_recorde_event_never_links_the_entrants() -> None:
    """The page labels the regulamento and the list of entrants with one class."""
    draft = _recorde_event()
    assert draft.regulamento_url == "https://docs.example.test/file/abc"
    assert draft.registration_url == "https://inscricoes.example.test/eventos/16/inscrever"


def test_recorde_event_reads_races_from_short_lines() -> None:
    """Prose about aid stations is ignored. The header start covers every race."""
    races = {race.name: race for race in _recorde_event().distances}
    assert {name: race.distance_km for name, race in races.items()} == {
        "Corrida Principal": 10,
        "Corrida Jovem": 0.8,
        "Caminhada": 5.5,
    }
    assert races["Caminhada"].sub_discipline == "walk"
    assert prices(races["Corrida Principal"]) == [(None, date(2027, 1, 4), 800)]
    assert all(race.start_datetime and race.start_datetime.hour == 15 for race in races.values())
