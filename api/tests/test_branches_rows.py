"""Watchlist totals and merge fill-in."""

import uuid

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, EventDraft
from sports_api.httpclient import FetchResult
from sports_api.models import RaceResult, ResultLink, TrackedEntity
from sports_api.pipeline import run_adapter, store_results, upsert_event
from sports_api.present_tracked import _add_result_totals, _Totals
from sports_api.schemas import TrackedSummaryOut
from sports_api.settings import Settings
from tests.callapi import call
from tests.readjson import read_model
from tests.test_api import _client, _event
from tests.test_pipeline import _draft


def test_unfinished_link_skips_totals(session: Session, settings: Settings) -> None:
    """A non-finish and a finish without pace stay out of the pace average."""
    event = _event(session)
    distance = event.distances[0]
    dnf = RaceResult(
        event_id=event.id,
        race_distance_id=distance.id,
        athlete_name="Nuno",
        normalized_athlete_name="nuno",
        status="dnf",
    )
    slow = RaceResult(
        event_id=event.id,
        race_distance_id=distance.id,
        athlete_name="Rita",
        normalized_athlete_name="rita",
        status="finished",
        overall_rank=9,
    )
    session.add_all([dnf, slow])
    session.flush()
    entity = TrackedEntity(entity_type="athlete", display_name="Rita", aliases=[])
    session.add(entity)
    session.flush()
    session.add(
        ResultLink(tracked_entity_id=entity.id, race_result_id=dnf.id, kind="link", score=100)
    )
    session.add(
        ResultLink(tracked_entity_id=entity.id, race_result_id=slow.id, kind="link", score=100)
    )
    session.commit()
    client = _client(settings)
    summary = call(
        client,
        "GET",
        f"/api/v1/tracked/{entity.id}/results",
        headers={"X-API-Key": settings.api_key},
    )
    assert read_model(summary, TrackedSummaryOut).average_pace_sec_per_km is None


def test_merge_fill_and_empty_results(session: Session) -> None:
    """Fill an empty organizer, skip a priceless distance, and store no rows."""
    draft = _draft("atrp")
    draft.organizer_name = "Clube"
    draft.registration_url = ""
    event = upsert_event(session, draft)
    bare = _draft("stopandgo")
    bare.registration_url = ""
    bare.official_url = "https://example.test/site"
    bare.distances = [DistanceDraft(name="Livre", distance_km=5, sub_discipline="road")]
    upsert_event(session, bare)
    distance = event.distances[0]
    store_results(session, event, distance, [], "https://example.test/results")
    again = store_results(session, event, distance, [], "https://example.test/results")
    assert again
    page = FetchResult("https://example.test", 200, b"not-json", "", False)

    class Boom:
        """Discover raises so the runner records a failed scrape."""

        source_id = "atrp"

        def discover(self, fetched: FetchResult) -> list[EventDraft]:
            """Discover."""
            raise ValueError(fetched.url)

    failed = run_adapter(session, Boom(), page, None)
    assert failed.status == "failed"


def test_totals_skip_a_missing_distance(session: Session) -> None:
    """A result whose distance row is gone does not add kilometres."""
    result = RaceResult(
        race_distance_id=uuid.uuid4(),
        athlete_name="Ana",
        normalized_athlete_name="ana",
        status="finished",
    )
    totals = _Totals()
    _add_result_totals(session, result, totals)
    assert totals.km == 0.0
    assert totals.podiums == 0
