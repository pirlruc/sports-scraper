"""ATRP iCal parser, detail page, and page cap."""

from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from sports_api.adapters import AtrpAdapter, build_registry
from sports_api.httpclient import FetchResult


def _page(body: bytes, url: str = "https://example.test/races") -> FetchResult:
    """Page."""
    return FetchResult(url=url, status_code=200, body=body, etag="", from_cache=False)


def _calendar(summary: str, **fields: str) -> bytes:
    """One synthetic event."""
    lines = ["BEGIN:VCALENDAR", "BEGIN:VEVENT", f"SUMMARY:{summary}"]
    for key, value in fields.items():
        lines.append(f"{key}:{value}")
    lines.extend(["END:VEVENT", "END:VCALENDAR"])
    return "\n".join(lines).encode()


def test_atrp_ical_fields() -> None:
    """An iCal event keeps the public fields."""
    draft = build_registry(Path("src/sports_api/islands.yml"))["atrp"].discover(
        _page(
            _calendar(
                "Trail Ficticio 10 km",
                UID="a",
                DTSTART="20260425",
                LOCATION="Santana, Madeira",
                URL="https://example.test/prova-ficticia",
            )
        )
    )[0]
    assert draft.name == "Trail Ficticio 10 km"
    assert draft.start_date.isoformat() == "2026-04-25"
    assert draft.municipality == "Santana"
    assert draft.event_type == "trail"
    assert draft.official_url == "https://example.test/prova-ficticia"
    assert draft.distances[0].distance_km == 10


def test_atrp_detail_and_empty_feed() -> None:
    """Detail returns the one event. A feed without events is not a parser problem."""
    adapter = AtrpAdapter()
    body = _calendar("Trail Ficticio", UID="a", DTSTART="20260425")
    assert adapter.detail(_page(body)) == adapter.discover(_page(body))[0]
    assert adapter.detail(_page(b"<html></html>")) is None
    assert adapter.is_empty_calendar(_page(b"BEGIN:VCALENDAR\nEND:VCALENDAR"))
    assert not adapter.is_empty_calendar(_page(body))
    assert not adapter.is_empty_calendar(_page(b"<html>maintenance</html>"))
    notice = (
        '<div class="tribe-events-c-messages__message--notice">Não existem eventos futuros.</div>'
    )
    assert adapter.is_empty_calendar(_page(notice.encode()))
    assert not adapter.is_empty_calendar(_page(notice.replace("Não existem", "Novos").encode()))


def test_atrp_blank_feed_leads_to_the_calendar_page() -> None:
    """A blank feed may be a fault, so the page decides."""
    adapter = AtrpAdapter()
    assert adapter.next_pages(_page(b"")) == ["https://atrp.pt/provas/"]
    assert not adapter.is_empty_calendar(_page(b""))
    assert adapter.next_pages(_page(_calendar("Trail", UID="a", DTSTART="20260425"))) == []


def test_atrp_ical_drops_incomplete_events() -> None:
    """Broken, nameless, and undated calendars add nothing."""
    registry = build_registry(Path("src/sports_api/islands.yml"))
    assert registry["atrp"].discover(_page(b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nEND:VCALENDAR\n")) == []
    assert registry["atrp"].discover(_page(_calendar("", DTSTART="20260425T090000Z"))) == []
    assert registry["atrp"].discover(_page(_calendar("Sem Data", UID="sem-data"))) == []


def test_atrp_road_without_a_district() -> None:
    """A single place is a road event."""
    draft = AtrpAdapter().discover(
        _page(_calendar("Estrada Ficticia", DTSTART="20260425", LOCATION="Lisboa", UID="estrada"))
    )[0]
    assert draft.municipality == "Lisboa"
    assert draft.district == ""
    assert draft.event_type == "road"


@given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=1, max_size=12))
def test_atrp_ical_keeps_the_summary(name: str) -> None:
    """A synthetic summary survives the iCal parser."""
    draft = AtrpAdapter().discover(_page(_calendar(name, DTSTART="20260425", UID=name)))[0]
    assert draft.name == name
