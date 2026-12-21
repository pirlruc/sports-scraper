"""A page that the model cannot read must not spend the budget of every day."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.orm import Session

from sports_api.httpcache import due_first
from sports_api.llm import LlmBudgetError, LlmError, document_text, enrich_event_from_document
from sports_api.models import Event
from sports_api.models_ops import HttpCache
from sports_api.pipeline import upsert_event
from tests.llmkit import FakeService, chat, llm_settings
from tests.test_pipeline import _draft

URL = "https://example.test/reg"
NOW = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)


def _read(
    session: Session, event: Event, service: FakeService, now: datetime, text: str = "Regulamento"
) -> bool:
    """Read a document, and return whether it was worth reading."""
    body = f"<html><body><p>{text}</p></body></html>".encode()
    settings = llm_settings()
    return enrich_event_from_document(
        session, event, URL, body, settings, transport=service.transport, now=now
    )


def test_a_page_that_always_fails_stops_after_four_calls(session: Session) -> None:
    """The wait grows. A changed text starts again."""
    event = upsert_event(session, _draft("atrp"))
    service = FakeService(httpx.Response(500))
    failures = []
    for hour in range(24 * 30):
        try:
            _read(session, event, service, NOW + timedelta(hours=hour))
        except LlmError:
            failures.append(hour)
    assert failures == [0, 6, 30, 102]
    with pytest.raises(LlmError):
        _read(session, event, service, NOW, "Novo regulamento")
    assert len(service.requests) == 5


def test_a_spent_budget_waits_for_the_next_day(session: Session) -> None:
    """It does not count as a failure of the page."""
    event = upsert_event(session, _draft("atrp"))
    body = b"<html><body><p>Regulamento</p></body></html>"
    with pytest.raises(LlmBudgetError):
        enrich_event_from_document(session, event, URL, body, llm_settings(budget=0), now=NOW)
    row = session.get_one(HttpCache, URL)
    assert (row.extraction_attempts, row.extraction_retry_at) == (
        0,
        datetime(2026, 6, 2, tzinfo=UTC),
    )
    fresh = {URL: NOW - timedelta(days=9)}
    row.fetched_at = NOW
    session.flush()
    assert due_first(session, [URL], fresh, NOW) == []
    assert due_first(session, [URL], fresh, NOW + timedelta(days=1)) == [URL]
    service = FakeService(chat({"event_type": ""}))
    assert not _read(session, event, service, NOW)
    assert _read(session, event, service, NOW + timedelta(days=1))
    assert due_first(session, [URL], fresh, NOW + timedelta(days=1)) == []


def test_menus_and_scripts_are_not_part_of_the_text() -> None:
    """The header stays, because the date is often there."""
    page = (
        b"<html><body><header>14 de junho</header><nav>Inicio</nav><script>var x</script>"
        b"<style>p{}</style><p>Partida</p><footer>Contactos</footer></body></html>"
    )
    assert document_text(page).split() == ["14", "de", "junho", "Partida"]
