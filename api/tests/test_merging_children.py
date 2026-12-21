"""Distances and phases of a merged race."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.merging import merge_events
from sports_api.models import (
    EnrollmentWindow,
    Event,
    RaceDistance,
)
from tests.mergekit import make_pair
from tests.rows import make_distance


def _window(
    event: Event, distance: RaceDistance | None, phase: str, cents: int
) -> EnrollmentWindow:
    """Return a phase of an event or of a distance."""
    return EnrollmentWindow(
        event_id=event.id,
        race_distance_id=None if distance is None else distance.id,
        phase_name=phase,
        opens_at=datetime(2026, 1, 1, tzinfo=UTC),
        closes_at=datetime(2026, 7, 1, tzinfo=UTC),
        price_cents=cents,
    )


def test_distances_and_phases_are_combined(session: Session) -> None:
    """One distance keeps both price lists. A run and a walk of one length stay two."""
    keep, gone = make_pair(session)
    ten, near_ten = make_distance(keep, 10, "10k"), make_distance(gone, 10, "10k")
    near_ten.name = near_ten.normalized_name = "corrida principal"
    near_ten.distance_km, near_ten.sub_discipline, near_ten.elevation_gain_m = 10.2, "road", 80
    ten.sub_discipline = "road"
    walk = make_distance(gone, 10, "10k")
    walk.name = walk.normalized_name = "caminhada"
    walk.sub_discipline = "walk"
    five, same_five = make_distance(keep, 5, "5k"), make_distance(gone, 5, "5k")
    same_five.max_participants = 300
    session.add_all((ten, near_ten, walk, five, same_five))
    session.flush()
    walk_id = walk.id
    federated = _window(gone, near_ten, "normal", 1200)
    federated.federated_price_cents = 900
    session.add_all(
        (
            _window(keep, ten, "normal", 1100),
            federated,
            _window(gone, near_ten, "tardia", 1500),
            _window(gone, walk, "normal", 500),
            _window(keep, None, "geral", 700),
            _window(gone, None, "geral", 800),
            _window(gone, None, "extra", 900),
        )
    )
    session.commit()
    keep_id, ten_id, five_id = keep.id, ten.id, five.id
    merge_events(session, keep_id, gone.id)
    distances = {row.id: row for row in session.scalars(select(RaceDistance))}
    assert set(distances) == {ten_id, five_id, walk_id}
    assert distances[ten_id].elevation_gain_m == 80
    assert distances[five_id].max_participants == 300
    windows = session.scalars(select(EnrollmentWindow)).all()
    assert {row.event_id for row in windows} == {keep_id}
    assert {(row.race_distance_id, row.phase_name): row.price_cents for row in windows} == {
        (ten_id, "normal"): 1100,
        (ten_id, "tardia"): 1500,
        (walk_id, "normal"): 500,
        (None, "geral"): 700,
        (None, "extra"): 900,
    }
    assert [row.federated_price_cents for row in windows if row.price_cents == 1100] == [900]
