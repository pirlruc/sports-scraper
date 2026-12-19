"""A poorer page never erases what a richer one stored."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft
from sports_api.models import RaceDistance, ScrapeRun
from sports_api.pipeline import upsert_event
from sports_api.pipeline_status import mark_calendar, source_says_cancelled
from sports_api.worker import expire_stuck
from tests.test_pipeline import _draft


def test_missing_values_keep_the_stored_ones(session: Session) -> None:
    rich = _draft("atrp")
    rich.distances = [
        DistanceDraft(
            name="Longo",
            distance_km=42,
            sub_discipline="trail",
            elevation_gain_m=2100,
            cutoff_minutes=600,
            itra_points=2,
            surface_type="dirt",
            spots_remaining=5,
            utmb_index_category="50K",
        )
    ]
    event = upsert_event(session, rich)
    poor = _draft("atrp")
    poor.distances = [
        DistanceDraft(name="42 km", distance_km=42, sub_discipline="trail", spots_remaining=0)
    ]
    upsert_event(session, poor)
    row = session.query(RaceDistance).filter_by(event_id=event.id).one()
    assert (row.name, row.elevation_gain_m, row.cutoff_minutes) == ("Longo", 2100, 600)
    assert (row.itra_points, row.surface_type, row.utmb_index_category) == (2, "dirt", "50K")
    assert row.spots_remaining == 0, "zero is a stated value"


def test_a_second_source_does_not_switch_distances_off(session: Session) -> None:
    event = upsert_event(session, _draft("atrp"))
    other = _draft("lap2go")
    other.distances = [DistanceDraft(name="Longo", distance_km=42, sub_discipline="trail")]
    other.distances_complete = True
    assert upsert_event(session, other).id == event.id
    rows = session.query(RaceDistance).filter_by(event_id=event.id).all()
    assert len(rows) == 2 and all(row.is_active for row in rows)


def test_a_missing_place_is_filled_by_the_next_source(session: Session) -> None:
    first = upsert_event(session, _draft("atrp", ""))
    second = _draft("lap2go", "Sintra")
    second.latitude, second.longitude = 38.8, -9.38
    merged = upsert_event(session, second)
    assert merged.id == first.id
    assert (merged.municipality, merged.coords_precision) == ("Sintra", "exact")


def test_placeless_matching_is_strict(session: Session) -> None:
    """Without a place, another date or a second listing of one source stays apart."""
    first = upsert_event(session, _draft("atrp", ""))
    later = _draft("lap2go", "")
    later.start_date += timedelta(days=1)
    assert upsert_event(session, later).id != first.id
    sibling = _draft("atrp", "")
    sibling.external_id = "atrp-2"
    assert upsert_event(session, sibling).id != first.id


def test_an_event_seen_again_is_confirmed(session: Session) -> None:
    event = upsert_event(session, _draft("atrp"))
    now = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)
    event.last_seen_at = now - timedelta(days=5)
    mark_calendar(session, now, timedelta(days=7))
    session.refresh(event)
    assert event.status == "upcoming"
    mark_calendar(session, now)
    session.refresh(event)
    assert event.status == "unconfirmed"
    assert upsert_event(session, _draft("atrp")).status == "upcoming"


def test_only_a_cancelled_race_is_cancelled() -> None:
    draft = _draft("atrp")
    draft.description = "Inscricao cancelada ate 5 dias antes tem reembolso."
    assert not source_says_cancelled(draft)
    draft.description = "A prova foi cancelada."
    assert source_says_cancelled(draft)


def test_orphaned_runs_expire(session: Session) -> None:
    now = datetime(2026, 6, 1, tzinfo=UTC)
    run = ScrapeRun(source_id="atrp", status="running", started_at=now - timedelta(hours=3))
    session.add(run)
    session.commit()
    expire_stuck(session, now)
    session.refresh(run)
    assert run.status == "failed"
