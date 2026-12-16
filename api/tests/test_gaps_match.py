"""Matcher, merge edges, and the worker lock."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy.orm import Session

from sports_api.db import make_engine, make_session_factory
from sports_api.httpclient import FetchResult
from sports_api.main import __getattr__ as load_attr
from sports_api.matching import link_kind, name_score, refresh_links
from sports_api.models import Event, RaceDistance, RaceResult, TrackedEntity
from sports_api.pipeline import results_are_stable, upsert_event
from sports_api.settings import Settings
from sports_api.textutil import normalize_name
from sports_api.worker import run_once, try_lock
from tests.test_pipeline import _draft


def test_matcher_and_merge(session: Session, settings: Settings) -> None:
    """Test matcher and merge."""
    assert name_score("Ana Ficticia", ["Ana Ficticia"]) == 100
    assert link_kind(10, settings) is None
    assert link_kind(85, settings) == "suggestion"
    first = upsert_event(session, _draft("stopandgo"))
    again = upsert_event(session, _draft("stopandgo"))
    assert again.id == first.id
    bare = _draft("atrp")
    bare.distances = []
    bare.registration_url = ""
    bare.results_url = ""
    upsert_event(session, bare)
    empty = Event(
        name="Vazio",
        slug="vazio",
        normalized_name="vazio",
        event_type="road_running",
        sub_discipline="road",
        region="mainland",
        start_date=date(2026, 1, 1),
        edition_year=2026,
    )
    assert results_are_stable(empty, datetime.now(UTC)) is False
    distance = session.query(RaceDistance).first()
    assert distance is not None
    session.add(
        RaceResult(
            event_id=first.id,
            race_distance_id=distance.id,
            athlete_name="Ana Ficticia",
            normalized_athlete_name=normalize_name("Ana Ficticia"),
            team_name="Clube",
            normalized_team_name="clube",
            status="dns",
        ),
    )
    session.add(TrackedEntity(entity_type="team", display_name="Clube", aliases=[]))
    session.add(TrackedEntity(entity_type="athlete", display_name="Nobody", aliases=["Nope"]))
    session.commit()
    assert refresh_links(session, settings) >= 1


def test_lock_busy_and_idle(session: Session, settings: Settings) -> None:
    """Test lock busy and idle."""
    other = make_session_factory(make_engine(settings))()
    assert try_lock(other, "events")
    assert try_lock(other, "results")
    assert run_once(session, settings, lambda url: FetchResult(url, 200, b"", "", False)) == 0
    other.close()
    with pytest.raises(AttributeError):
        load_attr("missing")
