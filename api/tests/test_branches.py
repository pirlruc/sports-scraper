"""Edges the main suites leave partial."""

import uuid

from sqlalchemy.orm import Session

from sports_api.schemas import EventPageOut
from sports_api.settings import Settings
from tests.callapi import call
from tests.readjson import read_model
from tests.test_api import _client, _event


def test_filters_and_cursor(session: Session, settings: Settings) -> None:
    """Follow a cursor and the boolean event flags."""
    _event(session, name="Alpha")
    _event(session, name="Beta")
    client = _client(settings)
    page = call(client, "GET", "/api/v1/events", params={"limit": 1, "has_regulamento": True})
    assert page.status_code == 200
    cursor = read_model(page, EventPageOut).next_cursor
    assert cursor
    followed = call(
        client,
        "GET",
        "/api/v1/events",
        params={
            "limit": 1,
            "cursor": cursor,
            "has_results_link": True,
            "enrollment_status": "closing_soon",
        },
    )
    assert followed.status_code == 200
    opened = call(client, "GET", "/api/v1/events", params={"enrollment_status": "open"})
    assert opened.status_code == 200
    missing = call(client, "GET", f"/api/v1/events/{uuid.uuid4()}")
    assert missing.status_code == 404
    cancelled = call(client, "GET", "/api/v1/events", params={"enrollment_status": "cancelled"})
    assert cancelled.status_code == 200
