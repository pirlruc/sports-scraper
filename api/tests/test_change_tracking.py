"""The change feed and ``updated_at`` move when, and only when, a fact moved."""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from sports_api.adapters import DistanceDraft, EventDraft, WindowDraft
from sports_api.crawl_context import Crawl
from sports_api.crawl_detail import enrich_event
from sports_api.httpclient import FetchResult
from sports_api.models import EnrollmentWindow, Event, EventChange, RaceDistance
from sports_api.pipeline import open_run, upsert_event
from sports_api.pipeline_status import mark_calendar
from sports_api.settings import Settings
from tests.crawlkit import NOW, FixedAdapter, serve
from tests.test_pipeline import _draft

LONG_AGO = datetime(2026, 1, 1, tzinfo=UTC)
FUTURE = datetime.now(UTC) + timedelta(days=90)


def _kinds(session: Session) -> list[str]:
    """Return the recorded change types."""
    session.flush()
    return sorted(row.change_type for row in session.query(EventChange).all())


def _settled(session: Session, draft: EventDraft) -> Event:
    """Store an event whose last change was long ago."""
    event = upsert_event(session, draft)
    event.updated_at = LONG_AGO
    session.commit()
    return event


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


def test_reading_the_same_page_again_is_not_an_update(session: Session) -> None:
    """Clients that sync by date do not get the whole catalog after each crawl."""
    event = _settled(session, _draft("atrp"))
    seen = event.last_seen_at
    upsert_event(session, _draft("atrp"))
    session.commit()
    assert event.updated_at == LONG_AGO
    assert event.last_seen_at is not None and seen is not None and event.last_seen_at > seen
    assert _kinds(session) == []


def test_any_published_fact_moves_the_date(session: Session) -> None:
    """A fact without its own change type still counts as an update."""
    event = _settled(session, _draft("atrp"))
    draft = _draft("atrp")
    draft.distances[0].elevation_gain_m = 900
    upsert_event(session, draft)
    assert event.updated_at > LONG_AGO
    assert _kinds(session) == []


def test_facts_from_a_document_are_reported(session: Session) -> None:
    """What the event page adds after the calendar reaches the feed too."""
    event = _settled(session, _draft("atrp"))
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
    _settled(session, first)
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
    event = _settled(session, _draft("atrp"))
    clock = datetime(2026, 7, 1, tzinfo=UTC)
    for day in range(3):
        mark_calendar(session, clock + timedelta(days=day))
    session.commit()
    assert (event.status, event.updated_at) == ("completed", clock)
    (change,) = session.query(EventChange).all()
    assert (change.old_value, change.new_value) == ("upcoming", "completed")


def test_a_middle_price_is_reported(session: Session) -> None:
    """The lowest and highest price can stay while a phase between them moves."""
    _settled(session, _priced(_tier("1", 1000), _tier("2", 1500), _tier("3", 2000)))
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
    _settled(session, _priced(_tier("1", 1000, federated_price_cents=800, insurance_cents=200)))
    upsert_event(session, _priced(_tier("1", 1000)))
    row = session.query(EnrollmentWindow).one()
    assert (row.federated_price_cents, row.insurance_cents) == (800, 200)
    upsert_event(session, _priced(_tier("1", 1000, insurance_cents=0)))
    assert row.insurance_cents == 0


def test_a_renamed_phase_is_replaced_and_history_stays(session: Session) -> None:
    """An open phase that the only source dropped is gone. A closed one is kept."""
    past = datetime(2026, 2, 1, tzinfo=UTC)
    _settled(session, _priced(_tier("Early", 800, past), _tier("1.ª fase", 1000)))
    upsert_event(session, _priced(_tier("Fase 1", 1000)))
    session.flush()
    names = {row.phase_name for row in session.query(EnrollmentWindow).all()}
    assert names == {"Early", "Fase 1"}


def test_a_second_source_does_not_drop_phases(session: Session) -> None:
    """Only the sole source of an event can withdraw a phase."""
    _settled(session, _priced(_tier("1.ª fase", 1000)))
    other = _priced(_tier("Fase 1", 1000))
    other.source_id, other.external_id = "lap2go", "lap2go-1"
    upsert_event(session, other)
    session.flush()
    assert session.query(RaceDistance).count() == 1
    assert session.query(EnrollmentWindow).count() == 2
