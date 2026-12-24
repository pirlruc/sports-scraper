"""Values that no column can hold, sent to the public API."""

import base64
import uuid

import pytest
from callapi import call, code_of
from fastapi.testclient import TestClient
from rows import make_event
from sqlalchemy.orm import Session

from sports_api.app import create_app
from sports_api.config import Settings

_LISTS = ("/api/v1/events", "/api/v1/events/facets", "/api/v1/calendar/events.ics")


def _client(settings: Settings) -> TestClient:
    """Return a client that reports a crash as an answer."""
    return TestClient(create_app(settings), raise_server_exceptions=False)


def _cursor(sort: str, key: str) -> str:
    """Build a cursor by hand."""
    raw = "\x1f".join((sort, key, str(uuid.uuid4())))
    return base64.urlsafe_b64encode(raw.encode()).decode()


@pytest.mark.parametrize("path", _LISTS)
@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("price_max_eur", "inf"),
        ("price_max_eur", "nan"),
        ("price_max_eur", "1e30"),
        ("min_elevation_m", "99999999999999999999"),
        ("min_distance_km", "nan"),
        ("max_distance_km", "-1"),
    ],
)
def test_a_number_out_of_range_is_refused(
    settings: Settings, path: str, name: str, value: str
) -> None:
    """No race comes near these numbers, and the answer names the field."""
    answer = call(_client(settings), "GET", path, params={name: value})
    assert answer.status_code == 422
    assert name in answer.text


@pytest.mark.parametrize("path", _LISTS)
@pytest.mark.parametrize("name", ["q", "region", "municipality", "circuit", "district"])
def test_a_nul_character_is_refused(settings: Settings, path: str, name: str) -> None:
    """A database text cannot hold it."""
    answer = call(_client(settings), "GET", path, params={name: "a\x00b"})
    assert answer.status_code == 400
    assert code_of(answer) == "bad_value"


def test_a_nul_character_in_an_address_is_refused(settings: Settings) -> None:
    """The slug of a race is a text too."""
    answer = call(_client(settings), "GET", "/api/v1/events/%00")
    assert answer.status_code == 400
    assert code_of(answer) == "bad_value"


@pytest.mark.parametrize(("sort", "key"), [("price", "9" * 400), ("name", "a\x00b")])
def test_a_cursor_made_by_hand_is_refused(
    session: Session, settings: Settings, sort: str, key: str
) -> None:
    """A cursor can carry any text, so its parts are not trusted."""
    session.add(make_event("Corrida"))
    session.commit()
    params = {"sort": sort, "cursor": _cursor(sort, key)}
    answer = call(_client(settings), "GET", "/api/v1/events", params=params)
    assert answer.status_code < 500
