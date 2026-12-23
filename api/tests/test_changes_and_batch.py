"""Incremental event changes, batch UUID sync, and exposed catalog fields."""

import uuid
from datetime import UTC, datetime, timedelta

from callapi import call
from readjson import read_model
from rows import backdate
from sqlalchemy.orm import Session
from test_api import _client, _event

from sports_api.config import Settings
from sports_api.models import EventChange
from sports_api.schemas import EventChangePageOut, EventDetailOut, EventPageOut


def test_events_batch_ids(session: Session, settings: Settings) -> None:
    """Batch ids filter /api/v1/events and reject invalid or oversized lists."""
    first = _event(session, name="Corrida Um")
    second = _event(session, name="Corrida Dois")
    client = _client(settings)
    batch = call(client, "GET", "/api/v1/events", params={"ids": f"{first.id},{second.id}"})
    assert batch.status_code == 200
    items = read_model(batch, EventPageOut).items
    assert {item.id for item in items} == {str(first.id), str(second.id)}
    too_many = ",".join(str(uuid.uuid4()) for _ in range(201))
    assert call(client, "GET", "/api/v1/events", params={"ids": too_many}).status_code == 400
    assert call(client, "GET", "/api/v1/events", params={"ids": "not-a-uuid"}).status_code == 400


def test_updated_since_and_fields(session: Session, settings: Settings) -> None:
    """updated_since filters incremental syncs and detail exposes catalog fields."""
    first = _event(session, name="Corrida Um")
    second = _event(session, name="Corrida Dois")
    now = datetime.now(UTC)
    first.guia_do_atleta_url = "https://example.invalid/guia.pdf"
    first.news_url = "https://example.invalid/news"
    first.results_published_at = now
    first.coords_precision = "municipality"
    first.series_key = "corrida-um"
    backdate(session, first.id, now - timedelta(days=5))
    client = _client(settings)
    recent = call(
        client,
        "GET",
        "/api/v1/events",
        params={"updated_since": (now - timedelta(hours=1)).isoformat()},
    )
    assert [item.id for item in read_model(recent, EventPageOut).items] == [str(second.id)]
    detail = read_model(call(client, "GET", f"/api/v1/events/{first.id}"), EventDetailOut)
    assert detail.guia_do_atleta_url == "https://example.invalid/guia.pdf"
    assert detail.coords_precision == "municipality"
    assert detail.series_key == "corrida-um"
    assert detail.distances[0].is_active is True


def test_event_changes_feed_and_pagination(session: Session, settings: Settings) -> None:
    """Event change feed filters by since and event_ids and paginates with cursor."""
    first = _event(session, name="Alterada")
    second = _event(session, name="Estavel")
    base_ts = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
    session.add_all(
        [
            EventChange(
                event_id=first.id,
                change_type="date_changed",
                old_value="2026-06-14",
                new_value="2026-06-21",
                detected_at=base_ts,
            ),
            EventChange(
                event_id=first.id,
                change_type="gpx_added",
                new_value="https://example.invalid/a.gpx",
                detected_at=base_ts + timedelta(minutes=5),
            ),
            EventChange(
                event_id=second.id,
                change_type="news_posted",
                new_value="https://example.invalid/news",
                detected_at=base_ts + timedelta(minutes=10),
            ),
        ]
    )
    session.commit()
    client = _client(settings)
    page1 = read_model(
        call(
            client,
            "GET",
            "/api/v1/events/changes",
            params={"since": base_ts.isoformat(), "event_ids": str(first.id), "limit": 1},
        ),
        EventChangePageOut,
    )
    assert page1.items[0].change_type == "date_changed"
    assert page1.next_cursor is not None
    page2 = read_model(
        call(
            client,
            "GET",
            "/api/v1/events/changes",
            params={
                "since": base_ts.isoformat(),
                "event_ids": str(first.id),
                "limit": 1,
                "cursor": page1.next_cursor,
            },
        ),
        EventChangePageOut,
    )
    assert page2.items[0].change_type == "gpx_added"
    assert page2.next_cursor is None
    assert (
        call(client, "GET", "/api/v1/events/changes", params={"event_ids": "bad"}).status_code
        == 400
    )
