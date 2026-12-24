"""iCalendar documents for race dates and enrollment deadlines."""

from datetime import UTC, date, datetime, timedelta

from sports_api.models import EnrollmentWindow, Event

_VERBS = {"opens": "abre", "closes": "fecha"}


def events_ics(events: list[Event]) -> bytes:
    """Build an iCalendar feed of race dates.

    Args:
        events: Events to publish.

    Returns:
        A serialized calendar.
    """
    body = _calendar("Portugal races")
    now_stamp = _stamp(datetime.now(UTC))
    for event in events:
        end_exclusive = (event.end_date or event.start_date) + timedelta(days=1)
        stamp = _stamp(event.updated_at) if getattr(event, "updated_at", None) else now_stamp
        body.extend(
            _event(
                f"{event.id}@sports-scraper",
                event.title,
                _day(event.start_date),
                _day(end_exclusive),
                stamp,
                all_day=True,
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
    body = _calendar("Prazos de inscrição")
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
    stamp = _stamp(moment)
    body.extend(
        _event(
            f"{window.id}-{label}@sports-scraper",
            f"{event.title}: {window.phase_name} {_VERBS[label]}",
            stamp,
            stamp,
            stamp,
        ),
    )


def _event(
    uid: str,
    summary: str,
    start: str,
    end: str,
    dtstamp: str,
    *,
    all_day: bool = False,
) -> list[str]:
    """Event."""
    start_key = "DTSTART;VALUE=DATE" if all_day else "DTSTART"
    end_key = "DTEND;VALUE=DATE" if all_day else "DTEND"
    return [
        "BEGIN:VEVENT",
        f"UID:{_escape(uid)}",
        f"DTSTAMP:{dtstamp}",
        f"SUMMARY:{_escape(summary)}",
        f"{start_key}:{start}",
        f"{end_key}:{end}",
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
