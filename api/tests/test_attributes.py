"""Competition, timing, pacer, and age facts read from texts."""

import pytest

from sports_api.attributes import TextFacts, competitions_in_name, facts_in_text, timing_of_source
from sports_api.vocab import COMPETITION_CODES


@pytest.mark.parametrize(
    ("name", "codes"),
    [
        (
            "Campeonato Nacional de Trail Ultra Endurance",
            ["fpa_national_trail_ultra_endurance"],
        ),
        ("Campeonatos Nacionais de Ultra-Trail", ["fpa_national_trail_ultra"]),
        ("Campeonato Nacional de Trail", ["fpa_national_trail"]),
        ("Campeonato Nacional da Meia Maratona", ["fpa_national_half_marathon"]),
        ("Campeonato Nacional Absoluto de Maratona", ["fpa_national_marathon"]),
        ("Campeonato Nacional de Corta-Mato Longo", ["fpa_national_cross_country"]),
        ("Campeonato Nacional de Estrada", ["fpa_national_road"]),
        ("Circuito Nacional de Trail Ultra", ["atrp_national_trail_ultra"]),
        ("Campeonato Distrital de Estrada", ["regional_championship"]),
        ("Circuito Regional de Trail da Madeira", ["regional_circuit"]),
        ("Circuito Nacional de Estrada", []),
        ("Campeonato Nacional de Juniores", []),
        ("Trail da Serra", []),
    ],
)
def test_competitions_in_a_name(name: str, codes: list[str]) -> None:
    """The longest discipline wins and an unknown competition gives nothing."""
    assert competitions_in_name(name) == codes
    assert set(codes) <= set(COMPETITION_CODES)


def test_a_text_counts_only_when_it_says_the_race_scores() -> None:
    """A competition in prose needs a cue and no negation in the same sentence."""
    scoring = "A prova pontua para o Circuito Nacional de Trail. Há banhos."
    assert facts_in_text(scoring).competitions == ["atrp_national_trail"]
    past = "O vencedor do Campeonato Nacional de Trail esteve presente."
    assert facts_in_text(past).competitions == []
    negated = "A prova não conta para o Circuito Nacional de Trail."
    assert facts_in_text(negated).competitions == []


STATED = facts_in_text(
    "12.ª Edição. Cronometragem eletrónica por chip a cargo da Stop & Go. "
    "Haverá marcadores de ritmo. Idade mínima de participação: 18 anos."
)
DENIED = facts_in_text("Prova sem chip e não haverá pacers. Cronometragem por Fulano.")
UNSURE = facts_in_text("Maiores de 16. Maiores de 18. Da 1.ª edição à 5.ª edição.")


def test_facts_are_read_as_stated() -> None:
    """A text that states everything gives every fact."""
    assert TextFacts(12, [], "stopandgo", True, True, 18) == STATED


def test_a_negation_is_a_fact_and_a_person_is_not_a_company() -> None:
    """``sem chip`` is stored as no, and an unknown name is never kept."""
    assert TextFacts(has_chip_timing=False, has_pacers=False) == DENIED


def test_two_values_give_nothing() -> None:
    """Two ages or two editions in one text are not a fact about this race."""
    assert TextFacts() == UNSURE


def test_the_results_host_names_the_timing_company() -> None:
    """The results link is better evidence than the source that lists the race."""
    assert timing_of_source("lap2go", "https://www.stopandgo.net/r/1") == "stopandgo"
    assert timing_of_source("lap2go", "") == "lap2go"
    assert timing_of_source("werun", "https://example.test/r") == ""
