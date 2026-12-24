"""What is in use stays in the in-process memory, whatever its age."""

import time

import pytest

from sports_api.config import Settings
from sports_api.elevation import _CLIENTS, shared_client
from sports_api.ratelimit import allow_request, reset_limits


def test_a_shared_client_is_not_closed_by_its_age(monkeypatch: pytest.MonkeyPatch) -> None:
    """Another request can be using it."""
    settings = Settings(api_key="test-api-key-0123456789", http_delay_seconds=77)
    first = shared_client(settings)
    now = time.monotonic()
    monkeypatch.setattr(_CLIENTS, "_clock", lambda: now + 30 * 24 * 3600.0)
    assert shared_client(settings) is first


def test_a_full_table_forgets_the_client_that_was_quiet_longest() -> None:
    """The first client is still sending, so its count stays."""
    reset_limits()
    assert allow_request("x", "busy", 2, now=0.0)
    for index in range(4095):
        allow_request("x", f"quiet{index}", 2, now=1.0)
    assert allow_request("x", "busy", 2, now=2.0)
    allow_request("x", "new", 2, now=3.0)
    assert not allow_request("x", "busy", 2, now=4.0)
    reset_limits()
