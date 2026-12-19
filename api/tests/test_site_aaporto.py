"""Season table of the Porto association."""

from datetime import date

from sports_api.adapters import PortoAdapter
from sports_api.httpclient import FetchResult
from tests.pages import saved

_PORTO = "https://aaporto.pt/pagCalendario.php"


def test_porto_season_starts_in_october() -> None:
    """The season label gives the year. Races abroad, tentative, or thrown are left out."""
    adapter = PortoAdapter()
    page = saved("aaporto.html", _PORTO)
    road, cross = adapter.discover(page)
    assert adapter.count_cards(page) == 6
    assert (road.start_date, road.end_date, road.municipality) == (
        date(2026, 10, 4),
        None,
        "Gondomar",
    )
    assert (cross.start_date, cross.end_date) == (date(2027, 1, 16), date(2027, 1, 17))
    assert (cross.municipality, cross.organizer_name) == ("", "")
    assert cross.event_type == "cross_country"
    assert road.source_url == _PORTO


def test_porto_without_a_season_is_not_dated() -> None:
    """Without the label the year would be a guess."""
    assert PortoAdapter().discover(FetchResult(_PORTO, 200, b"<table></table>", "", False)) == []
