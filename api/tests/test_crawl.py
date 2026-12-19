"""One source scrape: commits, failures, and which event pages are read."""

from collections.abc import Callable
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from sports_api.crawl import run_source
from sports_api.httpclient import FetchResult
from sports_api.models import Event, ScrapeRun, SyncJob
from sports_api.models_ops import HttpCache
from sports_api.pipeline import upsert_event
from sports_api.worker import process_queue
from tests.crawlkit import LLM, NOW, FixedAdapter, listed, run_errors, serve


def test_run_counts_pages_and_records_detail_failures(session: Session) -> None:
    """Counters cover the calendar, and each failed event page is listed."""
    adapter = FixedAdapter(listed(0), listed(1), detail=RuntimeError("bad markup"))
    run_source(session, adapter, serve([], broken=("/e0",)), NOW, "events", LLM)
    run = session.query(ScrapeRun).one()
    assert (run.status, run.pages_fetched, run.raw_cards_found) == ("success", 1, 2)
    assert (run.events_seen, run.events_new) == (2, 2)
    assert sorted(run_errors(session)) == [
        "https://example.test/e0: HTTP 500",
        "https://example.test/e1: bad markup",
    ]


def test_calendar_failure_is_a_failed_run(session: Session) -> None:
    """A source whose calendar cannot be read has failed."""
    run_source(session, FixedAdapter(), serve([], broken=("lap2go",)), NOW, "events")
    run = session.query(ScrapeRun).one()
    assert run.status == "failed"
    assert "HTTP 500" in run.error_summary


def test_refresh_stores_only_near_events(session: Session) -> None:
    """A refresh skips races that are far away."""
    adapter = FixedAdapter(listed(0, days=10), listed(1, days=200))
    run_source(session, adapter, serve([]), NOW, "refresh")
    run = session.query(ScrapeRun).one()
    assert (run.raw_cards_found, run.events_seen) == (2, 1)


def test_a_crash_keeps_the_sources_before_it(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One failing source rolls back alone."""

    def crash(*_args: object) -> None:
        raise RuntimeError("disk full")

    job = SyncJob(kind="events", status="queued")
    session.add(job)
    session.commit()
    real = run_source

    def second_fails(
        db: Session, adapter: FixedAdapter, fetcher: Callable[[str], FetchResult], *rest: object
    ) -> None:
        real(db, adapter, fetcher, NOW, "events")
        if adapter.drafts[0].external_id == "e1":
            upsert_event(db, listed(2))
            crash(*rest)

    monkeypatch.setattr("sports_api.worker.run_source", second_fails)
    registry = {
        "a": FixedAdapter(listed(0)),
        "b": FixedAdapter(listed(1)),
        "c": FixedAdapter(listed(3)),
    }
    process_queue(session, dict(registry), serve([]), NOW)
    names = {row.name for row in session.query(Event).all()}
    assert names == {"Alfa", "Brava", "Dunas"}
    assert (job.status, job.error) == ("error", "disk full")


def test_details_rotate_oldest_first_and_respect_the_cap(session: Session) -> None:
    """Pages never read come first, then the oldest one that is due."""
    far = [listed(number) for number in range(4)]
    near = listed(0, days=5)
    for number, age in ((0, timedelta(days=1)), (1, timedelta(days=9)), (2, timedelta(days=2))):
        session.add(HttpCache(url=f"https://example.test/e{number}", fetched_at=NOW - age))
    session.commit()
    calls: list[str] = []
    run_source(session, FixedAdapter(near, *far[1:]), serve(calls), NOW, "events")
    assert calls[1:] == [f"https://example.test/e{number}" for number in (3, 1, 0)]
    calls.clear()
    capped = LLM.model_copy(update={"detail_page_cap": 1})
    run_source(session, FixedAdapter(near, *far[1:]), serve(calls), NOW, "events", capped)
    assert calls[1:] == ["https://example.test/e3"]
