"""Merge edges and the worker lock."""

import pytest
from sqlalchemy.orm import Session

from sports_api.db import make_engine, make_session_factory
from sports_api.httpclient import FetchResult
from sports_api.main import __getattr__ as load_attr
from sports_api.pipeline import upsert_event
from sports_api.settings import Settings
from sports_api.worker import job_lock, run_once
from tests.test_pipeline import _draft


def test_merge_edges(session: Session) -> None:
    """Repeated upserts from the same or secondary source merge cleanly."""
    first = upsert_event(session, _draft("stopandgo"))
    again = upsert_event(session, _draft("stopandgo"))
    assert again.id == first.id
    bare = _draft("atrp")
    bare.distances = []
    bare.registration_url = ""
    bare.results_url = ""
    merged = upsert_event(session, bare)
    assert merged.id == first.id


def test_lock_busy_and_idle(session: Session, settings: Settings) -> None:
    """A busy advisory lock skips the worker tick and missing main attrs raise."""
    other = make_session_factory(make_engine(settings))()
    with job_lock(other, "events") as locked:
        assert locked
        other.commit()  # The lock outlives the work session's transactions.
        assert run_once(session, settings, lambda url: FetchResult(url, 200, b"", "", False)) == 0
    with job_lock(session, "events") as free:
        assert free
    other.close()
    with pytest.raises(AttributeError):
        load_attr("missing")
