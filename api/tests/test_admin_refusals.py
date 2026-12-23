"""Only refused keys count, and the key comes before the body."""

from callapi import call
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from sports_api.app import create_app
from sports_api.config import Settings
from sports_api.db import make_engine, make_session_factory
from sports_api.ratelimit import allow_request, is_limited, reset_limits


def _client(settings: Settings) -> TestClient:
    """Build a TestClient backed by ``settings``."""
    return TestClient(create_app(settings, make_session_factory(make_engine(settings))))


def test_only_refused_keys_count_against_the_admin_rate_limit(
    settings: Settings, session: Session
) -> None:
    """The operator can work fast. A client that guesses keys is stopped after ten tries."""
    _ = session
    client = _client(settings)
    good = {"X-API-Key": settings.api_key}
    for _ in range(80):
        assert call(client, "GET", "/api/v1/admin/runs", headers=good).status_code == 200
    bad = {"X-API-Key": "guess"}
    codes = [call(client, "GET", "/api/v1/admin/runs", headers=bad).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    assert call(client, "GET", "/api/v1/admin/runs", headers=good).status_code == 429


def test_the_key_is_checked_before_the_body(settings: Settings, session: Session) -> None:
    """A wrong key gets 401 even when the body is not valid, so nothing is learnt without it."""
    _ = session
    client = _client(settings)
    path = "/api/v1/admin/events/merge"
    refused = call(client, "POST", path, headers={"X-API-Key": "guess"}, body={"nope": "x"})
    assert refused.status_code == 401
    good = {"X-API-Key": settings.api_key}
    assert call(client, "POST", path, headers=good, body={"nope": "x"}).status_code == 422


def test_is_limited_reads_without_recording() -> None:
    """Looking is not a request, and old requests leave the window."""
    reset_limits()
    for moment in (100.0, 101.0):
        assert allow_request("peek", "10.0.0.1", limit=2, window_seconds=60, now=moment)
    assert is_limited("peek", "10.0.0.1", 2, 60, now=102.0)
    assert is_limited("peek", "10.0.0.1", 2, 60, now=102.0)
    assert not is_limited("peek", "10.0.0.1", 3, 60, now=102.0)
    assert not is_limited("peek", "10.0.0.1", 2, 60, now=161.0)
    assert not is_limited("peek", "10.0.0.2", 2, 60, now=102.0)
    reset_limits()
