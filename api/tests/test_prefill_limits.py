"""The public pre-fill leaves no cache, spends its own budget, and answers in time."""

import json
import threading
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from analysiskit import Site
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.orm import Session

from sports_api import submission_prefill
from sports_api.config import Settings
from sports_api.httpclient import FetchResult
from sports_api.llm_budget import consume_llm_slot
from sports_api.models_ops import HttpCache
from sports_api.present import ApiError
from sports_api.submission_prefill import prefill_submission
from test_prefill import GAP, TODAY, URL, WRITTEN

SETTINGS = Settings(
    api_key="test-api-key-0123456789",
    llm_default_base_url="https://llm.example.test/v1",
    llm_default_model="gpt-test",
    llm_default_api_key=SecretStr("secret"),
    llm_default_daily_budget=0,
    llm_prefill_daily_budget=2,
)
_IDLE = (
    "SELECT count(*) FROM pg_stat_activity "
    "WHERE datname = current_database() AND state = 'idle in transaction'"
)
ANSWER = {"name": "Corrida da Ponte", "start_date": "2027-03-14", "municipality": "Faro"}


class Validated(Site):
    """A site whose pages carry validators, so a cache would keep them."""

    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
        """Return the document with an ETag."""
        return FetchResult(
            url, self.status, self.body, "abc", False, "Mon, 01 Jan 2027 00:00:00 GMT"
        )


class Slow(Site):
    """A site that takes its time."""

    def fetch(self, url: str, etag: str = "", last_modified: str = "") -> FetchResult:
        """Wait, then return the document."""
        threading.Event().wait(0.4)
        return FetchResult(url, 200, self.body, "", False)


def _model(calls: list[int]) -> httpx.MockTransport:
    """Return a model that counts its calls."""

    def answer(_request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(ANSWER)}}]})

    return httpx.MockTransport(answer)


def test_a_visitor_page_writes_no_file_and_no_row(session: Session, tmp_path: Path) -> None:
    """A page with validators used to be kept on the volume, for any address."""
    out = prefill_submission(session, URL, SETTINGS, TODAY, client=Validated(tmp_path, WRITTEN))
    assert out.name == "Trail de Vila do Conde"
    session.commit()
    assert list(tmp_path.iterdir()) == []
    assert session.query(HttpCache).count() == 0


def test_the_prefill_has_a_budget_of_its_own(session: Session, tmp_path: Path) -> None:
    """It spends llm_prefill_daily_budget and leaves the budget of the operator alone."""
    calls: list[int] = []
    site = Site(tmp_path, GAP)
    for _ in range(2):
        out = prefill_submission(
            session, URL, SETTINGS, TODAY, client=site, transport=_model(calls)
        )
        assert out.read_by == "model"
    with pytest.raises(ApiError) as caught:
        prefill_submission(session, URL, SETTINGS, TODAY, client=site, transport=_model(calls))
    assert caught.value.code == "no_race"
    assert len(calls) == 2
    today = datetime.now(UTC).date()
    assert consume_llm_slot(session, 3, today=today)
    spent = SETTINGS.model_copy(
        update={"llm_default_daily_budget": 100, "llm_prefill_daily_budget": 0}
    )
    with pytest.raises(ApiError):
        prefill_submission(session, URL, spent, TODAY, client=site, transport=_model(calls))
    assert len(calls) == 2


def test_no_transaction_is_open_while_the_model_answers(session: Session, tmp_path: Path) -> None:
    """The model can take a minute, so the connection goes back to the pool first."""
    seen: list[int] = []

    def answer(_request: httpx.Request) -> httpx.Response:
        with session.get_bind().engine.connect() as link:
            seen.append(link.scalar(text(_IDLE)) or 0)
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(ANSWER)}}]})

    session.query(HttpCache).count()
    prefill_submission(
        session,
        URL,
        SETTINGS,
        TODAY,
        client=Validated(tmp_path, GAP),
        transport=httpx.MockTransport(answer),
    )
    assert seen == [0]


def test_a_slow_page_is_cut_off_before_the_proxy_gives_up(
    session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The proxy waits 30 s. The reading is bound below that, and says so."""
    assert submission_prefill.DEADLINE_SECONDS < 30
    monkeypatch.setattr(submission_prefill, "DEADLINE_SECONDS", 0.05)
    with pytest.raises(ApiError) as caught:
        prefill_submission(session, URL, SETTINGS, TODAY, client=Slow(tmp_path, WRITTEN))
    assert (caught.value.status_code, caught.value.code) == (504, "prefill_timeout")
