"""Facts that only the calendar of a source gives."""

from crawlkit import CALENDAR, NOW, FixedAdapter, listed, serve
from sqlalchemy.orm import Session

from sports_api.crawl import run_source
from sports_api.crawl_detail import merge_detail
from sports_api.models import Event


def test_circuits_of_the_calendar_and_of_the_page_are_both_kept() -> None:
    """A calendar card can name a circuit that the page of the race does not."""
    entry, page = listed(0), listed(0)
    entry.circuits, page.circuits = ["Circuito da ATRP"], ["Best Trail Series"]
    assert merge_detail(entry, page).circuits == ["Best Trail Series", "Circuito da ATRP"]


def test_pages_that_add_nothing_are_not_read(session: Session) -> None:
    """One list with every fact costs one request, not one for each race."""
    adapter = FixedAdapter(listed(0), listed(1), detail=listed(0))
    adapter.has_pages = False
    calls: list[str] = []
    run_source(session, adapter, serve(calls), NOW, "events")
    assert calls == [CALENDAR]
    assert session.query(Event).count() == 2
