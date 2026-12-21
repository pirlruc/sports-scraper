"""Which events are one race. The pairs come from a real catalog."""

from datetime import date, timedelta

import pytest
from sqlalchemy.orm import Session

from sports_api.matching import Limits, Match, Race, compare, find_matches, linked_event
from sports_api.pipeline import upsert_event
from sports_api.settings import Settings
from tests.test_pipeline import _draft

DAY = date(2026, 12, 27)
LIMITS = Limits()

SAME = [
    ("São Silvestre dos Olivais", "Lisboa", "36ª São Silvestre Olivais 2026", "Lisboa"),
    ("São Silvestre dos Olivais", "Lisboa", "São Silvestre dos Olivais 2026", ""),
    (
        "DECATHLON São Silvestre Montijo",
        "Montijo",
        "Decathlon São Silvestre Montijo2026",
        "Montijo",
    ),
    (
        "São Silvestre de Lourosa",
        "Santa Maria da Feira",
        "4ª São Silvestre Lourosa",
        "Santa Maria da Feira",
    ),
    ("São Silvestre de JAM", "Santa Maria da Feira", "São Silvestre da JAM", ""),
    ("São Silvestre de Almeirim", "Almeirim", "S. Silvestre de Almeirim", ""),
    ("São Silvestre Cortegaça/Esmoriz", "Ovar", "5.ª Corrida S. Silvestre Esmoriz/Cortegaça", ""),
    (
        "10º Trail Running Almourol à Vista",
        "Vila Nova da Barquinha",
        "Homologação por concluir Trail Running Almourol à Vista",
        "Vila Nova da Barquinha",
    ),
    ("Trail de Natal Arlu 2026", "Leiria", "Trail de Natal ARLU", ""),
    ("15ª Amarante Christmas Trail", "Amarante", "XV Amarante Christmas Trail", "Amarante"),
    ("S. Silvestre do Porto", "Porto", "S.Silvestre Cidade do Porto", "Porto"),
    ("S. Silvestre do Porto", "Porto", "Lidl S. Silvestre Cidade do Porto", ""),
    ("Corrida S. Silvestre Lousada", "Lousada", "São Silvestre de Lousada", ""),
    ("Trilho de Sto Tomé", "Figueira da Foz", "XIII Trilho de Sº Tomé", "Figueira da Foz"),
    ("LXVII Volta à Cidade do Funchal", "Funchal", "Volta à Cidade do Funchal", ""),
    (
        "Crediversos 13ª Corrida de S. Silvestre de Viana do Castelo",
        "",
        "São Silvestre de Viana do Castelo",
        "Viana do Castelo",
    ),
    ("Cherry Winter Run", "Covilhã", "GP de Atletismo Cherry Winter Run", "Covilhã"),
    ("São Silvestre de Mortágua 2026", "", "São Silvestre de Mortágua", "Mortágua"),
    ("2º Kiaius Sky Race 2026", "", "Kiaius Sky Race", "Figueira da Foz"),
]
APART = [
    (
        "Mogadouro and Mourão score 90",
        "São Silvestre de Mogadouro",
        "",
        "São Silvestre de Mourão",
        "Mourão",
    ),
    ("Lagoa and Braga score 91", "São Silvestre de Lagoa", "Lagoa", "São Silvestre de Braga", ""),
    (
        "two towns without a known place",
        "São Silvestre de Mortágua",
        "",
        "2ª São Silvestre de Leiria",
        "",
    ),
    (
        "divisions",
        "Nacionais Clubes Pista Curta - 1ª e 2ª Divisões",
        "",
        "Nacionais Clubes Pista Curta - 3ª Divisão",
        "",
    ),
    (
        "stages",
        "Vitalis Kids Challenge - 1ª Etapa",
        "Porto",
        "Vitalis Kids Challenge - 3ª Etapa",
        "Porto",
    ),
    (
        "lengths",
        "Taça Trail Jovem - 3ª etapa 9K",
        "Povoação",
        "Taça de Trail - 3º etapa 50k",
        "Povoação",
    ),
]
DOUBTFUL = [
    (
        "a generic name without a town",
        "Grande Prémio de Natal",
        "",
        "Continental Grande Prémio de Natal",
        "Lisboa",
    ),
    (
        "one name in two towns",
        "São Silvestre Praia da Tocha",
        "Cantanhede",
        "São Silvestre Praia da Tocha",
        "Coimbra",
    ),
    (
        "a spelling that differs",
        "Santo Tyrso Ultra Trilhos",
        "Santo Tirso",
        "STUT-Santo Thyrso Ultra Trilhos",
        "Santo Tirso",
    ),
    (
        "extra words without a town",
        "São Silvestre de Sernancelhe",
        "Sernancelhe",
        "III Corrida São Silvestre – B.V. Sernancelhe",
        "",
    ),
    ("half and full marathon", "Maratona do Porto", "Porto", "Meia Maratona do Porto", "Porto"),
    ("the race for children", "Trail da Serra", "Sintra", "Trail da Serra Kids", "Sintra"),
    ("a length on one side", "Sagres Run 15km", "Vila do Bispo", "Sagres Run", "Vila do Bispo"),
]


