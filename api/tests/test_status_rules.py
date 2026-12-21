"""When a race is confirmed, cancelled, or abandoned by its scrape."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.models import ScrapeRun
from sports_api.pipeline import upsert_event
from sports_api.pipeline_status import mark_calendar, source_says_cancelled
from sports_api.worker import expire_orphans
from tests.test_pipeline import _draft


def test_an_event_seen_again_is_confirmed(session: Session) -> None:
    """A listed event leaves the unconfirmed state."""
    event = upsert_event(session, _draft("atrp"))
    now = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)
    event.last_seen_at = now - timedelta(days=5)
    mark_calendar(session, now, timedelta(days=7))
    session.refresh(event)
    assert event.status == "upcoming"
    mark_calendar(session, now)
    session.refresh(event)
    assert event.status == "unconfirmed"
    assert upsert_event(session, _draft("atrp")).status == "upcoming"


def test_only_a_cancelled_race_is_cancelled() -> None:
    """Policy text about cancellations is not a cancellation."""
    draft = _draft("atrp")
    draft.description = "Inscricao cancelada ate 5 dias antes tem reembolso."
    assert not source_says_cancelled(draft)
    draft.description = "A prova foi cancelada."
    assert source_says_cancelled(draft)


def test_orphaned_runs_expire(session: Session) -> None:
    """A run left open by a crash is closed as failed."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    run = ScrapeRun(source_id="atrp", status="running", started_at=now - timedelta(minutes=3))
    session.add(run)
    session.commit()
    expire_orphans(session, now)
    session.refresh(run)
    assert run.status == "failed"
