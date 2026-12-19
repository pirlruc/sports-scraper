"""Approved races, withdrawn distances, refresh failures, and the model budget."""

import os
from datetime import UTC, date, datetime

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from sports_api.adapters import Adapter, EventDraft
from sports_api.crawl import RefreshError, refresh_event
from sports_api.httpclient import FetchResult
from sports_api.llm_budget import consume_llm_slot
from sports_api.models import Event, EventSource, EventSubmission
from sports_api.pipeline import upsert_event
from sports_api.pipeline_status import mark_calendar
from sports_api.queries import EventFilters, count_events, list_events
from sports_api.queries_facets import event_facets
from sports_api.settings import Settings
from tests.crawlkit import FixedAdapter, serve
from tests.rows import make_distance, make_event
from tests.test_pipeline import _draft

CLOCK = datetime(2026, 6, 1, tzinfo=UTC)


def _approved(session: Session) -> Event:
    """Store a race that an operator approved. It has no source."""
    event = make_event("Aprovada")
    session.add(event)
    session.flush()
    session.add(
        EventSubmission(
            name="Aprovada",
            start_date=event.start_date,
            event_type="road",
            sub_discipline="road",
            region="mainland",
            status="approved",
            approved_event_id=event.id,
        )
    )
    session.commit()
    return event


def test_an_approved_race_stays_confirmed(session: Session) -> None:
    """Nothing can fall silent about a race without a source."""
    event = _approved(session)
    mark_calendar(session, CLOCK)
    session.commit()
    assert event.status == "upcoming"


def test_the_migration_restores_approved_races(session: Session, settings: Settings) -> None:
    """Races that the earlier release unconfirmed by mistake are upcoming again."""
    event = _approved(session)
    event.status = "unconfirmed"
    ident = event.id
    session.commit()
    os.environ["DATABASE_URL"] = settings.database_url
    config = Config("alembic.ini")
    command.downgrade(config, "d9e2a6b38c74")
    command.upgrade(config, "head")
    session.expire_all()
    assert session.get_one(Event, ident).status == "upcoming"


def test_a_withdrawn_distance_does_not_match(session: Session) -> None:
    """Filters, facets, and the distance sort use what the race shows."""
    event = make_event("Corrida")
    other = make_event("Outra", date(2026, 8, 2))
    session.add_all([event, other])
    session.flush()
    gone = make_distance(event, 5, "5k")
    gone.is_active = False
    gone.gpx_url = gone.results_url = "https://example.test/x"
    session.add_all([gone, make_distance(event, 21, "half"), make_distance(other, 10, "10k")])
    session.commit()
    for filters in (
        EventFilters(distance_bucket=("5k",)),
        EventFilters(max_distance_km=6),
        EventFilters(has_gpx=True),
        EventFilters(has_results_link=True),
    ):
        assert count_events(session, filters, CLOCK) == 0, filters
    buckets = event_facets(session, EventFilters(), CLOCK).distance_bucket
    assert [item.key for item in buckets] == ["10k", "half"]
    first, cursor = list_events(session, EventFilters(sort="distance_km", limit=1), CLOCK)
    assert [row.name for row in first] == ["Outra"]
    rest, _ = list_events(
        session, EventFilters(sort="distance_km", limit=1, cursor=cursor or ""), CLOCK
    )
    assert [row.name for row in rest] == ["Corrida"]


def test_a_failed_refresh_is_an_error_and_keeps_the_rest(session: Session) -> None:
    """One source that cannot be read does not hide, nor stop the next."""
    event = upsert_event(session, _draft("lap2go"))
    session.add(
        EventSource(
            event_id=event.id,
            source_id="werun",
            source_url="https://example.test/werun",
            external_id="w1",
        )
    )
    session.commit()
    fresh = _draft("werun")
    fresh.external_id = "w1"
    fresh.guia_do_atleta_url = "https://example.test/guia.pdf"

    class Listing(FixedAdapter):
        """Lists its race on the page of the event."""

        def discover(self, page: FetchResult) -> list[EventDraft]:
            """Discover."""
            return self.drafts if page.status_code == 200 else []

    registry: dict[str, Adapter] = {"lap2go": Listing(), "werun": Listing(fresh)}
    with pytest.raises(RefreshError, match="lap2go: .*HTTP 500"):
        refresh_event(session, event.id, registry, serve([], broken=("lap2go",)))
    session.expire_all()
    assert session.get_one(Event, event.id).guia_do_atleta_url == "https://example.test/guia.pdf"


def test_the_model_budget_survives_a_rollback(session: Session) -> None:
    """A call was paid for, whatever happens to the work around it."""
    day = date(2026, 6, 1)
    assert consume_llm_slot(session, 2, today=day)
    session.rollback()
    assert [consume_llm_slot(session, 2, today=day) for _ in range(2)] == [True, False]
    assert not consume_llm_slot(session, 0, today=day)
