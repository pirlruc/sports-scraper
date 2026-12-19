"""Event pages: identity, single refresh, and document retries."""

from datetime import date

from sqlalchemy.orm import Session

from sports_api.crawl import refresh_event, run_source
from sports_api.crawl_detail import merge_detail
from sports_api.models import Event, EventSource
from sports_api.models_ops import HttpCache
from sports_api.pipeline import upsert_event
from tests.crawlkit import LLM, NOW, FixedAdapter, listed, run_errors, serve
from tests.test_pipeline import _draft


def test_failed_model_call_is_reported_once_and_retried(session: Session) -> None:
    """The budget is zero, so each document fails, stays due, and is read again."""
    adapter = FixedAdapter(listed(0), listed(1), detail=listed(0))
    run_source(session, adapter, serve([]), NOW, "events", LLM)
    assert run_errors(session) == ["LLM daily budget is spent"]
    marks = {row.extraction_sha256 for row in session.query(HttpCache).all()}
    assert marks == {"retry"}
    assert session.query(Event).filter_by(extracted_by_model="rules").count() == 2
    calls: list[str] = []
    run_source(session, adapter, serve(calls), NOW, "events", LLM)
    assert len(calls) == 3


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
