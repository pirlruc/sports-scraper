"""Paging, unreadable calendars, and archives."""

from sqlalchemy.orm import Session

from sports_api.adapters import TrilhoPerdidoAdapter
from sports_api.crawl import run_source
from sports_api.httpclient import FetchResult
from sports_api.models import ScrapeRun
from tests.crawlkit import LLM, NOW, FixedAdapter, listed, serve
from tests.pages import saved

_TRILHO = "https://www.trilhoperdido.com/eventos"


def test_paging_stops_at_the_cap_and_never_repeats(session: Session) -> None:
    """Every page links to page 2, which is read once."""
    calls: list[str] = []

    def fetch(url: str) -> FetchResult:
        """Serve the same list for every page."""
        calls.append(url)
        return saved("trilhoperdido_list.html", url)

    run_source(session, TrilhoPerdidoAdapter(), fetch, NOW, "events", None)
    assert [url for url in calls if "/evento/" not in url] == [_TRILHO, f"{_TRILHO}?pag=2"]
    run = session.query(ScrapeRun).one()
    assert (run.pages_fetched, run.raw_cards_found, run.events_new) == (2, 6, 2)
    calls.clear()
    one_page = LLM.model_copy(update={"page_cap": 1, "detail_page_cap": 0})
    run_source(session, TrilhoPerdidoAdapter(), fetch, NOW, "events", one_page)
    assert calls == [_TRILHO]


def test_cards_that_do_not_parse_are_a_warning(session: Session) -> None:
    """Changed markup is visible as a warning, not as a success."""
    body = b'<div class="eventos"><div class="evento">?</div><div class="evento">?</div></div>'
    run_source(
        session,
        TrilhoPerdidoAdapter(),
        lambda url: FetchResult(url, 200, body, "", False),
        NOW,
        "events",
    )
    run = session.query(ScrapeRun).one()
    assert (run.status, run.raw_cards_found) == ("warning", 2)
    assert run.error_summary == "no event parsed from 2 cards"


def test_old_races_of_an_archive_are_not_stored(session: Session) -> None:
    """A calendar may list its past seasons."""
    adapter = FixedAdapter(listed(0, days=-31), listed(1, days=-29), listed(2))
    run_source(session, adapter, serve([]), NOW, "events")
    run = session.query(ScrapeRun).one()
    assert (run.raw_cards_found, run.events_seen) == (3, 2)
