"""The seeded race has a profile with no network."""

from callapi import call, samples_of
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_api import _client

from sports_api.config import Settings
from sports_api.elevation import DEMO_GPX_URL
from sports_api.models import EventChange, RaceDistance
from sports_api.seed import seed_if_requested


def test_the_seeded_distance_answers_its_elevation(settings: Settings, session: Session) -> None:
    """The address never resolves, so the track comes from the package, not a 502."""
    seed_if_requested(settings.model_copy(update={"seed_demo": True}))
    session.expire_all()
    distance = session.scalars(select(RaceDistance).where(RaceDistance.gpx_url != "")).one()
    assert distance.gpx_url == DEMO_GPX_URL
    answer = call(_client(settings), "GET", f"/api/v1/distances/{distance.id}/elevation")
    assert answer.status_code == 200
    samples = samples_of(answer)
    assert samples[0][0] == 0.0
    assert len(samples) == 40
    assert max(point[1] for point in samples) > 300


def test_another_address_is_not_read_from_disk(session: Session, settings: Settings) -> None:
    """Only the demo address is a file. A stored address cannot name one."""
    seed_if_requested(settings.model_copy(update={"seed_demo": True}))
    session.expire_all()
    distance = session.scalars(select(RaceDistance).where(RaceDistance.gpx_url != "")).one()
    distance.gpx_url = "file:///etc/passwd"
    session.commit()
    answer = call(_client(settings), "GET", f"/api/v1/distances/{distance.id}/elevation")
    assert answer.status_code == 502


def test_the_seed_exercises_the_feed(settings: Settings, session: Session) -> None:
    """The commit triggers number and stamp the change that the seed stores."""
    seed_if_requested(settings.model_copy(update={"seed_demo": True}))
    session.expire_all()
    (change,) = session.scalars(select(EventChange)).all()
    assert change.feed_seq >= 2**32
