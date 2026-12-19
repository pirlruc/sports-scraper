"""Health reports event totals and the latest successful scrape."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.health import health_report
from sports_api.models import Event, ScrapeRun, SyncJob
from tests.rows import make_event


def test_health_uses_the_newest_success_and_the_events_job(session: Session) -> None:
    """A later success replaces an earlier one, and a refresh job is not a full sync."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    session.add(_event())
    session.add(_run("atrp", "success", now - timedelta(days=2), seen=3))
    session.add(_run("atrp", "failed", now - timedelta(days=1), seen=1))
    session.add(_run("atrp", "success", now, seen=9))
    session.add(_job("refresh", now))
    session.add(_job("events", now - timedelta(hours=1)))
    session.commit()
    report = health_report(session)
    assert report.events_total == 1
    assert report.adapters["atrp"] == now.isoformat()
    assert report.sources["atrp"].events_seen == 9
    assert report.sources["atrp"].last_success == now.isoformat()
    assert report.last_full_sync == (now - timedelta(hours=1)).isoformat()


def test_an_unfinished_events_job_is_not_a_full_sync(session: Session) -> None:
    """A done events job with no finish time does not count."""
    session.add(SyncJob(kind="events", status="done"))
    session.commit()
    assert health_report(session).last_full_sync is None


def test_only_a_job_over_every_source_is_a_full_sync(session: Session) -> None:
    """The button of the operator page counts. A job for one source does not."""
    now = datetime.now(UTC)
    one = _job("source", now)
    one.source_id = "atrp"
    session.add_all([one, _job("full", now - timedelta(hours=2))])
    session.commit()
    assert health_report(session).last_full_sync == (now - timedelta(hours=2)).isoformat()


def _event() -> Event:
    """Event."""
    event = make_event("Saude")
    return event


def _run(source: str, status: str, finished: datetime, seen: int) -> ScrapeRun:
    """Run."""
    return ScrapeRun(
        source_id=source,
        status=status,
        started_at=finished,
        finished_at=finished,
        events_seen=seen,
    )


def _job(kind: str, finished: datetime) -> SyncJob:
    """Job."""
    return SyncJob(kind=kind, status="done", finished_at=finished)
