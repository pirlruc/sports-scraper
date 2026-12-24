"""A Minha Corrida, on the list its calendar loads, with invented races."""

from datetime import date, datetime
from pathlib import Path

from sports_api.adapters_aminhacorrida import AMinhaCorridaAdapter
from sports_api.adapters_races import LISBON
from sports_api.httpclient import FetchResult

_LIST = Path(__file__).parent / "fixtures" / "aminhacorrida_races.json"


def _page(body: bytes) -> FetchResult:
    """Build a page from bytes."""
    return FetchResult("https://aminhacorrida.pt/api/races", 200, body, "", False)


def test_only_races_of_the_catalog_in_portugal_are_kept() -> None:
    """Cycling, gym contests, races abroad, and races without a day are left out."""
    adapter = AMinhaCorridaAdapter(enabled=True)
    page = _page(_LIST.read_bytes())
    assert adapter.count_cards(page) == 9
    assert {draft.name for draft in adapter.discover(page)} == {
        *("Trilhos do Moinho", "Meia da Ria", "3ª Légua do Clube", "Travessia da Ilha"),
        "Corrida de Obstáculos OCR",
    }


def test_the_list_gives_addresses_lengths_and_starts() -> None:
    """One start cannot belong to two races."""
    drafts = AMinhaCorridaAdapter(enabled=True).discover(_page(_LIST.read_bytes()))
    trail, half = drafts[:2]
    assert trail.source_url == "https://aminhacorrida.pt/prova/trilhos-do-moinho-2027-03-14/"
    assert trail.official_url == "https://trilhos.example.test/"
    lengths = [(race.name, race.distance_km, race.start_datetime) for race in trail.distances]
    assert lengths == [("Trail", 12.0, None), ("caminhada", 8.0, None)]
    assert half.official_url == half.source_url
    assert half.distances[0].distance_km == 21.0975
    assert half.distances[0].start_datetime == datetime(2027, 4, 11, 10, 30, tzinfo=LISBON)


def test_races_of_the_clubs_keep_their_trophy_and_no_length() -> None:
    """The list repeats one length for all of them."""
    drafts = AMinhaCorridaAdapter(enabled=True).discover(_page(_LIST.read_bytes()))
    club, island = drafts[2:4]
    assert (club.municipality, club.distances) == ("Tires, Cascais", [])
    assert club.circuits == ["Troféu de Atletismo de Cascais"]
    assert island.region == "azores"


def test_one_race_page_on_refresh() -> None:
    """A race page is not the list, and is read as an event page."""
    adapter = AMinhaCorridaAdapter(enabled=True)
    page = _page(b"<main><h1>Trail 9 km</h1><p>12/09/2027</p></main>")
    assert adapter.discover(page) == []
    detail = adapter.detail(page)
    assert detail is not None and detail.start_date == date(2027, 9, 12)
