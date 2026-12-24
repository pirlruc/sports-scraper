"""Dedup merge and scrape isolation."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, EventDraft, SkipAdapter
from sports_api.httpclient import FetchResult
from sports_api.pipeline import run_adapter, upsert_event


def _draft(source: str, municipality: str = "Sintra", certs: list[str] | None = None) -> EventDraft:
    """Draft."""
    return EventDraft(
        source_id=source,
        external_id=f"{source}-1",
        source_url=f"https://example.test/{source}",
        name="Trail Ficticio",
        start_date=date(2026, 6, 14),
        event_type="trail",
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


def test_same_source_row_is_found_again(session: Session) -> None:
    """A source identifier always leads back to its event."""
    first = upsert_event(session, _draft("atrp", ""))
    again = upsert_event(session, _draft("atrp", ""))
    assert again.id == first.id


def test_a_village_does_not_replace_the_town(session: Session) -> None:
    """A calendar can name only the village, after its page named the town too."""
    event = upsert_event(session, _draft("atrp", "Igreja Nova, Mafra"))
    assert (event.municipality, event.locality) == ("Mafra", "Igreja Nova")
    upsert_event(session, _draft("atrp", "Igreja Nova"))
    assert (event.municipality, event.locality) == ("Mafra", "Igreja Nova")
    upsert_event(session, _draft("atrp", "Santa Cita (Tomar)"))
    assert (event.municipality, event.locality) == ("Tomar", "Santa Cita")
    upsert_event(session, _draft("atrp", "Évora"))
    assert (event.municipality, event.locality) == ("Évora", "")


def test_circuits_of_a_source_and_of_the_name(session: Session) -> None:
    """Both count, and a second reading adds nothing twice."""
    draft = _draft("fpatletismo")
    draft.name, draft.circuits = "Best Trail Series Ficticia", ["Circuito de Trail da FPA"]
    event = upsert_event(session, draft)
    upsert_event(session, draft)
    assert event.circuits == ["Best Trail Series", "Circuito de Trail da FPA"]


def test_merge_precedence(session: Session) -> None:
    """Test merge precedence across sources."""
    original = upsert_event(session, _draft("other"))
    session.commit()
    merged = upsert_event(session, _draft("atrp", certs=["ATRP", "ITRA"]))
    assert merged.id == original.id
    assert "ATRP" in merged.circuits_and_certifications
    timed = upsert_event(session, _draft("stopandgo"))
    assert timed.results_url == "https://example.test/results"
    session.commit()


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
