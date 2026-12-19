"""Maratona Clube de Portugal pages."""

from datetime import date

from sports_api.adapters import MaratonaClubeAdapter
from tests.pages import saved

_RACE = "https://maratonaclubedeportugal.com/prova/maratona-ficticia/"


def test_maratona_clube_lists_the_races_of_a_weekend() -> None:
    """The countdown holds the start, and the menu leads to the other weekends."""
    adapter = MaratonaClubeAdapter()
    home = saved("maratonaclube_race.html", "https://maratonaclubedeportugal.com/")
    assert adapter.next_pages(home) == [
        _RACE,
        "https://maratonaclubedeportugal.com/corrida-marco/meia-ficticia/",
    ]
    assert adapter.next_pages(saved("maratonaclube_race.html", _RACE)) == []
    marathon, short = adapter.discover(home)
    assert (marathon.source_url, marathon.start_date) == (_RACE, date(2027, 10, 9))
    assert short.registration_url == "https://inscricoes.example.test/?prova_id=1"
    start = short.distances[0].start_datetime
    assert start is not None and (start.hour, start.minute) == (9, 20)


def test_maratona_clube_race_page() -> None:
    """The page adds the length and the regulamento of its own race."""
    adapter = MaratonaClubeAdapter()
    draft = adapter.detail(saved("maratonaclube_race.html", _RACE))
    assert draft is not None
    assert [(race.name, race.distance_km) for race in draft.distances] == [
        ("Maratona Fictícia", 42)
    ]
    assert draft.regulamento_url.endswith("Regulamento_Maratona.pdf")
    other = "https://maratonaclubedeportugal.com/prova/outra/"
    assert adapter.detail(saved("maratonaclube_race.html", other)) is None
