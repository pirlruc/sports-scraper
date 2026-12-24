"""One deadline covers a whole download, and work past it is not done."""

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy.orm import Session

from sports_api import httpclient, submission_prefill
from sports_api.config import Settings
from sports_api.httpclient import DownloadDeadlineError, SafeClient, download_deadline
from sports_api.httpclient_robots import PolicyReply, SitePolicy
from sports_api.present import ApiError
from sports_api.submission_prefill import prefill_submission
from test_prefill import GAP, TODAY, URL
from test_prefill_limits import SETTINGS, Slow, _model


def _client(tmp_path: Path, answer: httpx.MockTransport, delay: float = 0) -> SafeClient:
    """Return a client whose names all resolve to a public address."""
    settings = Settings(cache_dir=tmp_path, http_delay_seconds=delay)
    return SafeClient(settings, transport=answer, resolver=lambda _host: ["93.184.216.34"])


def test_a_late_reading_asks_no_model(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nobody waits for the answer any more, so it must not cost a call of the budget."""
    calls: list[int] = []
    readers = ThreadPoolExecutor(max_workers=1)
    monkeypatch.setattr(submission_prefill, "_READERS", readers)
    monkeypatch.setattr(submission_prefill, "DEADLINE_SECONDS", 0.05)
    with pytest.raises(ApiError):
        prefill_submission(
            session, URL, SETTINGS, TODAY, client=Slow(tmp_path, GAP), transport=_model(calls)
        )
    # The abandoned reading runs to its end before the count.
    readers.shutdown(wait=True)
    assert calls == []


def test_redirects_share_one_deadline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each hop is quick, and all of them together are not."""
    asked: list[str] = []
    clock = SimpleNamespace(now=100.0)
    monkeypatch.setattr(httpclient, "time", SimpleNamespace(monotonic=lambda: clock.now))

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path in ("/robots.txt", "/.well-known/tdmrep.json"):
            return httpx.Response(404)
        asked.append(request.url.path)
        clock.now += 0.1
        return httpx.Response(302, headers={"location": f"/{len(asked)}"})

    client = _client(tmp_path, httpx.MockTransport(answer))
    with download_deadline(0.15), pytest.raises(DownloadDeadlineError):
        client.fetch("https://slow.test/start")
    assert len(asked) == 2


def test_a_wait_longer_than_the_deadline_is_not_begun(tmp_path: Path) -> None:
    """The delay between two requests to a site counts too."""
    client = _client(tmp_path, httpx.MockTransport(lambda _request: httpx.Response(200)), delay=9)
    client.fetch("https://busy.test/a")
    began = time.monotonic()
    with download_deadline(0.2), pytest.raises(DownloadDeadlineError):
        client.fetch("https://busy.test/b")
    assert time.monotonic() - began < 1


def test_without_a_deadline_nothing_changes(tmp_path: Path) -> None:
    """The deadline ends with its block."""
    client = _client(tmp_path, httpx.MockTransport(lambda _request: httpx.Response(200)))
    with download_deadline(0.0), pytest.raises(DownloadDeadlineError):
        client.fetch("https://a.test/x")
    assert client.fetch("https://a.test/x").status_code == 200


@pytest.mark.parametrize("late", ["/robots.txt", "/.well-known/tdmrep.json"])
def test_a_deadline_is_no_verdict_about_the_site(late: str) -> None:
    """The next visitor asks for the policy again, instead of being refused for half an hour."""
    hurried = [True]

    def send(url: str) -> PolicyReply:
        if hurried[0] and url.endswith(late):
            raise DownloadDeadlineError(url)
        return PolicyReply(404, "", b"")

    policy = SitePolicy(send)
    with pytest.raises(DownloadDeadlineError):
        policy.allows("https://a.test/x", "https://a.test")
    hurried[0] = False
    assert policy.allows("https://a.test/x", "https://a.test")
