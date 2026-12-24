"""With a key, what the worker reads goes through its model once per version."""

import httpx
import pytest
from crawlkit import CALENDAR, LLM, NOW, FixedAdapter, listed, run_errors, serve
from llmkit import FakeService, chat
from sqlalchemy.orm import Session

from sports_api.config import Settings
from sports_api.crawl import run_source
from sports_api.llm_wire import Json
from sports_api.models import Event

MODEL = LLM.model_copy(update={"llm_default_daily_budget": 20})
REPLY: dict[str, Json] = {
    "display_name": "",
    "locality": "",
    "circuits": [],
    "distances": [],
    "evidence": [],
}


@pytest.fixture(name="service")
def _service(monkeypatch: pytest.MonkeyPatch) -> FakeService:
    """Answer every call of the worker offline."""
    service = FakeService(chat(REPLY))
    client = httpx.Client

    def offline(*, transport: object, timeout: float) -> httpx.Client:
        """Open a client that reaches the fake service."""
        _ = transport
        return client(transport=service.transport, timeout=timeout)

    monkeypatch.setattr("sports_api.llm_transport.httpx.Client", offline)
    return service


def _crawl(session: Session, adapter: FixedAdapter, settings: Settings) -> None:
    """Run one crawl."""
    run_source(session, adapter, serve([]), NOW, "full", settings)


def test_a_page_is_sent_once_with_the_name_of_the_calendar(
    session: Session, service: FakeService
) -> None:
    """The second crawl finds the same text and makes no call."""
    adapter = FixedAdapter(listed(0), detail=listed(0))
    for _ in range(2):
        _crawl(session, adapter, MODEL)
    assert len(service.requests) == 1
    assert "Nome no calend" in service.requests[0].content.decode()
    assert session.query(Event).one().extracted_by_model == "rules"


def test_a_race_without_a_page_is_read_from_its_entry(
    session: Session, service: FakeService
) -> None:
    """The entry of the calendar is the page. Without a model nothing is read."""
    entry = listed(1)
    entry.source_url = CALENDAR
    adapter = FixedAdapter(entry)
    _crawl(session, adapter, MODEL.model_copy(update={"llm_default_model": ""}))
    assert not service.requests
    for _ in range(2):
        _crawl(session, adapter, MODEL)
    assert len(service.requests) == 1
    assert "Brava" in service.requests[0].content.decode()


def test_a_page_that_the_adapter_cannot_read_falls_back_to_the_entry(
    session: Session, service: FakeService
) -> None:
    """The race still passes through the model."""
    _crawl(session, FixedAdapter(listed(2), detail=None), MODEL)
    assert len(service.requests) == 1


def test_a_spent_budget_is_reported_once(session: Session, service: FakeService) -> None:
    """Three races wait for tomorrow, and the run has one line about it."""
    entries = [listed(number) for number in range(3)]
    for entry in entries:
        entry.source_url = CALENDAR
    _crawl(session, FixedAdapter(*entries), LLM)
    assert not service.requests
    assert [line for line in run_errors(session) if "budget" in line] == [
        "LLM daily budget is spent"
    ]
    assert session.query(Event).count() == 3
