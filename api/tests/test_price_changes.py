"""Price phases: what the feed reports, and what a silent page may not erase."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session
from test_change_tracking import LONG_AGO, settled
from test_pipeline import _draft

from sports_api.adapters import DistanceDraft, EventDraft, WindowDraft
from sports_api.models import EnrollmentWindow, EventChange, RaceDistance
from sports_api.pipeline import upsert_event

FUTURE = datetime.now(UTC) + timedelta(days=90)


def _tier(name: str, cents: int, closes: datetime = FUTURE, **extra: int) -> WindowDraft:
    """Return one priced phase."""
    return WindowDraft(
        phase_name=name, opens_at=LONG_AGO, closes_at=closes, price_cents=cents, **extra
    )


def _priced(*tiers: WindowDraft) -> EventDraft:
    """Return a complete page with one distance."""
    draft = _draft("atrp")
    draft.distances = [
        DistanceDraft(name="Curto", distance_km=18, sub_discipline="trail", windows=list(tiers))
    ]
    draft.distances_complete = True
    return draft


def test_a_middle_price_is_reported(session: Session) -> None:
    """The lowest and highest price can stay while a phase between them moves."""
    settled(session, _priced(_tier("1", 1000), _tier("2", 1500), _tier("3", 2000)))
    upsert_event(session, _priced(_tier("1", 1000), _tier("2", 1700), _tier("3", 2000)))
    session.flush()
    (change,) = session.query(EventChange).all()
    assert (change.change_type, change.old_value) == ("price_tier_updated", "2:1500")
    assert change.new_value == "2:1700"
    upsert_event(session, _priced(_tier("1", 1000), _tier("2", 1700), _tier("3", 2500)))
    session.flush()
    spans = [row.new_value for row in session.query(EventChange).all()]
    assert "1000-2500" in spans


def test_silence_about_a_price_keeps_it(session: Session) -> None:
    """A page without the federated price or the insurance does not erase them."""
    settled(session, _priced(_tier("1", 1000, federated_price_cents=800, insurance_cents=200)))
    upsert_event(session, _priced(_tier("1", 1000)))
    row = session.query(EnrollmentWindow).one()
    assert (row.federated_price_cents, row.insurance_cents) == (800, 200)
    upsert_event(session, _priced(_tier("1", 1000, insurance_cents=0)))
    assert row.insurance_cents == 0


def test_a_renamed_phase_is_replaced_and_history_stays(session: Session) -> None:
    """An open phase that the only source dropped is gone. A closed one is kept."""
    past = datetime(2026, 2, 1, tzinfo=UTC)
    settled(session, _priced(_tier("Early", 800, past), _tier("1.ª fase", 1000)))
    upsert_event(session, _priced(_tier("Fase 1", 1000)))
    session.flush()
    names = {row.phase_name for row in session.query(EnrollmentWindow).all()}
    assert names == {"Early", "Fase 1"}


def test_a_second_source_does_not_drop_phases(session: Session) -> None:
    """Only the sole source of an event can withdraw a phase."""
    settled(session, _priced(_tier("1.ª fase", 1000)))
    other = _priced(_tier("Fase 1", 1000))
    other.source_id, other.external_id = "lap2go", "lap2go-1"
    upsert_event(session, other)
    session.flush()
    assert session.query(RaceDistance).count() == 1
    assert session.query(EnrollmentWindow).count() == 2


def test_a_phase_never_closes_before_it_opens(session: Session) -> None:
    """A page can bring the end forward without saying when the phase began."""
    settled(session, _priced(WindowDraft("1", FUTURE - timedelta(days=5), FUTURE, 1000)))
    earlier = FUTURE - timedelta(days=30)
    upsert_event(session, _priced(WindowDraft("1", None, earlier, 1000)))
    row = session.query(EnrollmentWindow).one()
    assert (row.opens_at, row.closes_at) == (earlier, earlier)
