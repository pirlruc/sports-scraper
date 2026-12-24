"""Named circuits, from the wording of real pages."""

import pytest

from sports_api.attributes import facts_in_text
from sports_api.circuits import circuits_in, settle_circuits


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Regulamento Circuito Merrell 2026/27:", "Merrell Trail Running Series"),
        ("circuito Best Trail Series", "Best Trail Series"),
        ("Mafra Trails Running 2026/27", "Mafra Trail Running Series"),
        (
            "Circuito Regional de Trail Ultra Endurance da AAL",
            "Circuito de Trail Ultra Endurance da AA Lisboa",
        ),
        (
            "Circuito de Trail Running da Federação Portuguesa de Atletismo (FPA)",
            "Circuito de Trail da FPA",
        ),
        (
            "Circuito de Trail da Associação de Atletismo de Santarém",
            "Circuito de Trail da AA Santarém",
        ),
        ("Circuito Distrital da ADAL", "Circuito da AA Leiria"),
        ("Circuito de Trail ADAL – Marca Fictícia", "Circuito de Trail da AA Leiria"),
        ("Circuito Jovem - FPA", "Circuito Jovem da FPA"),
        ("Campeonato Distrital de Corta-Mato da AAL", "Campeonato de Corta-Mato da AA Lisboa"),
    ],
)
def test_one_spelling_for_each_circuit(text: str, expected: str) -> None:
    """The season, the scope, and the short names do not make another circuit."""
    assert circuits_in(text) == [expected]


def test_a_text_without_a_circuit() -> None:
    """The name of an association alone is no circuit."""
    assert circuits_in("Prova da Associação de Atletismo de Lisboa") == []


def test_circuits_of_a_model() -> None:
    """Unknown circuits stay without their season. What is no circuit is left out."""
    named = ["Troféu Concelhio de Oeiras 2026/27", "Best Trail Series 2027", "Junta de Freguesia"]
    assert settle_circuits(named) == ["Best Trail Series", "Troféu Concelhio de Oeiras"]


def test_only_a_sentence_about_the_race_counts() -> None:
    """A sentence must speak of a circuit, and must not deny it."""
    page = "circuito Best Trail Series\nNão conta para o Circuito de Trail da AAL"
    assert facts_in_text(page).circuits == ["Best Trail Series"]
    assert facts_in_text("Notícias Mafra Trail Running").circuits == []
