"""The demo catalog covers the explorer filters."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.models import Event
from sports_api.seed import seed_if_requested
from sports_api.settings import Settings


def test_seed_covers_regions_modalities_and_years(settings: Settings, session: Session) -> None:
    """Twelve fictional races span three regions, six modalities, and two years."""
    seeded = settings.model_copy(update={"seed_demo": True})
    seed_if_requested(seeded)
    seed_if_requested(seeded)
    session.expire_all()
    events = list(session.scalars(select(Event)).all())
    assert len(events) == 12
    assert len({row.region for row in events}) == 3
    assert len({row.event_type for row in events}) == 6
    assert {row.edition_year for row in events} >= {2026, 2027}
    assert any(row.latitude is None for row in events)
