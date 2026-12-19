"""Upsert and StopAndGo skip behavior."""

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, StopAndGoAdapter
from sports_api.httpclient import FetchResult
from sports_api.models import RaceDistance
from sports_api.pipeline import run_adapter, upsert_event
from tests.test_pipeline import _draft


def test_upsert_replaces_distances(session: Session) -> None:
    """Upserting an event with a new distance list updates stored distances."""
    event = upsert_event(session, _draft("atrp"))
    replacement = _draft("atrp")
    replacement.distances = [DistanceDraft(name="Longo", distance_km=42, sub_discipline="trail")]
    upsert_event(session, replacement)
    rows = session.query(RaceDistance).filter_by(event_id=event.id).all()
    assert all(row.is_active for row in rows), "a partial page switches nothing off"
    replacement.distances_complete = True
    upsert_event(session, replacement)
    rows = session.query(RaceDistance).filter_by(event_id=event.id).all()
    assert {row.name for row in rows if row.is_active} == {"Longo"}
    assert len([row for row in rows if not row.is_active]) == 1


def test_stopandgo_discover_is_skipped(session: Session) -> None:
    """Stop and Go does not store events from a calendar page."""
    page = FetchResult(
        url="https://example.test",
        status_code=200,
        body=b'{"events":[{"id":"9","name":"N","date":"2026-04-01"}]}',
        etag="",
        from_cache=False,
    )
    recorded = run_adapter(session, StopAndGoAdapter(), page, None)
    assert recorded.status == "skipped"
