"""Which stored pairs an operator is asked about."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.matching import Limits
from sports_api.models import EventChange
from sports_api.suggestions import suggest_merges
from tests.rows import make_event

SOON = datetime.now(UTC).date() + timedelta(days=30)


def test_only_near_days_are_compared(session: Session) -> None:
    """Another week is another race, and an old race is not worth an answer."""
    for days in (0, 7, -400, -401):
        event = make_event(f"Corrida Ficticia {days}", SOON + timedelta(days=days))
        event.name, event.normalized_name = "Corrida Ficticia", f"corrida {days}"
        session.add(event)
    session.commit()
    assert suggest_merges(session, date.today(), Limits()) == []
    assert session.query(EventChange).count() == 0


def test_a_race_that_fits_two_towns_is_not_sure(session: Session) -> None:
    """Only one of the towns can be right, so both pairs are marked as doubtful."""
    for town in ("Moura", "Beja", ""):
        event = make_event("Corrida dos Cocheiros", SOON, district="Beja")
        event.municipality, event.slug = town, f"cocheiros-{town}"
        session.add(event)
    session.commit()
    found = suggest_merges(session, date.today(), Limits())
    unsure = [item for item in found if not item.duplicate.municipality]
    assert [item.strong for item in unsure] == [False, False]
