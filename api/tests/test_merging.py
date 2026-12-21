"""An operator merges two rows of one race. Nothing of the duplicate is lost."""

import uuid
from dataclasses import replace
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from sports_api.adapters_types import EventDraft
from sports_api.db import make_engine
from sports_api.merging import merge_events
from sports_api.models import (
    EnrollmentWindow,
    Event,
    EventAlias,
    EventChange,
    EventSource,
    EventSubmission,
    MergeDismissal,
    RaceDistance,
    SyncJob,
)
from sports_api.pipeline import upsert_event
from sports_api.present import ApiError
from sports_api.schedule import lock_key
from sports_api.settings import Settings
from sports_api.suggestions import dismiss_pair
from tests.rows import make_distance, make_event
from tests.test_pipeline import _draft

DAY = date(2026, 8, 1)


def _pair(session: Session) -> tuple[Event, Event]:
    """Store two rows of one race."""
    keep = make_event("Corrida Ficticia", DAY)
    gone = make_event("GP Corrida Ficticia", DAY)
    session.add_all((keep, gone))
    session.flush()
    return keep, gone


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


def _refused(session: Session, keep: uuid.UUID, gone: uuid.UUID) -> str:
    """Return the code of a refused merge."""
    with pytest.raises(ApiError) as caught:
        merge_events(session, keep, gone)
    session.rollback()
    return caught.value.code


def _count(
    session: Session, model: type[EventSource | EventChange | SyncJob], ident: uuid.UUID
) -> int:
    """Count the rows of an event."""
    stmt = select(func.count()).select_from(model).where(model.event_id == ident)
    return int(session.scalar(stmt) or 0)


def test_every_reference_moves(session: Session) -> None:
    """Sources, changes, jobs, submissions, and older aliases follow the kept event."""
    keep, gone = _pair(session)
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


def test_distances_and_phases_are_combined(session: Session) -> None:
    """One distance keeps both price lists. A run and a walk of one length stay two."""
    keep, gone = _pair(session)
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


def test_blanks_are_filled_and_own_facts_stay(session: Session) -> None:
    """The kept event has no town, so it takes the whole place of the duplicate."""
    keep, gone = _pair(session)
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
    keep, gone = _pair(session)
    gone.status = "cancelled"
    session.commit()
    assert merge_events(session, keep.id, gone.id).status == "cancelled"


def test_a_repeated_merge_changes_nothing(session: Session) -> None:
    """A second click, and a chain of merges, both lead to the last kept event."""
    keep, gone = _pair(session)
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
    keep, gone = _pair(session)
    third = make_event("Corrida Ficticia", DAY, district="Beja")
    third.slug, keep.municipality, gone.municipality = "terceira", "", "Beja"
    later = make_event("Corrida Ficticia", date(2027, 8, 1))
    session.add_all((third, later))
    session.commit()
    keep_id, gone_id, later_id = keep.id, gone.id, later.id
    assert _refused(session, keep_id, keep_id) == "same_event"
    assert _refused(session, uuid.uuid4(), gone_id) == "not_found"
    assert _refused(session, keep_id, uuid.uuid4()) == "not_found"
    assert _refused(session, keep_id, later_id) == "different_editions"
    assert _refused(session, keep_id, gone_id) == "duplicate_event"


def test_a_merge_waits_for_the_worker(
    session: Session, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While a crawl holds the lock, the merge is refused and nothing moves."""
    monkeypatch.setattr("sports_api.merging._WAIT", "50ms")
    keep, gone = _pair(session)
    session.commit()
    keep_id, gone_id = keep.id, gone.id
    engine = make_engine(settings)
    with engine.connect() as held:
        held.execute(text("SELECT pg_advisory_lock(:key)"), {"key": lock_key("events")})
        assert _refused(session, keep_id, gone_id) == "catalog_busy"
    engine.dispose()
    assert session.get(Event, gone_id) is not None


def test_dismissed_pairs_follow_the_kept_event(session: Session) -> None:
    """A pair told apart stays so. The merged pair itself is forgotten."""
    keep, gone = _pair(session)
    other = make_event("Outra Corrida", DAY)
    session.add(other)
    session.commit()
    keep_id, gone_id, other_id = keep.id, gone.id, other.id
    dismiss_pair(session, gone_id, other_id)
    dismiss_pair(session, keep_id, gone_id)
    merge_events(session, keep_id, gone_id)
    pairs = session.scalars(select(MergeDismissal)).all()
    assert [{row.low_id, row.high_id} for row in pairs] == [{keep_id, other_id}]


def _other(town: str, name: str = "Trail Ficticio") -> EventDraft:
    """Return the same race from a second calendar, two weeks away."""
    return replace(_draft("fpatletismo", town), name=name, start_date=date(2026, 6, 28))


def test_the_next_crawl_finds_the_kept_event(session: Session) -> None:
    """Both sources lead to one row, and the freed slug is not used again."""
    keep = upsert_event(session, _draft("atrp"))
    gone = upsert_event(session, _other("Sintra", "Trail Imaginario"))
    session.commit()
    keep_id, gone_slug = keep.id, gone.slug
    merge_events(session, keep_id, gone.id)
    moved = select(func.count()).where(EventChange.change_type == "date_changed")
    for draft in (_draft("atrp"), _other("Sintra", "Trail Imaginario"), _draft("atrp")):
        assert upsert_event(session, draft).id == keep_id
    session.commit()
    assert session.scalar(select(func.count()).select_from(Event)) == 1
    settled = session.scalar(moved)
    assert upsert_event(session, _other("Sintra", "Trail Imaginario")).id == keep_id
    session.commit()
    assert session.scalar(moved) == settled
    fresh = replace(
        _draft("all4running", "Beja"), name="Trail Imaginario", start_date=date(2026, 11, 1)
    )
    fresh.municipality = "Sintra"
    assert upsert_event(session, fresh).slug != gone_slug


def test_an_equal_row_is_found_whatever_its_source(session: Session) -> None:
    """The table allows one row per name, day, and town, so a new id must find it."""
    first = upsert_event(session, _draft("atrp"))
    again = upsert_event(session, replace(_draft("atrp"), external_id="atrp-2"))
    assert again.id == first.id


def test_a_draft_can_be_used_again(session: Session) -> None:
    """Settling the dates of two calendars does not change the draft of the caller."""
    upsert_event(session, _draft("fpatletismo"))
    draft = replace(_draft("atrp"), start_date=date(2026, 6, 15))
    upsert_event(session, draft)
    assert draft.start_date == date(2026, 6, 15)
