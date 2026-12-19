"""WeRun pages."""

from datetime import date

from sports_api.adapters import EventDraft, WerunAdapter
from sports_api.adapters_season import lisbon_today, upcoming_day
from sports_api.places import find_municipality
from tests.pages import prices, saved

_TODAY = date(2026, 12, 19)


def test_days_without_a_year_are_the_edition_on_sale() -> None:
    """A race of last month stays in this year. An older one is next year's."""
    assert upcoming_day("30", "Nov", _TODAY) == date(2026, 11, 30)
    assert upcoming_day("4", "10", _TODAY) == date(2027, 10, 4)
    assert upcoming_day("5", "Jan.", date(2027, 1, 10)) == date(2027, 1, 5)
    assert upcoming_day("31", "fevereiro", _TODAY) is None
    assert upcoming_day("1", "xyz", _TODAY) is None
    assert lisbon_today().year >= 2026


def test_werun_list_skips_triathlon_and_undated_cards() -> None:
    """The badge has a day and a month only."""
    adapter = WerunAdapter(lambda: _TODAY)
    page = saved("werun_list.html", "https://werun.pt/eventos/")
    (draft,) = adapter.discover(page)
    assert adapter.count_cards(page) == 3
    assert (draft.name, draft.start_date) == ("1ª Corrida Fictícia | Alhandra", date(2027, 1, 16))
    assert draft.source_url == "https://werun.pt/eventos/corrida-ficticia/"


def _werun_event() -> EventDraft:
    """Parse the saved event page."""
    adapter = WerunAdapter(lambda: _TODAY)
    draft = adapter.detail(saved("werun_event.html", "https://werun.pt/eventos/corrida-ficticia/"))
    assert draft is not None
    return draft


def test_werun_prices_follow_the_race_named_on_the_first_line() -> None:
    """Prose about winners adds no race."""
    run, walk = _werun_event().distances
    assert (run.name, run.distance_km) == ("Corrida", 10)
    assert (walk.name, walk.distance_km) == ("Caminhada", 5)
    assert [price for _, _, price in prices(run)] == [1100, 1300]
    assert [price for _, _, price in prices(walk)] == [800, 1000]
    starts = [race.start_datetime.minute for race in (run, walk) if race.start_datetime]
    assert starts == [30, 35]


def test_werun_event_never_links_the_entrants() -> None:
    """The list of entrants sits beside the athlete guide."""
    draft = _werun_event()
    assert draft.registration_url == "https://corrida.example.test/"
    assert draft.guia_do_atleta_url.endswith("guia.pdf")
    assert draft.organizer_name == "Clube Fictício"
    place = find_municipality(draft.municipality)
    assert place is not None and place.name == "Seixal"


def test_werun_event_without_a_date() -> None:
    """A page without the badge is not an event."""
    assert WerunAdapter().detail(saved("adac_event.html", "https://werun.pt/x/")) is None
