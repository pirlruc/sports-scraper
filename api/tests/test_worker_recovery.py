"""The worker outlives its errors and closes what a stopped one left."""

import logging
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from sports_api import worker
from sports_api.adapters import build_registry
from sports_api.db import make_engine, make_session_factory
from sports_api.httpclient import FetchResult
from sports_api.models import SyncJob
from sports_api.settings import Settings
from sports_api.worker import process_queue, run_forever, run_once, serve


def _page(url: str) -> FetchResult:
    """Return an empty page."""
    return FetchResult(url, 200, b"<html></html>", "", False)


def test_the_wait_doubles_while_ticks_fail_and_then_resets(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Six failures reach the longest wait. One good tick ends it."""
    # The logging setup of Alembic turns off every logger that exists before it.
    monkeypatch.setattr(logging.getLogger("sports_api.worker"), "disabled", False)
    waits: list[float] = []

    def tick() -> None:
        """Fail six times."""
        if len(waits) < 6:
            raise RuntimeError("not a database error")

    run_forever(tick, waits.append, lambda: len(waits) == 8)
    assert waits == [60, 120, 240, 480, 900, 900, 60, 60]
    assert [record.levelname for record in caplog.records] == ["ERROR"] * 6


def test_the_tick_after_an_unexpected_error_runs(
    session: Session, settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The first tick raises. The second one finishes the queued job."""
    mine = settings.model_copy(update={"schedule_enabled": False, "cache_dir": tmp_path})
    session.add(SyncJob(kind="other", status="queued"))
    session.add(SyncJob(kind="source", source_id="unknown", status="queued"))
    session.commit()
    ticks: list[float] = []

    def flaky(*args: object, **kwargs: object) -> int:
        """Raise once."""
        if not ticks:
            raise RuntimeError("boom")
        _ = (args, kwargs)
        with make_session_factory(make_engine(mine))() as other:
            return run_once(other, mine, _page)

    monkeypatch.setattr(worker, "run_once", flaky)
    serve(mine, ticks.append, lambda: len(ticks) == 2)
    session.expire_all()
    done = session.query(SyncJob).filter_by(source_id="unknown").one()
    assert (ticks, done.status) == ([60, 60], "error")
    assert (tmp_path / "worker.heartbeat").is_file()


def test_a_restarted_worker_closes_the_interrupted_job_first(session: Session) -> None:
    """The lane only runs its own kinds, oldest first."""
    session.add(SyncJob(kind="events", status="running", started_at=datetime.now(UTC)))
    session.add(SyncJob(kind="refresh", source_id="atrp", status="queued"))
    session.commit()
    registry = build_registry(Path("src/sports_api/islands.yml"))
    now = datetime.now(UTC)
    assert process_queue(session, registry, _page, now, lane="events") == 0
    states = {job.kind: job.status for job in session.query(SyncJob)}
    assert states == {"events": "error", "refresh": "queued"}
    assert process_queue(session, registry, _page, now, lane="refresh") == 1
