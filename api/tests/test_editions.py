"""Edition numbers and series keys read from names."""

import pytest

from sports_api.editions import edition_and_key, series_key

CASES = [
    ("27.ª Corrida do Tejo 2026", 27, "corrida do tejo"),
    ("27ª Corrida do Tejo", 27, "corrida do tejo"),
    ("1º Trail da Serra", 1, "trail da serra"),
    ("3a Corrida do Sado", 3, "corrida do sado"),
    ("Trail de Sicó - 12.ª Edição", 12, "trail de sico"),
    ("Trail de Sicó, ed. 12 (2026)", 12, "trail de sico"),
    ("XII Trail de Sicó", 12, "trail de sico"),
    ("Trail de Sicó XII Edição", 12, "trail de sico"),
    ("X Trail do Sado", 10, "trail do sado"),
    ("XXX Trail do Sado", 30, "trail do sado"),
    ("XXXI Trail do Sado", None, "xxxi trail do sado"),
    ("V Corrida da Mulher", 5, "corrida da mulher"),
    ("XXV Corrida do 25 de Abril", 25, "corrida do 25 de abril"),
    ("Circuito | IV Trail da Vila", 4, "circuito trail da vila"),
    ("X-Mas Run 2026", None, "x mas run"),
    ("V. N. Gaia Run", None, "v n gaia run"),
    ("C. Lobos Trail", None, "c lobos trail"),
    ("S. Silvestre do Porto 2026", None, "sao silvestre do porto"),
    ("Volta I", None, "volta i"),
    ("v trail", None, "v trail"),
    ("Corrida D. Pedro V", None, "corrida d pedro v"),
    ("Corrida km 10", None, "corrida km 10"),
    ("X Milhas do Guadiana", None, "x milhas do guadiana"),
    ("I Run Lisboa", None, "i run lisboa"),
    ("Desafio Kids - 1ª Etapa", None, "desafio kids 1 etapa"),
    ("XIII Edição dos Trilhos da Vila", 13, "trilhos da vila"),
    ("Clubes - 1ª e 2ª Divisões", None, "clubes 1 e 2 divisoes"),
    ("Pista - 3º Encontro", None, "pista 3 encontro"),
    ("Corrida 1º de Maio", None, "corrida 1 de maio"),
    ("Ultra-Trail 2025/2026", None, "ultra trail"),
    ("0ª Corrida", None, "0 corrida"),
    ("2026", None, "2026"),
]


@pytest.mark.parametrize(("name", "edition", "key"), CASES)
def test_name_splits_into_edition_and_key(name: str, edition: int | None, key: str) -> None:
    """An edition is read only where the name uses the number as one."""
    assert edition_and_key(name) == (edition, key)


def test_a_key_is_stable_when_it_is_read_again() -> None:
    """Folding a key gives the same key, so a search can use the same rule."""
    for name, _edition, key in CASES:
        assert series_key(key) == key, name
