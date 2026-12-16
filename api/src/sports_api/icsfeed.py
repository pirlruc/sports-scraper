"""iCalendar documents for race dates and enrollment deadlines."""

from datetime import UTC, date, datetime

from sports_api.models import EnrollmentWindow, Event


def events_ics(events: list[Event]) -> bytes:
    """Build an iCalendar feed of race dates.

    Args:
        events: Events to publish.

    Returns:
        A serialized calendar.
    """
    body = _calendar("Portugal races")
    for event in events:
        body.extend(
            _event(
                f"{event.id}@sports-scraper",
                event.name,
                _day(event.start_date),
                _day(event.end_date or event.start_date),
            ),
        )
    body.append("END:VCALENDAR")
    return _bytes(body)


def enrollment_ics(windows: list[tuple[Event, EnrollmentWindow]]) -> bytes:
    """Build an iCalendar feed of registration deadlines.

    Args:
        windows: Events paired with a registration window.

    Returns:
        A serialized calendar.
    """
    body = _calendar("Portugal enrollment deadlines")
    for event, window in windows:
        _deadline(body, event, window, window.opens_at, "opens")
        _deadline(body, event, window, window.closes_at, "closes")
    body.append("END:VCALENDAR")
    return _bytes(body)


def _calendar(name: str) -> list[str]:
    """Calendar."""
    return [
        "BEGIN:VCALENDAR",
        "PRODID:-//pirlruc//sports-scraper//EN",
        "VERSION:2.0",
        f"X-WR-CALNAME:{_escape(name)}",
    ]


def _deadline(
    body: list[str],
    event: Event,
    window: EnrollmentWindow,
    moment: datetime,
    label: str,
) -> None:
    """Deadline."""
    body.extend(
        _event(
            f"{window.id}-{label}@sports-scraper",
            f"{event.name} {window.phase_name} {label}",
            _stamp(moment),
            _stamp(moment),
        ),
    )


def _event(uid: str, summary: str, start: str, end: str) -> list[str]:
    """Event."""
    return [
        "BEGIN:VEVENT",
        f"UID:{_escape(uid)}",
        f"SUMMARY:{_escape(summary)}",
        f"DTSTART:{start}",
        f"DTEND:{end}",
        "END:VEVENT",
    ]


def _day(value: date) -> str:
    """Day."""
    return value.strftime("%Y%m%d")


def _stamp(moment: datetime) -> str:
    """Stamp."""
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _escape(value: str) -> str:
    """Escape."""
    return value.replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


def _bytes(lines: list[str]) -> bytes:
    """Bytes."""
    return ("\r\n".join(lines) + "\r\n").encode()
