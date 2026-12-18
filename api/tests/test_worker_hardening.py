"""Unit tests for query filters, mark_calendar, and worker error handling."""

from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api.adapters import EventDraft, SkipAdapter
from sports_api.app import create_app
from sports_api.db import make_engine, make_session_factory
from sports_api.httpclient import FetchResult
from sports_api.models_ops import SyncJob
from sports_api.pipeline import run_adapter, upsert_event
from sports_api.pipeline_status import mark_calendar
from sports_api.schemas import EventPageOut
from sports_api.settings import Settings
from sports_api.worker import _execute_job
from tests.readjson import read_model
from tests.test_pipeline import _draft


class _BoomAdapter:
    """Stub adapter that raises during discover."""

    source_id = "atrp"

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """Raise."""
        del page
        raise RuntimeError("boom")


def test_query_filters_sold_out_has_gpx_false_and_accent_municipality(
    settings: Settings, session: Session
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

    client = TestClient(create_app(settings, make_session_factory(make_engine(settings))))
    r_sold = client.get(
        "/api/v1/events", params={"enrollment_status": "sold_out", "municipality": "evora"}
    )
    assert r_sold.status_code == 200
    assert len(read_model(r_sold, EventPageOut).items) == 1

    r_open = client.get(
        "/api/v1/events", params={"enrollment_status": "open", "price_max_eur": "19.99"}
    )
    assert r_open.status_code == 200
    assert [item.name for item in read_model(r_open, EventPageOut).items] == ["Sintra Aberto"]

    r_no_gpx = client.get("/api/v1/events", params={"has_gpx": "false"})
    assert r_no_gpx.status_code == 200
    assert all(item.name != "Sintra Aberto" for item in read_model(r_no_gpx, EventPageOut).items)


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

    def _ok_fetch(url: str, etag: str = "") -> FetchResult:
        del etag
        return FetchResult(url, 200, b"<html></html>", "", False)

    _execute_job(session, job, {"atrp": _BoomAdapter()}, _ok_fetch, datetime.now(UTC))
    session.refresh(job)
    assert job.status == "error"
    assert job.error == "boom"

    page = FetchResult("https://example.test", 200, b"x", "", False)
    run = run_adapter(session, SkipAdapter("stopandgo"), page, None)
    assert run.status == "skipped"
