"""Merges that repeat, are refused, or have to wait."""

import uuid
from datetime import date

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from sports_api.db import make_engine
from sports_api.merging import merge_events
from sports_api.models import (
    Event,
    EventAlias,
    MergeDismissal,
)
from sports_api.schedule import lock_key
from sports_api.settings import Settings
from sports_api.suggestions import dismiss_pair
from tests.mergekit import DAY, make_pair, refused_code
from tests.rows import make_event


def test_a_repeated_merge_changes_nothing(session: Session) -> None:
    """A second click, and a chain of merges, both lead to the last kept event."""
    keep, gone = make_pair(session)
    last = make_event("Corrida Final", DAY)
    session.add(last)
    session.commit()
    keep_id, gone_id, last_id = keep.id, gone.id, last.id
    merge_events(session, keep_id, gone_id)
    assert merge_events(session, keep_id, gone_id).id == keep_id
    merge_events(session, last_id, keep_id)
    assert {row.event_id for row in session.scalars(select(EventAlias))} == {last_id}


def test_refused_merges(session: Session) -> None:
    """A bad pair is refused, and a third event with the same key is reported."""
    keep, gone = make_pair(session)
    third = make_event("Corrida Ficticia", DAY, district="Beja")
    third.slug, keep.municipality, gone.municipality = "terceira", "", "Beja"
    later = make_event("Corrida Ficticia", date(2027, 8, 1))
    session.add_all((third, later))
    session.commit()
    keep_id, gone_id, later_id = keep.id, gone.id, later.id
    assert refused_code(session, keep_id, keep_id) == "same_event"
    assert refused_code(session, uuid.uuid4(), gone_id) == "not_found"
    assert refused_code(session, keep_id, uuid.uuid4()) == "not_found"
    assert refused_code(session, keep_id, later_id) == "different_editions"
    assert refused_code(session, keep_id, gone_id) == "duplicate_event"


def test_a_merge_waits_for_the_worker(
    session: Session, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While a crawl holds the lock, the merge is refused and nothing moves."""
    monkeypatch.setattr("sports_api.merging._WAIT", "50ms")
    keep, gone = make_pair(session)
    session.commit()
    keep_id, gone_id = keep.id, gone.id
    engine = make_engine(settings)
    with engine.connect() as held:
        held.execute(text("SELECT pg_advisory_lock(:key)"), {"key": lock_key("events")})
        assert refused_code(session, keep_id, gone_id) == "catalog_busy"
    engine.dispose()
    assert session.get(Event, gone_id) is not None


def test_dismissed_pairs_follow_the_kept_event(session: Session) -> None:
    """A pair told apart stays so. The merged pair itself is forgotten."""
    keep, gone = make_pair(session)
    other = make_event("Outra Corrida", DAY)
    session.add(other)
    session.commit()
    keep_id, gone_id, other_id = keep.id, gone.id, other.id
    dismiss_pair(session, gone_id, other_id)
    dismiss_pair(session, keep_id, gone_id)
    merge_events(session, keep_id, gone_id)
    pairs = session.scalars(select(MergeDismissal)).all()
    assert [{row.low_id, row.high_id} for row in pairs] == [{keep_id, other_id}]
