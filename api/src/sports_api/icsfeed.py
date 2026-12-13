"""iCalendar documents for race dates and enrollment deadlines."""

from datetime import datetime

from icalendar import Calendar
from icalendar import Event as CalEvent

from sports_api.models import EnrollmentWindow, Event


def events_ics(events: list[Event]) -> bytes:
    """Build an iCalendar feed of race dates.

    Args:
        events: Events to publish.

    Returns:
        A serialized calendar.
    """
    calendar = _calendar("Portugal races")
    for event in events:
        item = CalEvent()
        item.add("uid", f"{event.id}@sports-scraper")
        item.add("summary", event.name)
        item.add("dtstart", event.start_date)
        item.add("dtend", event.end_date or event.start_date)
        calendar.add_component(item)
    return bytes(calendar.to_ical())


def enrollment_ics(windows: list[tuple[Event, EnrollmentWindow]]) -> bytes:
    """Build an iCalendar feed of registration deadlines.

    Args:
        windows: Events paired with a registration window.

    Returns:
        A serialized calendar.
    """
    calendar = _calendar("Portugal enrollment deadlines")
    for event, window in windows:
        _add_deadline(calendar, event, window, window.opens_at, "opens")
        _add_deadline(calendar, event, window, window.closes_at, "closes")
    return bytes(calendar.to_ical())


def _calendar(name: str) -> Calendar:
    """Calendar."""
    calendar = Calendar()
    calendar.add("prodid", "-//pirlruc//sports-scraper//EN")
    calendar.add("version", "2.0")
    calendar.add("x-wr-calname", name)
    return calendar


def _add_deadline(
    calendar: Calendar,
    event: Event,
    window: EnrollmentWindow,
    moment: datetime,
    label: str,
) -> None:
    """Add deadline."""
    item = CalEvent()
    item.add("uid", f"{window.id}-{label}@sports-scraper")
    item.add("summary", f"{event.name} {window.phase_name} {label}")
    item.add("dtstart", moment)
    calendar.add_component(item)
