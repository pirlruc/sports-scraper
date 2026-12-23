"""Routes read the time from the clock that the app is given (APP-TEST-001)."""

from datetime import UTC, datetime

from callapi import call
from sqlalchemy.orm import Session
from starlette.testclient import TestClient
from test_api import _event

from sports_api.app import create_app
from sports_api.config import Settings
from sports_api.db import make_engine, make_session_factory


def _app(settings: Settings, moment: datetime) -> TestClient:
    """Return an app whose clock stands still."""
    factory = make_session_factory(make_engine(settings))
    return TestClient(create_app(settings, factory, clock=lambda: moment))


def test_a_fixed_clock_decides_what_is_upcoming(session: Session, settings: Settings) -> None:
    """A race without distances is on the review list before its day and off it after."""
    event = _event(session, name="Corrida do Relogio")
    for row in list(event.distances):
        session.delete(row)
    session.commit()
    headers = {"X-API-Key": settings.api_key}
    before = _app(settings, datetime(2026, 6, 1, tzinfo=UTC))
    after = _app(settings, datetime(2030, 1, 1, tzinfo=UTC))
    assert len(call(before, "GET", "/api/v1/admin/review", headers=headers).json()["items"]) == 1
    assert call(after, "GET", "/api/v1/admin/review", headers=headers).json()["items"] == []
