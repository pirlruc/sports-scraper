"""A refreshment or T-shirt line is not a race."""

from pages import saved

from sports_api.adapters_html import detail_from_html
from sports_api.adapters_lines import named_length
from sports_api.httpclient import FetchResult as Page


def _page(body: bytes, url: str = "https://example.test/races") -> Page:
    """Page."""
    return Page(url=url, status_code=200, body=body, etag="", from_cache=False)


def test_a_page_with_refreshment_points_makes_no_race_of_them() -> None:
    """The kilometre of a drinks point or a glued line is not a distance (RACE-042)."""
    page = saved("finishers_event.html", "https://www.finishers.com/pt/evento/maratona-do-porto")
    draft = detail_from_html(page, "finishers")
    assert draft is not None
    names = [race.name for race in draft.distances]
    assert not [name for name in names if "Vitalis" in name or "Powerade" in name]
    assert "1 loopx" not in names
    assert not [name for name in names if "21,0975" in name]
    assert {race.distance_km for race in draft.distances} == {6.0, 10.0, 42.195}


def test_options_and_glued_lines_are_not_lengths() -> None:
    """A T-shirt, a drinks point, and a glued line say a number but name no race."""
    for line in (
        "T-shirt técnica 10 km",
        "Camisola da prova 10 km",
        "5 km: Água Vitalis",
        "20 km: Água Vitalis + Powerade + Alimentação",
        "1 loopx42,195 km",
        "8,5 km21,0975 km42,195 km",
    ):
        assert named_length(line) is None, line
    assert named_length("5 km: Mimosa APO 6k") is not None
    assert named_length("Corrida Água Santa 10 km") is not None
