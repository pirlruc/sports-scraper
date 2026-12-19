"""Trilho Perdido pages."""

from datetime import date

from sports_api.adapters import EventDraft, TrilhoPerdidoAdapter
from sports_api.httpclient import FetchResult
from tests.pages import prices, saved

_TRILHO = "https://www.trilhoperdido.com/eventos"


def test_trilho_calendar_has_names_places_and_a_second_page() -> None:
    """The name is only the title, cycling is dropped, and paging is followed."""
    adapter = TrilhoPerdidoAdapter()
    page = saved("trilhoperdido_list.html", _TRILHO)
    assert [
        (d.name, d.start_date, d.municipality, d.event_type) for d in adapter.discover(page)
    ] == [
        ("Trail Fictício 2027", date(2027, 1, 3), "Igreja Nova", "trail"),
        ("Passeio nas Escarpas", date(2026, 12, 20), "Torres Vedras", "walk"),
    ]
    assert adapter.count_cards(page) == 3
    assert adapter.next_pages(page) == [f"{_TRILHO}?pag=2"]


def _trilho_event() -> EventDraft:
    """Parse the saved event page."""
    url = "https://www.trilhoperdido.com/evento/Trail-Ficticio-2027"
    draft = TrilhoPerdidoAdapter().detail(saved("trilhoperdido_event.html", url))
    assert draft is not None
    return draft


def test_trilho_event_has_its_header_fields() -> None:
    """Headings in the text name the place and the organizer."""
    draft = _trilho_event()
    assert (draft.name, draft.municipality) == (
        "Trail Fictício 2027",
        "Igreja Nova (concelho da Mafra)",
    )
    assert (draft.organizer_name, draft.registration_url) == ("Grupo Fictício", "")
    assert draft.regulamento_url.endswith("trail-ficticio-regulamento.pdf")


def test_trilho_event_has_races_starts_and_phases() -> None:
    """Free text gives lengths, climb, start times, and two price phases."""
    long, short = _trilho_event().distances
    assert (long.name, long.distance_km, long.elevation_gain_m) == ("Trail Longo", 20, 900)
    assert long.start_datetime is not None and short.start_datetime is not None
    assert long.start_datetime.isoformat() == "2027-01-03T09:00:00+00:00"
    assert short.start_datetime.minute == 30
    assert prices(long) == [
        (None, date(2026, 9, 2), 1700),
        (date(2026, 9, 3), date(2026, 12, 27), 1950),
    ]


def test_event_page_without_a_date_is_not_an_event() -> None:
    """A news page gives nothing."""
    body = b'<h1><span>Novidades</span></h1><div class="cssTexto"><p>Em breve</p></div>'
    assert TrilhoPerdidoAdapter().detail(FetchResult(_TRILHO, 200, body, "", False)) is None
