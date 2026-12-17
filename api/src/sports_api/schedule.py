"""Lisbon event slot. Results are not collected by this service."""

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

LISBON = ZoneInfo("Europe/Lisbon")
LOCK_KEYS = {"events": 814001, "refresh": 814001}
REFRESH_EVERY = timedelta(hours=6)


def lock_key(kind: str) -> int:
    """Return the advisory-lock key for one job name.

    Args:
        kind: ``events``.

    Returns:
        A stable integer key.
    """
    return LOCK_KEYS[kind]


def kind_is_due(kind: str, now: datetime, last: datetime | None) -> bool:
    """Return whether a job should be queued.

    Args:
        kind: ``events`` or ``refresh``.
        now: Current clock.
        last: When this job last started.

    Returns:
        True when that job's window has elapsed.
    """
    if kind == "events":
        return events_are_due(now, last)
    if kind == "refresh":
        return refresh_is_due(now, last)
    return False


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


def refresh_is_due(now: datetime, last: datetime | None) -> bool:
    """Return whether six hours have passed since the light refresh.

    Args:
        now: Current clock.
        last: When the refresh last started.

    Returns:
        True on the first run and again every six hours.
    """
    if last is None:
        return True
    return now - _aware(last) >= REFRESH_EVERY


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


def next_weekend(now: datetime) -> tuple[date, date]:
    """Return the Saturday and Sunday of the current or coming weekend.

    Args:
        now: Current clock.

    Returns:
        Saturday and Sunday in Europe/Lisbon.
    """
    local = _aware(now).astimezone(LISBON).date()
    if local.weekday() == 6:
        saturday = local - timedelta(days=1)
    else:
        saturday = local + timedelta(days=(5 - local.weekday()) % 7)
    return saturday, saturday + timedelta(days=1)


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
