"""Cancelled, completed, and unconfirmed marks."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from sports_api.adapters import EventDraft
from sports_api.httpclient import FetchResult
from sports_api.models import Event
from sports_api.pipeline import run_adapter, upsert_event
from sports_api.pipeline_status import mark_calendar
from tests.test_pipeline import _draft


def test_cancelad_stays_cancelled(session: Session) -> None:
    """A page that says the race was cancelled is not later completed."""
    draft = _draft("atrp")
    draft.name = "Prova cancelada"
    stored = upsert_event(session, draft)
    assert stored.status == "cancelled"
    mark_calendar(session, datetime(2026, 12, 17, tzinfo=UTC))
    assert stored.status == "cancelled"


def test_a_past_event_is_completed(session: Session) -> None:
    """The daily pass completes an event whose end date has passed."""
    event = upsert_event(session, _draft("other"))
    event.end_date = date(2026, 12, 1)
    event.status = "upcoming"
    mark_calendar(session, datetime(2026, 12, 17, tzinfo=UTC))
    session.flush()
    assert event.status == "completed"


def test_a_missed_future_event_is_unconfirmed(session: Session) -> None:
    """Three missed mornings unconfirm a race that has not started."""
    event = upsert_event(session, _draft("other"))
    event.start_date = date(2026, 12, 30)
    event.end_date = date(2026, 12, 30)
    event.last_seen_at = datetime(2026, 12, 1, tzinfo=UTC)
    event.status = "upcoming"
    mark_calendar(session, datetime(2026, 12, 17, tzinfo=UTC))
    session.flush()
    assert event.status == "unconfirmed"


def test_refresh_keeps_only_the_next_sixty_days(session: Session) -> None:
    """A light refresh does not store an event outside the window."""

    class One:
        """One draft in June."""

        source_id = "atrp"

        def discover(self, page: FetchResult) -> list[EventDraft]:
            """Discover."""
            _ = page.url
            return [_draft("atrp")]

    page = FetchResult("https://example.test", 200, b"", "", False)
    recorded = run_adapter(
        session,
        One(),
        page,
        None,
        within_days=60,
        now=datetime(2026, 1, 1, tzinfo=UTC),
    )
    assert recorded.status == "success"
    assert session.query(Event).count() == 0
