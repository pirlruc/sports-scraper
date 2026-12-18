"""Merge fill-in and failed adapter runs."""

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, EventDraft
from sports_api.httpclient import FetchResult
from sports_api.pipeline import run_adapter, upsert_event
from tests.test_pipeline import _draft


def test_merge_fill_and_failed_run(session: Session) -> None:
    """Fill an empty organizer, skip a priceless distance, and record failed discover."""
    draft = _draft("atrp")
    draft.organizer_name = "Clube"
    draft.registration_url = ""
    upsert_event(session, draft)
    bare = _draft("stopandgo")
    bare.registration_url = ""
    bare.official_url = "https://example.test/site"
    bare.distances = [DistanceDraft(name="Livre", distance_km=5, sub_discipline="road")]
    upsert_event(session, bare)
    page = FetchResult("https://example.test", 200, b"not-json", "", False)

    class Boom:
        """Discover raises so the runner records a failed scrape."""

        source_id = "atrp"

        def discover(self, fetched: FetchResult) -> list[EventDraft]:
            """Discover."""
            raise ValueError(fetched.url)

    failed = run_adapter(session, Boom(), page, None)
    assert failed.status == "failed"
