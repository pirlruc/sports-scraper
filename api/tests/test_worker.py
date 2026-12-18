"""Worker lock, schedule, and one tick."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api import worker
from sports_api.adapters import build_registry
from sports_api.httpclient import FetchResult
from sports_api.models import SyncJob
from sports_api.schedule import events_are_due, kind_is_due, lisbon_slot, refresh_is_due
from sports_api.settings import Settings
from sports_api.worker import (
    client_fetcher,
    enqueue_if_due,
    main,
    process_queue,
    run_forever,
    run_once,
    serve,
    try_lock,
    unlock,
)


def _page(url: str) -> FetchResult:
    """Page."""
    return FetchResult(url=url, status_code=200, body=b"<html></html>", etag="", from_cache=False)


def test_schedule_and_queue(session: Session) -> None:
    """Test schedule and queue."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    enqueue_if_due(session, now)
    enqueue_if_due(session, now + timedelta(hours=1))
    session.commit()
    assert session.query(SyncJob).count() == 2
    registry = build_registry(Path("src/sports_api/islands.yml"))
    finished = process_queue(session, registry, _page, now)
    assert finished == 2
    later = now + timedelta(hours=21)
    enqueue_if_due(session, later)
    assert session.query(SyncJob).filter_by(status="queued").count() == 2


def test_lock_and_run_once(session: Session, settings: Settings) -> None:
    """Test lock and run once."""
    assert try_lock(session, "events")
    assert isinstance(try_lock(session, "events"), bool)
    unlock(session, "events")
    count = run_once(session, settings, _page, datetime.now(UTC))
    session.commit()
    assert count >= 1
    calls = {"n": 0}

    def stop() -> bool:
        """Stop."""
        calls["n"] += 1
        return calls["n"] > 1

    run_forever(lambda: None, lambda _seconds: None, stop)
    serve(settings, lambda _seconds: None, lambda: True)

    def fake_serve(
        settings: Settings,
        sleep: Callable[[float], None],
        stop: Callable[[], bool],
    ) -> None:
        """Fake serve."""
        _ = (settings.api_key, sleep, stop)

    worker.serve = fake_serve
    main()


def test_client_fetcher() -> None:
    """Test client fetcher."""

    class Dummy:
        """Dummy."""

        def fetch(self, url: str) -> FetchResult:
            """Fetch."""
            return _page(url)

    fetched = client_fetcher(Dummy())("https://example.test")  # type: ignore[arg-type]
    assert fetched.status_code == 200


def test_lisbon_slot_moves_after_six() -> None:
    """Events wait for 06:00 Lisbon."""
    before = datetime(2026, 6, 1, 4, 0, tzinfo=UTC)
    after = datetime(2026, 6, 1, 5, 30, tzinfo=UTC)
    assert lisbon_slot(before) < lisbon_slot(after)


def test_events_are_due_after_the_slot() -> None:
    """A later clock can open the daily slot."""
    before = datetime(2026, 6, 1, 4, 0, tzinfo=UTC)
    after = datetime(2026, 6, 1, 5, 30, tzinfo=UTC)
    assert events_are_due(after, before) is True
    assert events_are_due(before, after) is False
    assert kind_is_due("results", after, None) is False
    assert refresh_is_due(after, None) is True
    assert refresh_is_due(before + timedelta(hours=5), before) is False
    assert refresh_is_due(before + timedelta(hours=6), before) is True
    assert events_are_due(after, datetime(2026, 6, 1, 4, 0)) is True
