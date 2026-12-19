"""Filter semantics of the event list."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.pipeline import upsert_event
from sports_api.queries import EventFilters, list_events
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
