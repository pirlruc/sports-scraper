"""What a source writes about the place leads to the right town and region."""

import pytest

from sports_api.adapters_dates import region_from_text
from sports_api.adapters_ical import ical_events
from sports_api.adapters_types import EventDraft
from sports_api.places import settle_place


def _ical(*lines: str, name: str = "Trail do Vale") -> EventDraft:
    """Read a calendar of one event."""
    event = ["UID:1", f"SUMMARY:{name}", "DTSTART;VALUE=DATE:20270501", *lines]
    body = "\r\n".join(["BEGIN:VCALENDAR", "BEGIN:VEVENT", *event, "END:VEVENT", "END:VCALENDAR"])
    return ical_events(body.encode(), "atrp", "https://example.test/feed.ics")[0]


@pytest.mark.parametrize(
    ("location", "town"),
    [
        (r"Sintra\, Lisboa", "Sintra"),
        (r"Parque Urbano\, Rua Nova 3\, Arganil\, Portugal", "Arganil"),
        ("Arganil", "Arganil"),
    ],
)
def test_a_calendar_escapes_the_commas_of_a_place(location: str, town: str) -> None:
    """RFC 5545 writes a comma inside a text as ``\\,``."""
    draft = _ical(f"LOCATION:{location}")
    settle_place(draft)
    assert draft.municipality == town


def test_a_calendar_text_loses_its_escapes() -> None:
    """The name is shown as the organizer wrote it."""
    assert _ical(name=r"Serra\; Mar\nTrail \\ 2027").name == r"Serra; Mar Trail \ 2027"


def test_a_reminder_does_not_replace_the_text_of_its_event() -> None:
    """An alarm sits inside the event and has a description too."""
    draft = _ical("DESCRIPTION:12 km", "BEGIN:VALARM", "DESCRIPTION:Aviso", "END:VALARM")
    assert [item.distance_km for item in draft.distances] == [12]


@pytest.mark.parametrize(
    ("text", "region"),
    [
        ("Côja Trail Serra do Açor", "mainland"),
        ("Encontro de Acordeão", "mainland"),
        ("São João da Madeira", "mainland"),
        ("Castelo Corrida de Santana", "mainland"),
        ("Volta à Ilha, Açores", "azores"),
        ("Azores Trail Run", "azores"),
        ("Angra do Heroísmo", "azores"),
        ("Ilha da Madeira", "madeira"),
        ("Madeira Island Ultra-Trail", "madeira"),
        ("Porto Moniz", "madeira"),
        ("Santana Trail do Norte", "madeira"),
    ],
)
def test_only_whole_names_of_the_islands_count(text: str, region: str) -> None:
    """The Açor is a mountain near Arganil, and São João da Madeira is near Porto."""
    assert region_from_text(text) == region
