"""Villages written with their district instead of their municipality."""

import pytest

from sports_api.places import find_municipality


@pytest.mark.parametrize(
    ("text", "town"),
    [
        ("Pataias, Leiria", "Alcobaça"),
        ("Santo Aleixo da Restauração, Beja", "Moura"),
        ("Arrabal, Leiria", "Leiria"),
        ("Fátima, Ourém", "Ourém"),
        ("Pataias, Concelho de Leiria", "Leiria"),
        ("Jardim, Leiria", "Leiria"),
        ("Régua", "Peso da Régua"),
        ("Proença a Nova", "Proença-a-Nova"),
    ],
)
def test_a_village_beside_its_district_belongs_to_its_own_town(text: str, town: str) -> None:
    """Leiria is a town and a district. A parish of another town says which one is meant."""
    place = find_municipality(text)
    assert place is not None and place.name == town
