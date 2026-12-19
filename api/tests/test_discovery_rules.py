"""Dates, places, and addresses that search discovery works with."""

from datetime import date

import pytest

from sports_api.discovery_dates import race_days
from sports_api.discovery_place import labelled_place, place_in_name
from sports_api.discovery_urls import Rules, canonical_url, refusal

TODAY = date(2027, 1, 10)
RULES = Rules(frozenset({"lap2go.com"}))


def test_days_and_places_from_lines() -> None:
    """Ranges, labels on their own line, and dates that only the heading settles."""
    lines = ["Data", "6 e 7 de março de 2027", "Local da prova:", "Baltar, Paredes"]
    assert race_days(lines, "", TODAY).days == (date(2027, 3, 6), date(2027, 3, 7))
    place = labelled_place(lines)
    assert place is not None and place.name == "Paredes"
    two = ["2027-03-06", "2027-04-06", "31/02/2027", "9 e 7 de março de 2027"]
    assert race_days(two, "Corrida 6/4/2027", TODAY).days == (date(2027, 4, 6), date(2027, 4, 6))
    assert race_days(["6/4/2031"], "", TODAY).reason == "no_date"
    assert labelled_place(["Local:", "a anunciar"]) is None


@pytest.mark.parametrize(
    ("name", "town"),
    [
        ("Corrida São Silvestre de Vila Real de Santo António 2027", "Vila Real de Santo António"),
        ("Night Run - Aveiro", "Aveiro"),
        ("Trail da Guarda Nacional", ""),
        ("Corrida da Batalha", ""),
    ],
)
def test_a_town_in_a_race_name(name: str, town: str) -> None:
    """The longest name wins, and ordinary words need a label."""
    place = place_in_name(name)
    assert (place.name if place is not None else "") == town


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("https://clube.example.pt/trail", ""),
        ("ftp://clube.example.pt/", "bad_url"),
        ("https://93.184.216.34/", "bad_url"),
        ("https://clube.example.pt:8443/", "bad_url"),
        ("https://[bad/", "bad_url"),
        ("https://www.racefinder.pt/x", "denied"),
        ("https://portal.fpatletismo.pt/x", "tier_1b_off"),
        ("https://pt-pt.facebook.com/x", "not_organizer"),
        ("https://corrida.example.br/", "foreign"),
        ("https://www.lap2go.com/x", "own_adapter"),
        ("https://clube.example.pt/inscritos", "personal_path"),
        ("https://clube.example.pt/reg.PDF", "not_html"),
    ],
)
def test_addresses_refused_before_a_request(url: str, reason: str) -> None:
    """No request is needed to turn these down."""
    assert refusal(url, RULES) == reason


def test_one_page_has_one_canonical_address() -> None:
    """Scheme, www, fragment, tracking, and the last slash do not make another page."""
    variants = ("http://www.A.pt/x/?utm_source=q&id=1#top", "https://a.pt/x?id=1")
    assert {canonical_url(url) for url in variants} == {"a.pt/x?id=1"}
    assert canonical_url("https://[bad/") == ""
