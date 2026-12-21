"""An operator merges two rows of one race. References, facts, and refusals."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.merging import merge_events
from sports_api.models import (
    Event,
    EventAlias,
    EventChange,
    EventSource,
    EventSubmission,
    SyncJob,
)
from tests.mergekit import DAY, make_pair


def _count(
    session: Session, model: type[EventSource | EventChange | SyncJob], ident: uuid.UUID
) -> int:
    """Count the rows of an event."""
    stmt = select(func.count()).select_from(model).where(model.event_id == ident)
    return int(session.scalar(stmt) or 0)


def test_every_reference_moves(session: Session) -> None:
    """Sources, changes, jobs, submissions, and older aliases follow the kept event."""
    keep, gone = make_pair(session)
    keep_id, gone_id, gone_slug, before = keep.id, gone.id, gone.slug, keep.updated_at
    older = uuid.uuid4()
    submission = EventSubmission(
        name="x", start_date=DAY, event_type="road", region="mainland", approved_event_id=gone_id
    )
    session.add_all(
        (
            EventSource(event_id=keep_id, source_id="atrp", external_id="1"),
            EventSource(event_id=gone_id, source_id="fpatletismo", external_id="2"),
            EventChange(event_id=gone_id, change_type="news_posted", old_value="", new_value="n"),
            SyncJob(kind="event", event_id=gone_id),
            EventAlias(old_id=older, old_slug="mais-antiga", event_id=gone_id),
            submission,
        )
    )
    session.commit()
    kept = merge_events(session, keep_id, gone_id)
    assert (kept.id, kept.source_count, kept.updated_at > before) == (keep_id, 2, True)
    assert session.get(Event, gone_id) is None
    counts = _count(session, EventSource, keep_id), _count(session, SyncJob, keep_id)
    assert counts == (2, 1)
    session.refresh(submission)
    assert submission.approved_event_id == keep_id
    aliases = session.execute(select(EventAlias.old_slug, EventAlias.event_id)).all()
    assert sorted(map(tuple, aliases)) == sorted([("mais-antiga", keep_id), (gone_slug, keep_id)])
    kinds = session.scalars(select(EventChange.change_type)).all()
    assert sorted(kinds) == ["merged", "news_posted"]


def test_blanks_are_filled_and_own_facts_stay(session: Session) -> None:
    """The kept event has no town, so it takes the whole place of the duplicate."""
    keep, gone = make_pair(session)
    keep.name = gone.name
    keep.normalized_name = gone.normalized_name
    keep.municipality, keep.district, keep.status = "", "", "unconfirmed"
    keep.organizer_name, gone.organizer_name = "Clube A", "Clube B"
    keep.competitions, gone.competitions = ["b"], ["a", "b"]
    keep.price_min_cents, keep.price_max_cents = 1000, 1200
    gone.price_min_cents, gone.price_max_cents = 800, 1100
    gone.official_url, gone.has_showers = "https://example.test/", True
    gone.latitude = 38.8
    session.commit()
    kept = merge_events(session, keep.id, gone.id)
    assert (kept.municipality, kept.district, kept.latitude) == ("Sintra", "Lisboa", 38.8)
    assert (kept.organizer_name, kept.official_url) == ("Clube A", "https://example.test/")
    assert (kept.price_min_cents, kept.price_max_cents) == (800, 1200)
    assert (kept.competitions, kept.has_showers, kept.status) == (["a", "b"], True, "upcoming")


def test_a_cancelled_duplicate_cancels(session: Session) -> None:
    """One source saying cancelled is enough."""
    keep, gone = make_pair(session)
    gone.status = "cancelled"
    session.commit()
    assert merge_events(session, keep.id, gone.id).status == "cancelled"
