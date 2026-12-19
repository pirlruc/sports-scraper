"""Search expands abbreviations, and the calendar export walks every page."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from sports_api.present_links import calendar_events
from sports_api.queries import EventFilters, list_events
from sports_api.textutil import normalize_name, search_name
from tests.rows import make_event


def test_search_expands_abbreviations_and_drops_ordinals() -> None:
    """A typed abbreviation matches the folded name, and storage does not expand it."""
    assert search_name("S. Silvestre") == "sao silvestre"
    assert search_name("Sta. Maria") == "santa maria"
    assert search_name("3ª Corrida") == "corrida"
    assert normalize_name("S. Silvestre") == "s. silvestre"


def test_a_query_finds_the_folded_name(session: Session) -> None:
    """``S. Silvestre`` matches an event stored as São Silvestre."""
    _event(session, "São Silvestre")
    _event(session, "Outra")
    session.commit()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    rows, _cursor = list_events(session, EventFilters(q="S. Silvestre"), now)
    assert [row.name for row in rows] == ["São Silvestre"]


def test_the_calendar_export_walks_past_the_first_page(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A one-row page does not truncate the calendar."""
    monkeypatch.setattr("sports_api.present_links._FEED_PAGE", 1)
    _event(session, "Um")
    _event(session, "Dois")
    _event(session, "Tres")
    session.commit()
    now = datetime(2026, 6, 1, tzinfo=UTC)
    rows = calendar_events(session, EventFilters(limit=1), now)
    assert {row.name for row in rows} == {"Um", "Dois", "Tres"}


def _event(session: Session, name: str) -> None:
    """Event."""
    event = make_event(name)
    session.add(event)
