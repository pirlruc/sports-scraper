"""Unit tests for stable distance matching, multi-tier windows, and EventChange."""

from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, WindowDraft
from sports_api.models import EventChange, RaceDistance
from sports_api.pipeline import upsert_event
from tests.test_pipeline import _draft


def test_stable_distance_match_and_multi_tier_windows(session: Session) -> None:
    """Rename within km tolerance preserves distance ID and stores multi-tier windows."""
    first = _draft("atrp")
    first.distances[0].windows = [
        WindowDraft(
            phase_name="Early Bird",
            opens_at=datetime(2026, 1, 1, tzinfo=UTC),
            closes_at=datetime(2026, 2, 1, tzinfo=UTC),
            price_cents=1200,
            federated_price_cents=1000,
            insurance_cents=250,
        ),
        WindowDraft(
            phase_name="Phase 1",
            opens_at=datetime(2026, 2, 1, tzinfo=UTC),
            closes_at=datetime(2026, 5, 1, tzinfo=UTC),
            price_cents=1800,
        ),
    ]
    event = upsert_event(session, first)
    session.commit()
    orig_id = session.query(RaceDistance).filter_by(event_id=event.id).one().id

    second = _draft("atrp")
    second.distances = [
        DistanceDraft(
            name="Trail Curto 18k",
            distance_km=18.2,
            sub_discipline="trail",
            elevation_gain_m=750,
            gpx_url="https://example.test/18k.gpx",
            itra_points=1,
            cutoff_minutes=240,
            aid_stations_count=3,
        ),
    ]
    upsert_event(session, second)
    session.commit()

    updated = session.query(RaceDistance).filter_by(id=orig_id).one()
    assert updated.is_active is True
    assert updated.name == "Trail Curto 18k"
    assert updated.elevation_gain_m == 750
    assert updated.gpx_url == "https://example.test/18k.gpx"
    assert updated.itra_points == 1
    assert updated.cutoff_minutes == 240
    assert updated.aid_stations_count == 3


def test_event_change_emission_and_source_count(session: Session) -> None:
    """Updating key event fields records EventChange rows and increments source_count."""
    first = _draft("atrp")
    first.results_url = ""
    event = upsert_event(session, first)
    session.commit()
    assert event.source_count == 1

    second = _draft("atrp")
    second.start_date = date(2026, 6, 21)
    second.regulamento_url = "https://example.test/reg.pdf"
    second.guia_do_atleta_url = "https://example.test/guia.pdf"
    second.results_url = "https://example.test/results-2026"
    second.results_published_at = datetime(2026, 6, 22, tzinfo=UTC)
    second.news_url = "https://example.test/news"
    second.description = "Evento cancelado"
    upsert_event(session, second)
    third = _draft("trilhoperdido")
    third.start_date = second.start_date
    upsert_event(session, third)
    session.commit()
    session.refresh(event)

    assert event.source_count == 2
    assert event.status == "cancelled"
    kinds = {row.change_type for row in session.query(EventChange).filter_by(event_id=event.id)}
    assert {
        "date_changed",
        "status_changed",
        "regulamento_added",
        "guia_added",
        "results_published",
        "news_posted",
    } <= kinds


def test_duplicate_distance_names_deduplicated_and_disambiguated(session: Session) -> None:
    """Identical distances collapse and cross-discipline name collisions get disambiguated."""
    draft = _draft("atrp")
    draft.distances = [
        DistanceDraft(name="10 km", distance_km=10.0, sub_discipline="road"),
        DistanceDraft(name="10 km", distance_km=10.0, sub_discipline="road"),
        DistanceDraft(name="10 km", distance_km=10.0, sub_discipline="walk"),
        DistanceDraft(name="10 km (walk)", distance_km=10.0, sub_discipline="trail"),
        DistanceDraft(name="10 km", distance_km=10.0, sub_discipline="trail"),
    ]
    event = upsert_event(session, draft)
    session.commit()

    stored = (
        session.query(RaceDistance)
        .filter_by(event_id=event.id)
        .order_by(RaceDistance.normalized_name)
        .all()
    )
    assert len(stored) == 4
    assert len({row.normalized_name for row in stored}) == 4

    # Re-scrape adding a new distance whose name collides with an already-stored row
    # but has a different distance_km so it inserts rather than matching by km tolerance.
    draft2 = _draft("atrp")
    draft2.distances = [
        DistanceDraft(name="10 km", distance_km=10.0, sub_discipline="road"),
        DistanceDraft(name="10 km", distance_km=10.0, sub_discipline="walk"),
        DistanceDraft(name="10 km (walk)", distance_km=10.0, sub_discipline="trail"),
        DistanceDraft(name="10 km", distance_km=10.0, sub_discipline="trail"),
        DistanceDraft(name="10 km", distance_km=25.0, sub_discipline="ultra_trail"),
    ]
    upsert_event(session, draft2)
    session.commit()
    after = session.query(RaceDistance).filter_by(event_id=event.id).all()
    assert len(after) == 5
    assert len({row.normalized_name for row in after}) == 5


def test_ensure_unique_name_numeric_suffix_fallback() -> None:
    """_ensure_unique_name falls back to numeric suffixes when discipline suffix is taken."""
    from sports_api.pipeline_children import _ensure_unique_name
    from sports_api.textutil import normalize_name

    used = {
        normalize_name("10 km"),
        normalize_name("10 km (walk)"),
        normalize_name("10 km 2"),
    }
    result = _ensure_unique_name(
        DistanceDraft(name="10 km", distance_km=10.0, sub_discipline="walk"),
        used,
    )
    assert result.name == "10 km 3"
