"""Dedup merge, result stats, and scrape isolation."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.adapters import (
    DistanceDraft,
    EventDraft,
    ResultDraft,
    SkipAdapter,
    StopAndGoAdapter,
)
from sports_api.httpclient import FetchResult
from sports_api.models import Event, HistoricalEventStats, RaceDistance
from sports_api.pipeline import (
    _copy_timing,
    results_are_stable,
    run_adapter,
    store_results,
    upsert_event,
)


def _draft(source: str, municipality: str = "Sintra", certs: list[str] | None = None) -> EventDraft:
    """Draft."""
    return EventDraft(
        source_id=source,
        external_id=f"{source}-1",
        source_url=f"https://example.test/{source}",
        name="Trail Ficticio",
        start_date=date(2026, 6, 14),
        event_type="trail_running",
        sub_discipline="trail",
        region="mainland",
        municipality=municipality,
        registration_url="https://example.test/reg",
        results_url="https://example.test/results",
        certifications=certs or [],
        distances=[
            DistanceDraft(
                name="Curto",
                distance_km=18,
                sub_discipline="trail",
                price_cents=1500,
                opens_at=datetime(2026, 1, 1, tzinfo=UTC),
                closes_at=datetime(2026, 6, 1, tzinfo=UTC),
                spots_remaining=10,
            ),
        ],
    )


def test_missing_municipality_does_not_merge(session: Session) -> None:
    """Test missing municipality does not merge."""
    first = upsert_event(session, _draft("atrp", ""))
    second = upsert_event(session, _draft("stopandgo", ""))
    session.commit()
    assert first.id != second.id


def test_merge_precedence_and_stats(session: Session) -> None:
    """Test merge precedence and stats."""
    original = upsert_event(session, _draft("other"))
    session.commit()
    merged = upsert_event(session, _draft("atrp", certs=["ATRP", "ITRA"]))
    assert merged.id == original.id
    assert "ATRP" in merged.circuits_and_certifications
    timed = upsert_event(session, _draft("stopandgo"))
    assert timed.results_url == "https://example.test/results"
    distance = session.query(RaceDistance).filter_by(event_id=merged.id).one()
    checksum = store_results(
        session,
        merged,
        distance,
        [
            ResultDraft(
                bib_number="1",
                athlete_name="Ana Ficticia",
                status="finished",
                finish_clock="1:00:00",
                overall_rank=1,
            ),
            ResultDraft(bib_number="2", athlete_name="Bruno Ficticio", status="dnf"),
        ],
        "https://example.test/results",
    )
    again = store_results(
        session,
        merged,
        distance,
        [
            ResultDraft(
                bib_number="1",
                athlete_name="Ana Ficticia",
                status="finished",
                finish_clock="1:00:00",
            )
        ],
        "https://example.test/results",
    )
    assert again != checksum
    session.commit()


def test_result_stats_become_stable(session: Session) -> None:
    """Test result stats become stable."""
    merged = upsert_event(session, _draft("stopandgo"))
    session.commit()
    distance = session.query(RaceDistance).filter_by(event_id=merged.id).one()
    stable = store_results(
        session,
        merged,
        distance,
        [
            ResultDraft(
                bib_number="1",
                athlete_name="Ana Ficticia",
                status="finished",
                finish_clock="1:00:00",
            )
        ],
        "https://example.test/results",
    )
    session.commit()
    stats = session.query(HistoricalEventStats).one()
    assert stats.finisher_count == 1
    assert stats.winning_time_seconds == 3600
    event = session.get(Event, merged.id)
    assert event is not None
    assert results_are_stable(event, datetime.now(UTC)) is False
    assert results_are_stable(event, datetime.now(UTC) + timedelta(hours=25))
    assert stable == event.results_checksum


def test_adapter_failure_is_isolated(session: Session) -> None:
    """Test adapter failure is isolated."""
    page = FetchResult(
        url="https://example.test", status_code=200, body=b"{}", etag="", from_cache=False
    )
    skipped = run_adapter(session, SkipAdapter("lap2go"), page, None)
    failed = run_adapter(session, SkipAdapter("acorrer"), None, RuntimeError("boom"))
    missing = run_adapter(session, SkipAdapter("xistarca"), None, None)
    assert skipped.status == "skipped"
    assert failed.status == "failed"
    assert missing.status == "failed"


def test_timing_copy_skips_an_empty_results_url(session: Session) -> None:
    """A timing source can register a race before results exist."""
    draft = _draft("stopandgo")
    draft.results_url = ""
    event = upsert_event(session, draft)
    _copy_timing(event, draft)
    assert event.registration_url == "https://example.test/reg"
    assert event.results_url == ""


def test_run_adapter_stores_discovered_events(session: Session) -> None:
    """A parsed calendar page is written by the adapter runner."""
    page = FetchResult(
        url="https://example.test",
        status_code=200,
        body=b'{"events":[{"id":"9","name":"N","date":"2026-04-01"}]}',
        etag="",
        from_cache=False,
    )
    recorded = run_adapter(session, StopAndGoAdapter(), page, None)
    assert recorded.status == "success"
    session.commit()
