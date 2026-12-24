"""Unit tests for URL validation and RFC 5545 iCalendar output."""

from datetime import date, timedelta

import pytest
from rows import make_event

from sports_api.httpclient_guard import UnsafeAddressError, validate_target_url
from sports_api.icsfeed import events_ics
from sports_api.models import Event
from sports_api.textutil import normalize_name
from sports_api.urls import absolute_url, require_http_url, safe_http_url


def test_url_sanitization_and_requirement() -> None:
    """Reject non-http schemes, embedded credentials, missing hosts, and empty URLs."""
    assert safe_http_url("https://example.test/race") == "https://example.test/race"
    assert safe_http_url("https://user:pass@example.test/x") == ""
    assert safe_http_url("javascript:alert(1)") == ""
    assert safe_http_url("ftp://example.test/file.gpx") == ""
    assert safe_http_url("") == ""
    with pytest.raises(UnsafeAddressError):
        validate_target_url("https:///nohost")
    with pytest.raises(UnsafeAddressError):
        validate_target_url("https://user:pass@example.test/x")
    url = require_http_url("http://example.test/race", "url", lambda _c, _k, m: ValueError(m))
    assert url == "http://example.test/race"
    with pytest.raises(ValueError, match="http"):
        require_http_url("data:text/html,x", "url", lambda _c, _k, m: ValueError(m))


def test_an_address_with_an_open_bracket_is_no_address() -> None:
    """The standard library raises on it, and one such link must not cost a whole page."""
    broken = "http://[example.test/x"
    assert safe_http_url(broken) == ""
    assert absolute_url("https://example.test/", broken) == ""
    assert absolute_url("https://example.test/a", "b") == "https://example.test/b"
    with pytest.raises(UnsafeAddressError):
        validate_target_url(broken)


def test_ics_events_emit_rfc5545_value_date_and_dtstamp() -> None:
    """All-day events include VALUE=DATE, exclusive DTEND, and DTSTAMP."""
    event = Event(
        name="Serra Trail",
        slug="serra-trail-2026",
        normalized_name=normalize_name("Serra Trail"),
        search_text=normalize_name("Serra Trail"),
        event_type="trail",
        sub_discipline="trail",
        region="mainland",
        district="Lisboa",
        municipality="Sintra",
        start_date=date(2026, 6, 14),
        end_date=None,
        edition_year=2026,
        status="upcoming",
    )
    ics = events_ics([event]).decode("utf-8")
    assert "DTSTART;VALUE=DATE:20260614" in ics
    expected_end = (date(2026, 6, 14) + timedelta(days=1)).strftime("%Y%m%d")
    assert f"DTEND;VALUE=DATE:{expected_end}" in ics
    assert "DTSTAMP:" in ics


def test_a_name_cannot_add_a_line_to_the_calendar() -> None:
    """A lone carriage return also ends a line for some readers."""
    event = make_event("Serra\rBEGIN:VEVENT\r\nX\nY")
    ics = events_ics([event]).decode()
    assert "SUMMARY:Serra\\nBEGIN:VEVENT\\nX\\nY\r\n" in ics
    assert "\r" not in ics.replace("\r\n", "")


def test_long_lines_are_folded() -> None:
    """A line has 75 octets at most, a letter is never cut, and unfolding gives the text back."""
    for size in range(20, 60):
        name = "é" * size + "x" * size
        raw = events_ics([make_event(name)])
        lines = raw.split(b"\r\n")
        assert max(len(line) for line in lines) <= 75
        assert all(line.decode() for line in lines[:-1])
        assert f"SUMMARY:{name}\r\n" in raw.decode().replace("\r\n ", "")
