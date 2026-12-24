"""Villages written with their district instead of their municipality."""

from datetime import date

import pytest

from sports_api.adapters_types import EventDraft
from sports_api.places import find_municipality, settle_place


@pytest.mark.parametrize(
    ("text", "town"),
    [
        ("Pataias, Leiria", "Alcobaça"),
        ("Santo Aleixo da Restauração, Beja", "Moura"),
        ("Arrabal, Leiria", "Leiria"),
        ("Fátima, Ourém", "Ourém"),
        ("Pataias, Concelho de Leiria", "Leiria"),
        ("Jardim, Leiria", "Leiria"),
        ("Praia da Tocha, Coimbra", "Cantanhede"),
        ("Lousa, Loures", "Loures"),
        ("Lousa, Coimbra", "Lousã"),
        ("Régua", "Peso da Régua"),
        ("Proença a Nova", "Proença-a-Nova"),
    ],
)
def test_a_village_beside_its_district_belongs_to_its_own_town(text: str, town: str) -> None:
    """Leiria is a town and a district. A parish of another town says which one is meant."""
    place = find_municipality(text)
    assert place is not None and place.name == town


@pytest.mark.parametrize(
    ("name", "written", "town"),
    [
        ("1ª Corrida São Silvestre de Vila de Rei", "Castelo Branco", "Vila de Rei"),
        ("São Silvestre de Sousel", "Portalegre", "Sousel"),
        ("Corrida Sousel - Portalegre", "Portalegre", "Portalegre"),
        ("São Silvestre de Lisboa", "Portalegre", "Portalegre"),
        ("Volta a Sousel", "Elvas", "Elvas"),
        ("Trilhos dos Reis", "Portalegre", "Portalegre"),
    ],
)
def test_a_race_named_after_a_town_is_not_moved_to_its_district(
    name: str, written: str, town: str
) -> None:
    """Some calendars write only the district. The name of the race can say the town."""
    draft = EventDraft(
        *("s", "1", "", name, date(2027, 1, 1), "road", "road", "mainland"), municipality=written
    )
    settle_place(draft)
    assert draft.municipality == town
