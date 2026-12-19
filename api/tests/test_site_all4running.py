"""All4Running pages."""

from datetime import date

from sports_api.adapters import All4RunningAdapter
from tests.pages import saved

_GUIDE = "https://www.all4running.pt/provas/todas-as-provas/"


def test_all4running_list() -> None:
    """The cards have no year."""
    adapter = All4RunningAdapter(enabled=True, today=lambda: date(2026, 12, 19))
    page = saved("all4running_list.html", _GUIDE)
    (card,) = adapter.discover(page)
    assert (card.start_date, card.event_type) == (date(2026, 12, 19), "trail")
    assert card.municipality == "Lourosa, Santa Maria da Feira"
    assert adapter.next_pages(page) == [f"{_GUIDE}page/2/"]


def test_all4running_page_has_the_full_date() -> None:
    """Badges without a length add no race."""
    adapter = All4RunningAdapter(enabled=True)
    draft = adapter.detail(saved("all4running_event.html", "https://www.all4running.pt/prova/x/"))
    assert draft is not None
    assert (draft.start_date, draft.municipality) == (date(2026, 12, 19), "Montijo, Setúbal")
    assert [race.distance_km for race in draft.distances] == [10]
    assert draft.registration_url == "https://inscricoes.example.test/1"
    assert adapter.detail(saved("all4running_list.html", _GUIDE)) is None
