"""Lisbon event slot. Results are not collected by this service."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

LISBON = ZoneInfo("Europe/Lisbon")
# One key: two crawls at once would break the delay between requests to a site.
# `event_feed` is taken by the commit triggers of the change feed (migration a3c7e9f1b254).
LOCK_KEYS = {"events": 814001, "refresh": 814001, "event_feed": 814002}
DISCOVER_EVERY = timedelta(days=7)
SYNC_EVERY = timedelta(hours=48)
REFRESH_EVERY = timedelta(hours=24)


def lock_key(kind: str) -> int:
    """Return the advisory-lock key for one job name.

    Args:
        kind: ``events``, ``refresh``, or ``event_feed``.

    Returns:
        A stable integer key.
    """
    return LOCK_KEYS[kind]


@dataclass(frozen=True)
class Cadence:
    """How often each job runs."""

    events: timedelta = SYNC_EVERY
    refresh: timedelta = REFRESH_EVERY
    discovery: timedelta = DISCOVER_EVERY


def kind_is_due(
    kind: str, now: datetime, last: datetime | None, cadence: Cadence | None = None
) -> bool:
    """Return whether a job should be queued.

    Args:
        kind: ``events``, ``refresh``, or ``discovery``.
        now: Current clock.
        last: When this job last started.
        cadence: Job intervals. Defaults to 48 hours and 24 hours.

    Returns:
        True when that job's window has elapsed.
    """
    every = cadence or Cadence()
    if kind == "events":
        return events_are_due(now, last, every.events)
    if kind == "refresh":
        return refresh_is_due(now, last, every.refresh)
    if kind == "discovery":
        return events_are_due(now, last, every.discovery)
    return False


def events_are_due(now: datetime, last: datetime | None, every: timedelta = SYNC_EVERY) -> bool:
    """Return whether a full sync is due at the latest 06:00 Europe/Lisbon slot.

    Args:
        now: Current clock.
        last: When the event sync last started.
        every: Interval between full syncs.

    Returns:
        True when the interval has passed, counted between 06:00 slots.
    """
    if last is None:
        return True
    elapsed = lisbon_slot(now).date() - lisbon_slot(last).date()
    return elapsed >= every


def refresh_is_due(now: datetime, last: datetime | None, every: timedelta = REFRESH_EVERY) -> bool:
    """Return whether the light refresh of near events is due.

    Args:
        now: Current clock.
        last: When the refresh last started.
        every: Interval between refreshes.

    Returns:
        True on the first run and again after each interval.
    """
    if last is None:
        return True
    return now - _aware(last) >= every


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
