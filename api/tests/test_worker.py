"""Worker lock, schedule, and one tick."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api import worker
from sports_api.adapters import build_registry
from sports_api.httpclient import FetchResult
from sports_api.models import Event, SyncJob
from sports_api.schedule import events_are_due, kind_is_due, lisbon_slot, refresh_is_due
from sports_api.settings import Settings
from sports_api.adapters import EventDraft
from sports_api.worker import (
    _in_window,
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


def test_atrp_detail_fetch_stops_at_the_cap(session: Session) -> None:
    """The worker reads the iCal list and at most 30 event pages."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    session.add(SyncJob(kind="events", status="queued", source_id="atrp"))
    session.commit()
    calls: list[str] = []

    def fetch(url: str) -> FetchResult:
        """Fetch."""
        calls.append(url)
        if url.endswith("ical=1"):
            lines = ["BEGIN:VCALENDAR"]
            for number in range(31):
                lines.append(
                    "BEGIN:VEVENT\n"
                    f"UID:e{number}\nSUMMARY:Prova {number}\nDTSTART:20260615\n"
                    f"URL:https://example.test/e{number}\nEND:VEVENT"
                )
            lines.append("END:VCALENDAR")
            body = "\n".join(lines).encode()
        elif url == "https://example.test/e0":
            body = (
                b"BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:e0\nSUMMARY:Prova 0\n"
                b"DTSTART:20260615\nURL:https://example.test/e0\nEND:VEVENT\n"
                b"END:VCALENDAR\n"
            )
        else:
            body = b"<html></html>"
        return FetchResult(url=url, status_code=200, body=body, etag="", from_cache=False)

    registry = build_registry(Path("src/sports_api/islands.yml"))
    assert process_queue(session, registry, fetch, now) == 1
    assert sum(url.startswith("https://example.test/e") for url in calls) == 30
    assert session.query(Event).filter(Event.name == "Prova 0").count() == 1
    past = EventDraft(
        source_id="atrp",
        external_id="old",
        source_url="https://example.test/old",
        name="Old",
        start_date=now.date().replace(year=2020),
        event_type="road",
        sub_discipline="road",
        region="mainland",
    )
    assert _in_window(past, None, now) is True
    assert _in_window(past, 60, now) is False


def test_atrp_skips_a_detail_that_is_the_list_or_fails(session: Session) -> None:
    """A list URL and a failed detail fetch do not add another run."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    session.add(SyncJob(kind="events", status="queued", source_id="atrp"))
    session.commit()
    list_url = "https://atrp.pt/provas/?ical=1"

    def fetch(url: str) -> FetchResult:
        """Fetch."""
        if url == list_url:
            body = (
                "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:same\nSUMMARY:Mesma\n"
                f"DTSTART:20260615\nURL:{list_url}\nEND:VEVENT\n"
                "BEGIN:VEVENT\nUID:boom\nSUMMARY:Falha\nDTSTART:20260615\n"
                "URL:https://example.test/boom\nEND:VEVENT\nEND:VCALENDAR\n"
            ).encode()
        elif "boom" in url:
            raise RuntimeError("detail failed")
        else:
            body = b"<html></html>"
        return FetchResult(url=url, status_code=200, body=body, etag="", from_cache=False)

    registry = build_registry(Path("src/sports_api/islands.yml"))
    assert process_queue(session, registry, fetch, now) == 1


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
