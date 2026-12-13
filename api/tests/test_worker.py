"""Worker lock, schedule, and one tick."""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api import worker
from sports_api.adapters import build_registry
from sports_api.httpclient import FetchResult
from sports_api.models import Event, EventSource, RaceDistance, SyncJob
from sports_api.schedule import event_needs_results, events_are_due, lisbon_slot, results_are_due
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


def test_lisbon_slot_and_results_window() -> None:
    """Events wait for 06:00 Lisbon, and results stay inside 14 days."""
    before = datetime(2026, 6, 1, 4, 0, tzinfo=UTC)
    after = datetime(2026, 6, 1, 5, 30, tzinfo=UTC)
    assert lisbon_slot(before) < lisbon_slot(after)
    assert events_are_due(after, before) is True
    assert events_are_due(before, after) is False
    assert results_are_due(after, before) is True
    assert results_are_due(before + timedelta(minutes=30), before) is False
    fresh = _event(datetime(2026, 6, 1, tzinfo=UTC).date())
    assert event_needs_results(fresh, datetime(2026, 6, 1, tzinfo=UTC)) is True
    assert event_needs_results(_event(None), datetime(2026, 6, 1, tzinfo=UTC)) is False
    future = _event(datetime(2026, 6, 2, tzinfo=UTC).date())
    assert event_needs_results(future, datetime(2026, 6, 1, tzinfo=UTC)) is False
    old = _event(datetime(2026, 5, 1, tzinfo=UTC).date())
    assert event_needs_results(old, datetime(2026, 6, 1, tzinfo=UTC)) is False
    fresh.results_checksum = "abc"
    fresh.results_stable_at = datetime(2026, 5, 30, tzinfo=UTC)
    assert event_needs_results(fresh, datetime(2026, 6, 1, tzinfo=UTC)) is False


def test_results_fetch_skips_a_stable_sibling(session: Session) -> None:
    """Only the in-window event is downloaded."""
    now = datetime(2026, 6, 10, tzinfo=UTC)
    live = _stored(session, "live", now.date(), "https://example.test/live")
    _stored(session, "old", datetime(2026, 5, 1, tzinfo=UTC).date(), "https://example.test/old")
    session.add(SyncJob(kind="results", source_id="stopandgo", status="queued"))
    session.commit()
    seen: list[str] = []

    def fetch(url: str) -> FetchResult:
        """Record the URL and return one leaderboard row."""
        seen.append(url)
        body = b'{"results":[{"name":"Ana Ficticia","time":"1:40:00"}]}'
        return FetchResult(url, 200, body, "", False)

    registry = build_registry(Path("src/sports_api/islands.yml"))
    assert process_queue(session, registry, fetch, now) == 1
    assert seen == ["https://example.test/live"]
    assert live.results_checksum
    assert lisbon_slot(datetime(2026, 6, 1, 12, 0)) == lisbon_slot(
        datetime(2026, 6, 1, 12, 0, tzinfo=UTC)
    )


def test_results_fetch_errors(session: Session) -> None:
    """A failed download and a bad leaderboard do not abort the job."""
    now = datetime(2026, 6, 10, tzinfo=UTC)
    _stored(session, "boom", now.date(), "https://example.test/boom")
    bare = _stored(session, "bare", now.date(), "")
    bare.results_url = ""
    nodist = _event(now.date())
    nodist.slug = "nodist"
    nodist.results_url = "https://example.test/nodist"
    session.add(nodist)
    session.flush()
    session.add(EventSource(event_id=nodist.id, source_id="stopandgo", external_id="nodist"))
    session.add(SyncJob(kind="results", source_id="stopandgo", status="queued"))
    session.commit()
    registry = build_registry(Path("src/sports_api/islands.yml"))

    def boom(url: str) -> FetchResult:
        """Fail the download."""
        raise RuntimeError(url)

    assert process_queue(session, registry, boom, now) == 1
    session.add(SyncJob(kind="results", source_id="stopandgo", status="queued"))
    session.commit()

    def bad(url: str) -> FetchResult:
        """Return a document the parser rejects."""
        return FetchResult(url, 200, b"not-json", "", False)

    assert process_queue(session, registry, bad, now) == 1
    session.add(SyncJob(kind="results", source_id="stopandgo", status="queued"))
    session.add(SyncJob(kind="results", source_id="lap2go", status="queued"))
    skipped = _event(now.date())
    skipped.slug = "skip"
    skipped.results_url = "https://example.test/skip"
    session.add(skipped)
    session.flush()
    session.add(EventSource(event_id=skipped.id, source_id="lap2go", external_id="skip"))
    session.commit()

    def board(url: str) -> FetchResult:
        """Return one leaderboard row."""
        body = b'{"results":[{"name":"Ana Ficticia","time":"1:40:00"}]}'
        return FetchResult(url, 200, body, "", False)

    assert process_queue(session, registry, board, now) == 2


def _event(end: date | None) -> Event:
    """Build an event that is not attached to a session."""
    return Event(
        name="Prova",
        slug="prova",
        normalized_name="prova",
        event_type="road_running",
        sub_discipline="road",
        region="mainland",
        start_date=datetime(2026, 6, 1, tzinfo=UTC).date(),
        edition_year=2026,
        end_date=end,
    )


def _stored(session: Session, slug: str, end: date, url: str) -> Event:
    """Persist an event the results worker can see."""
    event = _event(end)
    event.slug = slug
    event.results_url = url
    session.add(event)
    session.flush()
    session.add(EventSource(event_id=event.id, source_id="stopandgo", external_id=slug))
    session.add(
        RaceDistance(
            event_id=event.id,
            name="10k",
            distance_km=10,
            distance_bucket="10k",
        ),
    )
    return event
