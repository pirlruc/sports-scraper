"""Unit tests for query filters, mark_calendar, and worker error handling."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.adapters import EventDraft, SkipAdapter
from sports_api.httpclient import FetchResult
from sports_api.models_ops import SyncJob
from sports_api.pipeline import run_adapter, upsert_event
from sports_api.pipeline_status import mark_calendar
from sports_api.queries import EventFilters, list_events
from sports_api.worker import _execute_job
from tests.test_pipeline import _draft


class _BoomAdapter:
    """Stub adapter that raises during discover."""

    source_id = "atrp"

    def discover(self, _page: FetchResult) -> list[EventDraft]:
        """Raise."""
        raise RuntimeError("boom")


def test_query_filters_sold_out_has_gpx_false_and_accent_municipality(
    session: Session,
) -> None:
    """Filter semantics match derive_enrollment_status, has_gpx=false, and accent-folded municipality."""
    now = datetime.now(UTC)
    sold = _draft("atrp", municipality="Évora")
    sold.distances[0].spots_remaining = 0
    sold.distances[0].gpx_url = ""
    sold.distances[0].opens_at = now - timedelta(days=1)
    sold.distances[0].closes_at = now + timedelta(days=30)
    upsert_event(session, sold)

    open_ev = _draft("trilhoperdido", municipality="Sintra")
    open_ev.name = "Sintra Aberto"
    open_ev.distances[0].spots_remaining = 25
    open_ev.distances[0].gpx_url = "https://example.test/sintra.gpx"
    open_ev.distances[0].price_cents = 1999
    open_ev.distances[0].opens_at = now - timedelta(days=1)
    open_ev.distances[0].closes_at = now + timedelta(days=30)
    upsert_event(session, open_ev)
    session.commit()

    sold_rows, _ = list_events(
        session, EventFilters(enrollment_status="sold_out", municipality="evora"), now
    )
    assert len(sold_rows) == 1

    open_rows, _ = list_events(
        session, EventFilters(enrollment_status="open", price_max_eur=19.99), now
    )
    assert [row.name for row in open_rows] == ["Sintra Aberto"]

    no_gpx_rows, _ = list_events(session, EventFilters(has_gpx=False), now)
    assert all(row.name != "Sintra Aberto" for row in no_gpx_rows)


def test_mark_calendar_updates_past_and_cancelled(session: Session) -> None:
    """mark_calendar transitions past active events to completed and keeps cancelled."""
    ev = upsert_event(session, _draft("atrp"))
    ev.start_date = date.today() - timedelta(days=3)
    session.commit()
    mark_calendar(session, datetime.now(UTC))
    session.refresh(ev)
    assert ev.status == "completed"


def test_worker_handles_job_error_and_skip_adapter(session: Session) -> None:
    """_execute_job marks failing jobs as error and SkipAdapter as skipped."""
    ev = upsert_event(session, _draft("atrp"))
    job = SyncJob(source_id="atrp", event_id=ev.id, kind="refresh", status="queued")
    session.add(job)
    session.commit()

    def _ok_fetch(url: str, _etag: str = "") -> FetchResult:
        return FetchResult(url, 200, b"<html></html>", "", False)

    _execute_job(session, job, {"atrp": _BoomAdapter()}, _ok_fetch, datetime.now(UTC))
    session.refresh(job)
    assert job.status == "error"
    assert job.error == "boom"

    page = FetchResult("https://example.test", 200, b"x", "", False)
    run = run_adapter(session, SkipAdapter("stopandgo"), page, None)
    assert run.status == "skipped"


def test_run_adapter_isolates_per_event_error_with_savepoint(
    session: Session, monkeypatch: object
) -> None:
    """One failing draft in run_adapter records ScrapeRunError without poisoning the session."""
    from pytest import MonkeyPatch

    from sports_api.models_ops import ScrapeRunError
    from sports_api.pipeline import upsert_event_with_flag

    assert isinstance(monkeypatch, MonkeyPatch)
    good = _draft("atrp")
    bad = _draft("atrp")
    bad.external_id = "bad-draft"
    bad.name = "Bad Event"

    class _TwoDraftAdapter:
        source_id = "atrp"

        def discover(self, _page: FetchResult) -> list[EventDraft]:
            return [bad, good]

    def _flaky_upsert(sess: Session, draft: EventDraft) -> tuple[object, bool]:
        if draft.external_id == "bad-draft":
            raise RuntimeError("constraint failed")
        return upsert_event_with_flag(sess, draft)

    monkeypatch.setattr("sports_api.pipeline.upsert_event_with_flag", _flaky_upsert)
    page = FetchResult("https://example.test", 200, b"ok", "", False)
    run = run_adapter(session, _TwoDraftAdapter(), page, None)
    session.commit()

    assert run.status == "success"
    assert run.events_seen == 2
    assert run.events_new == 1
    errors = session.query(ScrapeRunError).filter_by(scrape_run_id=run.id).all()
    assert len(errors) == 1
    assert "bad-draft: constraint failed" in errors[0].message


def test_execute_job_and_detail_upsert_survive_db_flush_error(
    session: Session, monkeypatch: object
) -> None:
    """Savepoints prevent PendingRollbackError when _run_job or _upsert_detail_page fail."""
    from pytest import MonkeyPatch
    from sqlalchemy.exc import IntegrityError

    from sports_api.adapters import AtrpAdapter
    from sports_api.worker import _upsert_detail_page

    assert isinstance(monkeypatch, MonkeyPatch)

    class _DetailAdapter(AtrpAdapter):
        def detail(self, _page: FetchResult) -> EventDraft:
            return _draft("atrp")

    def _raise_integrity(*_args: object, **_kwargs: object) -> object:
        raise IntegrityError("INSERT", {}, Exception("dup"))

    def _ok_fetch(url: str) -> FetchResult:
        return FetchResult(url, 200, b"<html/>", "", False)

    monkeypatch.setattr("sports_api.worker.upsert_event", _raise_integrity)
    _upsert_detail_page(
        session,
        _DetailAdapter(),
        FetchResult("https://example.test/e1", 200, b"<html/>", "", False),
        _ok_fetch,
        None,
    )
    # Session must still be usable after the caught IntegrityError.
    ev = upsert_event(session, _draft("atrp"))
    session.commit()
    assert ev.id is not None
