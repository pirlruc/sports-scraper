"""Jobs of the operator page reach the worker."""

from sqlalchemy.orm import Session

from sports_api.httpclient import FetchResult
from sports_api.models import ScrapeRun, SyncJob
from sports_api.settings import Settings
from sports_api.worker import run_once


def _page(url: str) -> FetchResult:
    """Answer with a page that has no race."""
    return FetchResult(url=url, status_code=200, body=b"<html></html>", etag="", from_cache=False)


def test_every_public_job_kind_runs(session: Session, settings: Settings) -> None:
    """The operator page asks for ``full`` and ``source``. Both used to wait for ever."""
    quiet = settings.model_copy(update={"schedule_enabled": False})
    session.add(SyncJob(kind="source", status="queued", source_id="werun"))
    session.commit()
    assert run_once(session, quiet, _page) == 1
    assert [run.source_id for run in session.query(ScrapeRun)] == ["werun"]
    session.add(SyncJob(kind="full", status="queued"))
    session.commit()
    assert run_once(session, quiet, _page) == 1
    assert len({run.source_id for run in session.query(ScrapeRun)}) > 5
    assert {job.status for job in session.query(SyncJob)} == {"done"}


def test_a_source_that_is_off_never_reads_the_others(session: Session, settings: Settings) -> None:
    """A job for an opt-in source fails with a reason. It used to read every source."""
    quiet = settings.model_copy(update={"schedule_enabled": False})
    job = SyncJob(kind="source", status="queued", source_id="fpatletismo")
    session.add(job)
    session.commit()
    run_once(session, quiet, _page)
    assert (job.status, job.error) == ("error", "source is not enabled: fpatletismo")
    assert session.query(ScrapeRun).count() == 0
