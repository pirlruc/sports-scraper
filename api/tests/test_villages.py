"""The village of a race, and the towns that it must not be taken for."""

import pytest
from crawlkit import listed

from sports_api.places import find_municipality, settle_place
from sports_api.tidy import village


@pytest.mark.parametrize(
    ("written", "town", "locality"),
    [
        ("Santa Cita (Tomar)", "Tomar", "Santa Cita"),
        ("Pero Pinheiro (concelho de Sintra)", "Sintra", "Pero Pinheiro"),
        ("Covas de Ferro, Sintra", "Sintra", "Covas de Ferro"),
        ("Lousa (Concelho de Loures)", "Loures", "Lousa"),
        ("Lousa", "Loures", "Lousa"),
        ("Lousã", "Lousã", ""),
        ("Torres Vedras (chegada na Expo Torres)", "Torres Vedras", ""),
        ("Pavilhão Municipal, Tomar", "Tomar", ""),
        ("Rua Direita 5, Tomar", "Tomar", ""),
    ],
)
def test_village_and_town(written: str, town: str, locality: str) -> None:
    """A stated municipality wins, and a venue is no village."""
    draft = listed(1)
    draft.municipality, draft.region = written, "mainland"
    settle_place(draft)
    assert (draft.municipality, draft.locality) == (town, locality)


def test_initials_and_cut_names_are_no_village() -> None:
    """A page can write the town as C. Lobos, or only the initials of a venue."""
    assert village("PDR, Porto", "Porto") == ""
    assert village("C. Lobos", "Câmara de Lobos") == ""
    assert village("S. Pedro do Estoril", "Cascais") == "S. Pedro do Estoril"


def test_a_sentence_is_no_village() -> None:
    """A model can answer with an address."""
    assert village("junto ao rio, Tomar", "Tomar") == ""
    assert village("Uma aldeia muito bonita no meio da serra e do vale", "Tomar") == ""


def test_an_unknown_municipality_is_not_guessed() -> None:
    """The word concelho needs a town that exists."""
    assert find_municipality("concelho de Nenhures") is None
