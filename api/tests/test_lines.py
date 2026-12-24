"""Races, phases, and times written as text."""

from datetime import date

import pytest

from sports_api.adapters_lines import named_length, parse_clock_time
from sports_api.adapters_phases import parse_euros, price_phases
from sports_api.places import find_municipality, region_of
from sports_api.textutil import tidy_name

_DAY = date(2027, 5, 30)


@pytest.mark.parametrize(
    ("line", "name", "km"),
    [
        ("Trail Longo – 20 km", "Trail Longo", 20),
        ("12,5 km Trail Curto", "Trail Curto", 12.5),
        ("21K", "21 km", 21),
        ("Ultra 55km (2500 D+)", "Ultra", 55),
        ("Corrida Jovem: 1.500 metros", "Corrida Jovem", 1.5),
        ("TAUTE XL 100M (100 Milhas)", "TAUTE XL", 160.934),
        ("Trail 50 milhas", "Trail", 80.467),
        ("Aventura 500K (Solo)", "Aventura", 500),
    ],
)
def test_lengths(line: str, name: str, km: float) -> None:
    """A short line with a length is a race."""
    found = named_length(line)
    assert found is not None
    assert (found.name, found.km) == (name, km)


@pytest.mark.parametrize(
    "line",
    [
        "Abastecimento aos 10 km",
        "500 m",
        "Preço por 10 km: 5€",
        "A prova passa na vila, depois sobe. Faltam 3 km",
        "Percurso de 900 km",
        "Sem comprimento",
        "x" * 95 + " 10 km",
    ],
)
def test_prose_is_not_a_race(line: str) -> None:
    """Aid stations, prices, and sentences are not races."""
    assert named_length(line) is None


def test_phases_without_years_end_before_the_race() -> None:
    """Days without a year are the last ones before the race."""
    lines = [
        "De 1 a 30 de novembro: 10€",
        "Até 15/03:",
        "10 km – 12,50€",
        "Almoço – 7€",
        "Notas",
        "30€ no dia",
        "Até 31 de junho: 20€",
        "Até 1 de agosto de 2027: 20€",
    ]
    phases = price_phases(lines, _DAY)
    assert [(p.opens, p.closes, p.prices) for p in phases] == [
        (date(2026, 11, 1), date(2026, 11, 30), {"": 1000}),
        (date(2026, 12, 1), date(2027, 3, 15), {"10 km": 1250}),
    ]


def test_a_date_far_from_the_prices_is_not_a_phase() -> None:
    """Only the next lines can price a date range."""
    lines = ["Evento até 2 de maio de 2027", "um", "dois", "tres", "Taxa 10€"]
    assert price_phases(lines, _DAY) == []


def test_small_values() -> None:
    """Amounts and times are read whole or not at all."""
    assert (parse_euros("15.00€"), parse_euros("grátis")) == (1500, None)
    assert (parse_clock_time("15h30"), parse_clock_time("25h00")) == ((15, 30), None)


@pytest.mark.parametrize(
    ("text", "name", "region"),
    [
        ("Baltar, Paredes", "Paredes", "mainland"),
        ("Igreja Nova (concelho da Mafra)", "Mafra", "mainland"),
        ("Vila de Rei", "Vila de Rei", "mainland"),
        ("Lagoa, Açores", "Lagoa (Açores)", "azores"),
        ("Lagoa", "Lagoa", "mainland"),
        ("Calheta, Madeira", "Calheta (Madeira)", "madeira"),
        ("Ponte Rodo-Ferroviária de Valença", "Valença", "mainland"),
        ("Parque da Cidade do Porto", "Porto", "mainland"),
    ],
)
def test_places(text: str, name: str, region: str) -> None:
    """A place resolves to its municipality and region."""
    place = find_municipality(text)
    assert place is not None
    assert (place.name, region_of(place.district)) == (name, region)


def test_unknown_place_and_names_in_capitals() -> None:
    """Initials and numerals survive title case."""
    assert find_municipality("Praia Inventada") is None
    assert find_municipality("Rua do Porto") is None
    assert tidy_name("II TRAIL DO CLUBE SPT 2027") == "II Trail do Clube SPT 2027"
    assert tidy_name("Trail ABC") == "Trail ABC"