def _race(name: str, town: str, source: str = "a", days: int = 0, region: str = "mainland") -> Race:
    """Return a race of one source."""
    return Race(name, DAY + timedelta(days=days), town, region, frozenset({source}))


def _both_ways(left: Race, right: Race) -> Match:
    """Compare in both orders, which must agree."""
    found = compare(left, right, LIMITS)
    assert compare(right, left, LIMITS) == found
    return found[0]


@pytest.mark.parametrize(("left", "left_town", "right", "right_town"), SAME)
def test_one_race_under_two_names(left: str, left_town: str, right: str, right_town: str) -> None:
    """Editions, years, sponsors, and short forms do not make another race."""
    assert _both_ways(_race(left, left_town), _race(right, right_town, "b")) is Match.LINK


@pytest.mark.parametrize(("why", "left", "left_town", "right", "right_town"), APART)
def test_alike_names_of_different_races(
    why: str, left: str, left_town: str, right: str, right_town: str
) -> None:
    """A high text score alone never joins two races."""
    assert _both_ways(_race(left, left_town), _race(right, right_town, "b")) is Match.NONE, why


@pytest.mark.parametrize(("why", "left", "left_town", "right", "right_town"), DOUBTFUL)
def test_doubtful_pairs_are_only_suggested(
    why: str, left: str, left_town: str, right: str, right_town: str
) -> None:
    """An operator decides when the names alone cannot."""
    assert _both_ways(_race(left, left_town), _race(right, right_town, "b")) is Match.SUGGEST, why


def test_the_date_decides_how_far_a_match_goes() -> None:
    """One day apart links in one town, two days ask, and a missing town needs the same day."""
    here = _race("Trail Alfa Omega", "Sintra")
    assert _both_ways(here, _race("Trail Alfa Omega", "Sintra", "b", 1)) is Match.LINK
    assert _both_ways(here, _race("Trail Alfa Omega", "Sintra", "b", 2)) is Match.SUGGEST
    assert _both_ways(here, _race("Trail Alfa Omega", "Sintra", "b", 3)) is Match.NONE
    assert _both_ways(here, _race("Trail Alfa Omega", "", "b", 1)) is Match.NONE


def test_one_source_and_other_regions_stay_apart() -> None:
    """A source lists a race once, unless the name and the town are the same."""
    here = _race("Trail Alfa Omega", "Sintra")
    assert _both_ways(here, _race("Trail Alfa Omega 2026", "Sintra")) is Match.LINK
    assert _both_ways(here, _race("Trail Alfa Omega Noturno", "Sintra")) is Match.NONE
    assert _both_ways(here, _race("Trail Alfa Omega", "")) is Match.NONE
    island = _race("Corrida Beta Gama", "", "b", region="azores")
    assert _both_ways(_race("Corrida Beta Delta", ""), island) is Match.NONE


def test_a_name_without_words_matches_nothing() -> None:
    """Only signs are left of some names."""
    assert _both_ways(_race("!!!", "Sintra"), _race("!!!", "Sintra", "b")) is Match.NONE


def test_limits_come_from_the_settings() -> None:
    """A stricter link limit turns a link into a suggestion."""
    left, right = (
        _race("Corrida S. Silvestre Lousada", "Lousada"),
        _race("São Silvestre de Lousada", "Lousada", "b"),
    )
    assert compare(left, right, Limits(link=99))[0] is Match.SUGGEST
    assert Settings().fuzzy_link_threshold == LIMITS.link


def test_a_race_without_a_town_does_not_pick_one_of_two(session: Session) -> None:
    """Two towns share the name, so the newcomer waits for an operator."""
    for source, town in (("fpatletismo", "Moura"), ("all4running", "Beja")):
        upsert_event(session, _draft(source, town))
    newcomer = Race("Trail Ficticio", date(2026, 6, 14), "", "mainland", frozenset({"atrp"}))
    assert [found.match for found in find_matches(session, newcomer, LIMITS)] == [Match.SUGGEST] * 2
    assert linked_event(session, newcomer, LIMITS) is None
