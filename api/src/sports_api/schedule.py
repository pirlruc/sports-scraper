"""Lisbon event slot and the per-event results window."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from sports_api.models import Event
from sports_api.pipeline import results_are_stable

LISBON = ZoneInfo("Europe/Lisbon")
LOCK_KEYS = {"events": 814001, "results": 814002}
RESULTS_EVERY = timedelta(hours=1)
RESULTS_WINDOW = timedelta(days=14)


def lock_key(kind: str) -> int:
    """Return the advisory-lock key for one job name.

    Args:
        kind: ``events`` or ``results``.

    Returns:
        A stable integer key.
    """
    return LOCK_KEYS[kind]


def kind_is_due(kind: str, now: datetime, last: datetime | None) -> bool:
    """Return whether a job should be queued.

    Args:
        kind: ``events`` or ``results``.
        now: Current clock.
        last: When this job last started.

    Returns:
        True when the Lisbon slot or the hourly window has elapsed.
    """
    if kind == "events":
        return events_are_due(now, last)
    return results_are_due(now, last)


def events_are_due(now: datetime, last: datetime | None) -> bool:
    """Return whether the 06:00 Europe/Lisbon slot is still unused.

    Args:
        now: Current clock.
        last: When the event sync last started.

    Returns:
        True when no run has started since the latest 06:00 slot.
    """
    if last is None:
        return True
    return _aware(last) < lisbon_slot(now)


def results_are_due(now: datetime, last: datetime | None) -> bool:
    """Return whether an hour has passed since the last results sync.

    Args:
        now: Current clock.
        last: When the results sync last started.

    Returns:
        True on the first run and again each hour.
    """
    if last is None:
        return True
    return now - _aware(last) >= RESULTS_EVERY


def lisbon_slot(now: datetime) -> datetime:
    """Return the most recent 06:00 Europe/Lisbon instant.

    Args:
        now: Current clock.

    Returns:
        A timezone-aware datetime at 06:00 in Lisbon.
    """
    local = _aware(now).astimezone(LISBON)
    slot = local.replace(hour=6, minute=0, second=0, microsecond=0)
    if local < slot:
        return slot - timedelta(days=1)
    return slot


def event_needs_results(event: Event, now: datetime) -> bool:
    """Return whether this event is still inside the results window.

    Args:
        event: Stored event.
        now: Current clock.

    Returns:
        True when ``end_date`` is within the last 14 days and the checksum
        has not been stable for 24 hours.
    """
    if event.end_date is None or event.end_date > _aware(now).date():
        return False
    if event.end_date < _aware(now).date() - RESULTS_WINDOW:
        return False
    return not results_are_stable(event, _aware(now))


def _aware(moment: datetime) -> datetime:
    """Attach UTC when a clock value is naive.

    Args:
        moment: Clock value from the worker or a test.

    Returns:
        A timezone-aware datetime.
    """
    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC)
    return moment
