"""The series endpoint and the migration that fills its keys."""

import uuid
from datetime import date

import pytest
from sqlalchemy.orm import Session
from starlette.testclient import TestClient

from sports_api.pipeline import upsert_event
from sports_api.queries_cursor import encode_cursor
from sports_api.queries_series import decode_series_cursor, encode_series_cursor
from sports_api.schema_events import EventDetailOut
from sports_api.schema_series import SeriesOut, SeriesPageOut
from sports_api.settings import Settings
from tests.callapi import QueryValue, call
from tests.readjson import read_model
from tests.test_api import _client
from tests.test_pipeline import _draft


def _add(session: Session, name: str, year: int, town: str = "Sintra") -> str:
    """Store one edition and return its identifier."""
    draft = _draft("werun", municipality=town)
    draft.name = name
    draft.external_id = f"{name}-{year}-{town}"
    draft.source_url = f"https://example.test/{year}/{town}"
    draft.start_date = date(year, 6, 14)
    draft.organizer_name = "Clube Fictício, Lda."
    return str(upsert_event(session, draft).id)


def _page(client: TestClient, **params: QueryValue) -> SeriesPageOut:
    """Read one page of series."""
    return read_model(call(client, "GET", "/api/v1/series", params=params), SeriesPageOut)


def _catalog(session: Session) -> str:
    """Store three series and return the latest edition of the one with two."""
    _add(session, "I Trail da Serra", 2025)
    latest = _add(session, "II Trail da Serra", 2026, "Cascais")
    _add(session, "Corrida 100% Vila", 2026)
    _add(session, "São Silvestre", 2026)
    session.commit()
    return latest


def test_series_page_in_name_order(session: Session, settings: Settings) -> None:
    """A cursor continues after the last name."""
    _catalog(session)
    client = _client(settings)
    first = _page(client, limit=2)
    assert first.total == 3
    assert [item.series_key for item in first.items] == ["corrida 100 vila", "sao silvestre"]
    second = _page(client, limit=2, cursor=first.next_cursor)
    assert second.next_cursor is None
    assert [item.series_key for item in second.items] == ["trail da serra"]


def test_a_series_describes_its_editions(session: Session, settings: Settings) -> None:
    """Editions with other numbers and years are one series. A search folds like a name."""
    latest = _catalog(session)
    client = _client(settings)
    assert _page(client, q="!!!").items == []
    assert _page(client, q="3.ª SERRA").items == [
        SeriesOut(
            series_key="trail da serra",
            name="II Trail da Serra",
            editions=2,
            first_year=2025,
            last_year=2026,
            municipalities=["Cascais", "Sintra"],
            latest_event_id=latest,
            latest_slug="ii-trail-da-serra-2026-cascais",
            latest_start_date="2026-06-14",
        )
    ]
    detail = read_model(call(client, "GET", f"/api/v1/events/{latest}"), EventDetailOut)
    assert (detail.edition_number, detail.organizer_slug) == (2, "clube-ficticio-lda")
    assert detail.timing_provider is None


def test_a_cursor_of_another_list_is_refused(settings: Settings) -> None:
    """Only a cursor of this list is read."""
    client = _client(settings)
    event_cursor = encode_cursor(date(2026, 6, 14), uuid.uuid4())
    for cursor in ("%%%", "á", event_cursor):
        answer = call(client, "GET", "/api/v1/series", params={"cursor": cursor})
        assert answer.status_code == 400
    assert call(client, "GET", "/api/v1/series", params={"limit": 0}).status_code == 422
    assert decode_series_cursor(encode_series_cursor("trail")) == "trail"
    with pytest.raises(ValueError, match="another list"):
        decode_series_cursor(encode_series_cursor("a\x00b"))
