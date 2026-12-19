"""Filter semantics of the event list."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.adapters_types import EventDraft
from sports_api.models import Event
from sports_api.pipeline import upsert_event
from sports_api.queries import EventFilters, list_events
from sports_api.vocab import ENROLLMENT_CODES
from tests.test_pipeline import _draft


def test_query_filters_sold_out_has_gpx_false_and_accent_municipality(
    session: Session,
) -> None:
    """Filter semantics match derive_enrollment_status, has_gpx=false, and municipality."""
    now = datetime.now(UTC)
    sold = _draft("atrp", municipality="Évora")
    sold.distances[0].spots_remaining = 0
    sold.distances[0].gpx_url = ""
    sold.distances[0].opens_at = now - timedelta(days=1)
    sold.distances[0].closes_at = now + timedelta(days=30)
    upsert_event(session, sold)

    open_ev = _draft("trilhoperdido", municipality="Sintra")
    open_ev.name = "Sintra Aberto"
    open_ev.distances[0].spots_remaining = 25
    open_ev.distances[0].gpx_url = "https://example.test/sintra.gpx"
    open_ev.distances[0].price_cents = 1999
    open_ev.distances[0].opens_at = now - timedelta(days=1)
    open_ev.distances[0].closes_at = now + timedelta(days=30)
    upsert_event(session, open_ev)
    session.commit()

    sold_rows, _ = list_events(
        session, EventFilters(enrollment_status="sold_out", municipality="evora"), now
    )
    assert len(sold_rows) == 1

    open_rows, _ = list_events(
        session, EventFilters(enrollment_status="open", price_max_eur=19.99), now
    )
    assert [row.name for row in open_rows] == ["Sintra Aberto"]

    no_gpx_rows, _ = list_events(session, EventFilters(has_gpx=False), now)
    assert all(row.name != "Sintra Aberto" for row in no_gpx_rows)


def _with_window(name: str, opens_in: int, closes_in: int, spots: int | None = None) -> EventDraft:
    """Return a race whose registration opens and closes that many days from now."""
    now = datetime.now(UTC)
    draft = _draft("atrp", municipality=name)
    draft.name = name
    draft.external_id = name
    draft.source_url = f"https://example.test/{name}"
    draft.distances[0].spots_remaining = spots
    draft.distances[0].opens_at = now + timedelta(days=opens_in)
    draft.distances[0].closes_at = now + timedelta(days=closes_in)
    return draft


def test_each_enrollment_filter_returns_the_races_with_that_badge(session: Session) -> None:
    """The filter and the status shown on the card agree for every code."""
    cases = {
        "open": _with_window("Aberta", -1, 30),
        "closing_soon": _with_window("Quase", -1, 2),
        "opening_soon": _with_window("Breve", 3, 30),
        "sold_out": _with_window("Esgotada", -1, 30, spots=0),
        "upcoming": _with_window("Longe", 90, 120),
        "unconfirmed": _with_window("Incerta", 90, 120),
        "cancelled": _with_window("Cancelada", -1, 30),
        "completed": _with_window("Feita", -1, 30, spots=0),
    }
    assert tuple(sorted(cases)) == tuple(sorted(ENROLLMENT_CODES))
    for code, draft in cases.items():
        upsert_event(session, draft)
        if code in {"unconfirmed", "cancelled", "completed"}:
            row = session.scalars(select(Event).where(Event.name == draft.name)).one()
            row.status = code
    session.commit()
    now = datetime.now(UTC)
    for code, draft in cases.items():
        rows, _ = list_events(session, EventFilters(enrollment_status=code), now)
        expected = {draft.name} | ({"Quase"} if code == "open" else set())
        assert {row.name for row in rows} == expected, code
