"""Event pages: identity, single refresh, and document retries."""

from dataclasses import replace
from datetime import date, timedelta

from sqlalchemy.orm import Session

from sports_api.crawl import refresh_event, run_source
from sports_api.crawl_detail import merge_detail
from sports_api.models import Event, EventSource
from sports_api.models_ops import HttpCache
from sports_api.pipeline import stored_id, upsert_event
from tests.crawlkit import CALENDAR, LLM, NOW, FixedAdapter, listed, run_errors, serve
from tests.test_pipeline import _draft


def test_failed_model_call_is_reported_once_and_retried(session: Session) -> None:
    """The budget is zero, so each document fails, stays due, and is read again."""
    adapter = FixedAdapter(listed(0), listed(1), detail=listed(0))
    run_source(session, adapter, serve([]), NOW, "events", LLM)
    assert run_errors(session) == ["LLM daily budget is spent"]
    waiting = session.query(HttpCache).all()
    assert {row.extraction_sha256.split(":")[0] for row in waiting} == {"retry"}
    assert {row.extraction_attempts for row in waiting} == {0}
    assert session.query(Event).filter_by(extracted_by_model="rules").count() == 2
    calls: list[str] = []
    run_source(session, adapter, serve(calls), NOW, "events", LLM)
    assert calls == [CALENDAR]
    run_source(session, adapter, serve(calls), NOW + timedelta(hours=16), "events", LLM)
    assert len(calls) == 4


def test_detail_never_replaces_the_calendar_identity() -> None:
    """The page adds the place. The calendar keeps name, date, and identity."""
    entry = listed(0)
    entry.municipality = ""
    page = _draft("lap2go", municipality="Funchal")
    page.external_id, page.name = "https://example.test/e0", "Site header"
    page.start_date, page.is_youth, page.region = date(2020, 1, 1), True, "madeira"
    merged = merge_detail(entry, page)
    assert (merged.external_id, merged.name) == ("e0", "Alfa")
    assert (merged.start_date, merged.is_youth) == (entry.start_date, False)
    assert (merged.municipality, merged.region) == ("Funchal", "madeira")


def test_refreshing_one_event_never_takes_another_listing(session: Session) -> None:
    """The stored URL is a calendar, so only the entry with the same id counts."""
    event = upsert_event(session, listed(1))
    source = session.query(EventSource).one()
    source.source_url = "https://lap2go.com/pt/event/list"
    session.commit()
    other, same = listed(0), listed(1)
    same.regulamento_url = "https://example.test/reg.pdf"
    refresh_event(session, event.id, {"lap2go": FixedAdapter(other, same)}, serve([]))
    session.commit()
    assert session.query(Event).count() == 1
    assert event.regulamento_url == "https://example.test/reg.pdf"


def test_a_long_identity_is_stored_short_and_found_again(session: Session) -> None:
    """A page address can be longer than the column."""
    entry = listed(0)
    entry.source_url = CALENDAR
    entry.external_id = "https://example.test/" + "a" * 200
    event = upsert_event(session, replace(entry))
    entry.regulamento_url = "https://example.test/reg.pdf"
    refresh_event(session, event.id, {"lap2go": FixedAdapter(entry)}, serve([]))
    assert session.query(EventSource).one().external_id == stored_id(entry.external_id)
    assert event.regulamento_url == entry.regulamento_url


def test_documents_on_private_use_hosts_wait_for_the_opt_in(session: Session) -> None:
    """A race of an open source can link a regulamento on a Tier 1B host."""
    entry = listed(0)
    entry.regulamento_url = "https://fpatletismo.pt/reg.pdf"
    calls: list[str] = []
    run_source(session, FixedAdapter(entry, detail=entry), serve(calls), NOW, "events", LLM)
    assert calls == [CALENDAR, entry.source_url]
