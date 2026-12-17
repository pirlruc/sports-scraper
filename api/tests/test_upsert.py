"""Distance rows that already have results survive a later sync."""

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, ResultDraft, StopAndGoAdapter
from sports_api.httpclient import FetchResult
from sports_api.models import RaceDistance
from sports_api.pipeline import run_adapter, store_results, upsert_event
from tests.test_pipeline import _draft


def test_a_distance_with_results_is_kept(session: Session) -> None:
    """A later sync does not delete a distance that already has results."""
    event = upsert_event(session, _draft("atrp"))
    distance = session.query(RaceDistance).filter_by(event_id=event.id).one()
    store_results(
        session,
        event,
        distance,
        [ResultDraft(bib_number="1", athlete_name="Ana Ficticia", status="finished")],
        "https://example.test/results",
    )
    replacement = _draft("atrp")
    replacement.distances = [DistanceDraft(name="Longo", distance_km=42, sub_discipline="trail")]
    upsert_event(session, replacement)
    names = {row.name for row in session.query(RaceDistance).filter_by(event_id=event.id)}
    assert names == {"Curto", "Longo"}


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
