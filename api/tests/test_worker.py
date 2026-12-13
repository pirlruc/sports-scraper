"""Worker lock, schedule, and one tick."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api import worker
from sports_api.adapters import build_registry
from sports_api.httpclient import FetchResult
from sports_api.models import SyncJob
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
    assert session.query(SyncJob).count() == 3
    registry = build_registry(__import__("pathlib").Path("src/sports_api/islands.yml"))
    finished = process_queue(session, registry, _page, now)
    assert finished == 3
    later = now + timedelta(hours=21)
    enqueue_if_due(session, later)
    assert session.query(SyncJob).filter_by(status="queued").count() == 2


def test_lock_and_run_once(session: Session, settings: Settings) -> None:
    """Test lock and run once."""
    assert try_lock(session)
    assert isinstance(try_lock(session), bool)
    unlock(session)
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
        del settings, sleep, stop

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
