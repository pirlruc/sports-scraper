"""Series editions, source links, and calendar exports."""

import uuid
from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api.app import create_app
from sports_api.db import make_engine, make_session_factory
from sports_api.models import Event
from sports_api.models_children import EventSource
from sports_api.present import _event_detail
from sports_api.settings import Settings
from sports_api.textutil import normalize_name, slug_for
from tests.callapi import call


def _event(session: Session, name: str, year: int, key: str) -> Event:
    """Event."""
    event = Event(
        name=name,
        slug=slug_for(name, year, "Sintra"),
        normalized_name=normalize_name(name),
        search_text=normalize_name(name),
        event_type="road",
        sub_discipline="road",
        region="mainland",
        district="Lisboa",
        municipality="Sintra",
        start_date=date(year, 5, 1),
        edition_year=year,
        status="upcoming",
        series_key=key,
    )
    session.add(event)
    return event


def test_detail_lists_other_editions_and_sources(session: Session) -> None:
    """A series lists the other edition, and a blank key matches nothing."""
    earlier = _event(session, "Meia", 2025, "meia")
    current = _event(session, "Meia", 2026, "meia")
    blank = _event(session, "Outra", 2026, "")
    _event(session, "Solta", 2024, "")
    session.flush()
    session.add(
        EventSource(
            event_id=current.id,
            source_id="atrp",
            source_url="https://example.test/meia",
            external_id="meia-2026",
        ),
    )
    session.commit()
    detail = _event_detail(session, current)
    assert detail.series == [f"2025|{earlier.slug}"]
    assert detail.sources == ["atrp|https://example.test/meia"]
    assert detail.ics_url == f"/api/v1/events/{current.id}.ics"
    assert _event_detail(session, blank).series == []


def test_one_event_calendar(session: Session, settings: Settings) -> None:
    """The detail calendar path returns that event."""
    event = _event(session, "Solo", 2026, "")
    session.commit()
    client = _client(settings)
    response = call(client, "GET", f"/api/v1/events/{event.id}.ics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/calendar")
    assert b"Solo" in response.content


def test_selected_ids_export_and_reject_a_bad_list(session: Session, settings: Settings) -> None:
    """A comma-separated id list exports those events and rejects a bad list."""
    first = _event(session, "Um", 2026, "")
    second = _event(session, "Dois", 2026, "")
    session.commit()
    client = _client(settings)
    chosen = call(
        client,
        "GET",
        "/api/v1/calendar/events.ics",
        params={"ids": f"{second.id},{first.id}"},
    )
    assert chosen.status_code == 200
    assert chosen.content.index(b"Dois") < chosen.content.index(b"Um")
    rejected = call(client, "GET", "/api/v1/calendar/events.ics", params={"ids": "nope"})
    assert rejected.status_code == 400
    too_many = ",".join(str(uuid.uuid4()) for _ in range(201))
    overflow = call(client, "GET", "/api/v1/calendar/events.ics", params={"ids": too_many})
    assert overflow.status_code == 400


def test_a_bad_calendar_cursor_is_rejected(settings: Settings) -> None:
    """A calendar page token that is not a cursor is rejected."""
    response = call(
        _client(settings),
        "GET",
        "/api/v1/calendar/events.ics",
        params={"cursor": "!!!"},
    )
    assert response.status_code == 400


def _client(settings: Settings) -> TestClient:
    """Client."""
    engine = make_engine(settings)
    return TestClient(create_app(settings, make_session_factory(engine)))
