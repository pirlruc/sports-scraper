"""What the next crawl does with a merged race."""

from dataclasses import replace
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from sports_api.adapters_types import EventDraft
from sports_api.merging import merge_events
from sports_api.models import (
    Event,
    EventChange,
)
from sports_api.pipeline import upsert_event
from tests.test_pipeline import _draft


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
