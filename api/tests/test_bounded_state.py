"""The in-process memory per site and per client has a size and an expiry (PY-CONC-003)."""

import pytest

from sports_api import httpclient_robots
from sports_api.config import Settings
from sports_api.elevation import shared_client
from sports_api.httpclient_robots import PolicyReply, SitePolicy
from sports_api.llm_transport import _WITHOUT_SCHEMA


class _Clock:
    """A clock that a test moves."""

    def __init__(self) -> None:
        """Start at zero."""
        self.now = 0.0

    def __call__(self) -> float:
        """Return the time."""
        return self.now


def test_the_policy_of_many_origins_is_not_kept_for_ever(monkeypatch: pytest.MonkeyPatch) -> None:
    """The oldest origin is asked again once the table is full."""
    asked: list[str] = []

    def send(url: str) -> PolicyReply:
        asked.append(url)
        return PolicyReply(404, "", b"")

    monkeypatch.setattr(httpclient_robots, "_ORIGINS_KEPT", 2)
    policy = SitePolicy(send, clock=_Clock())
    for origin in ("https://a.test", "https://b.test", "https://c.test"):
        assert policy.allows(f"{origin}/x", origin)
    before = len(asked)
    assert policy.allows("https://c.test/x", "https://c.test")
    assert len(asked) == before
    assert policy.allows("https://a.test/x", "https://a.test")
    assert len(asked) > before


def test_a_policy_expires_with_the_clock() -> None:
    """After a day the origin is asked again."""
    asked: list[str] = []
    clock = _Clock()

    def send(url: str) -> PolicyReply:
        asked.append(url)
        return PolicyReply(404, "", b"")

    policy = SitePolicy(send, clock=clock)
    policy.allows("https://a.test/x", "https://a.test")
    policy.allows("https://a.test/x", "https://a.test")
    first = len(asked)
    clock.now = 24 * 3600.0 + 1
    policy.allows("https://a.test/x", "https://a.test")
    assert len(asked) == 2 * first


def test_shared_clients_are_few_and_the_same_for_the_same_settings() -> None:
    """The ninth set of settings pushes the first client out, which is closed."""
    first_settings = Settings(api_key="test-api-key-0123456789", http_delay_seconds=0.5)
    first = shared_client(first_settings)
    assert shared_client(first_settings) is first
    for index in range(1, 10):
        shared_client(Settings(api_key="test-api-key-0123456789", http_delay_seconds=0.5 + index))
    assert shared_client(first_settings) is not first


def test_the_schema_less_servers_are_a_short_list() -> None:
    """A long list of endpoints does not grow the memory without limit."""
    for index in range(100):
        _WITHOUT_SCHEMA.put((f"https://llm{index}.test", "model"), True)
    assert len(_WITHOUT_SCHEMA) <= 64
