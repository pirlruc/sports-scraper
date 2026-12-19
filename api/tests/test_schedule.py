"""Sync cadence and the Lisbon slot."""

from datetime import UTC, datetime, timedelta

from sports_api.schedule import events_are_due, kind_is_due, lisbon_slot, refresh_is_due
from sports_api.settings import Settings
from sports_api.worker import _cadence


def test_lisbon_slot_moves_after_six() -> None:
    """Events wait for 06:00 Lisbon."""
    before = datetime(2026, 6, 1, 4, 0, tzinfo=UTC)
    after = datetime(2026, 6, 1, 5, 30, tzinfo=UTC)
    assert lisbon_slot(before) < lisbon_slot(after)


def test_events_run_every_second_slot() -> None:
    """A full sync waits for the configured number of 06:00 slots."""
    first = datetime(2026, 6, 1, 5, 30, tzinfo=UTC)
    assert events_are_due(first, None) is True
    assert events_are_due(first + timedelta(hours=24), first) is False
    assert events_are_due(datetime(2026, 6, 3, 4, 30, tzinfo=UTC), first) is False
    assert events_are_due(datetime(2026, 6, 3, 5, 1, tzinfo=UTC), first) is True
    assert events_are_due(datetime(2026, 6, 3, 5, 1), first, timedelta(days=7)) is False


def test_refresh_interval_is_configurable(settings: Settings) -> None:
    """The refresh follows its own interval, and unknown kinds never run."""
    start = datetime(2026, 6, 1, 4, 0, tzinfo=UTC)
    assert refresh_is_due(start, None) is True
    assert refresh_is_due(start + timedelta(hours=23), start) is False
    assert refresh_is_due(start + timedelta(hours=24), start) is True
    quick = _cadence(settings.model_copy(update={"refresh_interval_hours": 6}))
    assert kind_is_due("refresh", start + timedelta(hours=6), start, quick) is True
    assert kind_is_due("results", start, None) is False
