"""Portal of the national federation."""

from datetime import date

import pytest
from pages import saved

from sports_api.adapters import All4RunningAdapter, FpAtletismoAdapter
from sports_api.adapters_types import AdapterNotImplementedError

_FPA = "https://portal.fpatletismo.pt/home/eventos"


def test_portals_are_off_without_the_opt_in() -> None:
    """The gate also stops a direct call."""
    for adapter in (FpAtletismoAdapter(), All4RunningAdapter()):
        with pytest.raises(AdapterNotImplementedError):
            adapter.discover(saved("fpa_month.html", _FPA))
        with pytest.raises(AdapterNotImplementedError):
            adapter.detail(saved("fpa_event.html", _FPA))


def test_fpa_month_lists_each_event_once() -> None:
    """An event of two days is one event. The button names the next month."""
    adapter = FpAtletismoAdapter(enabled=True)
    page = saved("fpa_month.html", _FPA)
    (draft,) = adapter.discover(page)
    assert (draft.name, draft.start_date) == ("Corrida Fictícia", date(2026, 12, 19))
    assert draft.end_date == date(2026, 12, 20)
    assert adapter.next_pages(page) == [f"{_FPA}?mes=2027-01"]
    assert not adapter.next_pages(saved("fpa_event.html", _FPA))


def test_fpa_event_reads_place_tracks_and_links() -> None:
    """The date line also has the municipality and the district."""
    adapter = FpAtletismoAdapter(enabled=True)
    draft = adapter.detail(saved("fpa_event.html", f"{_FPA}/1"))
    assert draft is not None
    assert (draft.municipality, draft.organizer_name) == ("Crato", "Município Fictício")
    assert [(race.name, race.distance_km) for race in draft.distances] == [
        ("Corrida e Caminhada", 10),
        ("Kids", 0.5),
    ]
    assert draft.distances[0].sub_discipline == "road"
    assert draft.circuits == ["Circuito de Montanha da FPA", "Circuito de Trail da FPA"]
    assert draft.regulamento_url.endswith("regulamento.pdf")
    assert draft.official_url == "https://corrida.example.test"


def test_fpa_page_of_a_month_is_no_event() -> None:
    """The calendar of a month has no race of its own."""
    assert FpAtletismoAdapter(enabled=True).detail(saved("fpa_month.html", _FPA)) is None
