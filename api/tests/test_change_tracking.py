"""The change feed and ``updated_at`` move when, and only when, a fact moved."""

from datetime import UTC, date, datetime, timedelta

from crawlkit import NOW, FixedAdapter, serve
from rows import backdate
from sqlalchemy.orm import Session
from test_pipeline import _draft

from sports_api.adapters import EventDraft
from sports_api.config import Settings
from sports_api.crawl_context import Crawl
from sports_api.crawl_detail import enrich_event
from sports_api.httpclient import FetchResult
from sports_api.models import Event, EventChange
from sports_api.pipeline import open_run, upsert_event
from sports_api.pipeline_status import mark_calendar

LONG_AGO = datetime(2026, 1, 1, tzinfo=UTC)


def _kinds(session: Session) -> list[str]:
    """Return the recorded change types."""
    session.flush()
    return sorted(row.change_type for row in session.query(EventChange).all())


def settled(session: Session, draft: EventDraft) -> Event:
    """Store an event whose last change was long ago."""
    event = upsert_event(session, draft)
    backdate(session, event.id, LONG_AGO)
    return event


def test_reading_the_same_page_again_is_not_an_update(session: Session) -> None:
    """Clients that sync by date do not get the whole catalog after each crawl."""
    event = settled(session, _draft("atrp"))
    seen = event.last_seen_at
    upsert_event(session, _draft("atrp"))
    session.commit()
    assert event.updated_at == LONG_AGO
    assert event.last_seen_at is not None and seen is not None and event.last_seen_at > seen
    assert _kinds(session) == []


def test_any_published_fact_moves_the_date(session: Session) -> None:
    """A fact without its own change type still counts as an update."""
    event = settled(session, _draft("atrp"))
    draft = _draft("atrp")
    draft.distances[0].elevation_gain_m = 900
    upsert_event(session, draft)
    assert event.updated_at > LONG_AGO
    assert _kinds(session) == []


def test_facts_from_a_document_are_reported(session: Session) -> None:
    """What the event page adds after the calendar reaches the feed too."""
    event = settled(session, _draft("atrp"))
    body = "<html><body><p>Cronometragem com chip.</p></body></html>"
    page = FetchResult("https://example.test/p", 200, body.encode(), "", False)
    crawl = Crawl(session, FixedAdapter(), serve([]), NOW, open_run(session, "atrp"), Settings())
    enrich_event(crawl, event, page)
    assert event.has_chip_timing is True
    assert event.updated_at > LONG_AGO


def test_links_and_dates_are_reported(session: Session) -> None:
    """Each new document, a track, and a new day give one change each."""
    first = _draft("atrp")
    first.results_url = ""
    settled(session, first)
    draft = _draft("atrp")
    draft.start_date = date(2026, 6, 21)
    draft.regulamento_url = "https://example.test/r.pdf"
    draft.guia_do_atleta_url = "https://example.test/g.pdf"
    draft.news_url = "https://example.test/n"
    draft.results_url = ""
    draft.distances[0].gpx_url = "https://example.test/a.gpx"
    draft.distances[0].results_url = "https://example.test/res"
    upsert_event(session, draft)
    upsert_event(session, draft)
    assert _kinds(session) == [
        "date_changed",
        "gpx_added",
        "guia_added",
        "news_posted",
        "regulamento_added",
        "results_published",
    ]


def test_status_updates_are_reported_once(session: Session) -> None:
    """The daily pass reports a race that ended, and does not touch it again."""
    event = settled(session, _draft("atrp"))
    clock = datetime(2026, 7, 1, tzinfo=UTC)
    for day in range(3):
        mark_calendar(session, clock + timedelta(days=day))
    session.commit()
    assert (event.status, event.updated_at) == ("completed", clock)
    (change,) = session.query(EventChange).all()
    assert (change.old_value, change.new_value) == ("upcoming", "completed")
