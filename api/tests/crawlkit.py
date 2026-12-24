"""Fixtures shared by the crawl tests."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from pydantic import SecretStr
from sqlalchemy.orm import Session
from test_pipeline import _draft

from sports_api.adapters import EventDraft, Lap2GoAdapter
from sports_api.config import Settings
from sports_api.httpclient import FetchResult
from sports_api.models import ScrapeRunError

CALENDAR = "https://lap2go.com/pt/event/list"
NOW = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)
LLM = Settings(
    api_key="test-api-key-0123456789",
    llm_default_base_url="https://llm.example.test/v1",
    llm_default_model="gpt-test",
    llm_default_api_key=SecretStr("secret"),
    llm_default_daily_budget=0,
)


def listed(number: int, *, days: int = 60) -> EventDraft:
    """Return one of four calendar entries on a given day."""
    draft = _draft("lap2go")
    draft.external_id = f"e{number}"
    draft.source_url = f"https://example.test/e{number}"
    draft.name = ("Alfa", "Brava", "Carlota", "Dunas")[number]
    draft.municipality = ("Faro", "Braga", "Viseu", "Aveiro")[number]
    draft.start_date = NOW.date() + timedelta(days=days)
    return draft


class FixedAdapter(Lap2GoAdapter):
    """A calendar of fixed drafts whose event pages can fail."""

    def __init__(self, *drafts: EventDraft, detail: EventDraft | Exception | None = None) -> None:
        self.drafts = list(drafts)
        self.found = detail

    def discover(self, page: FetchResult) -> list[EventDraft]:
        """List the drafts on the calendar page only."""
        return self.drafts if page.url == CALENDAR else []

    def detail(self, page: FetchResult) -> EventDraft | None:
        """Return or raise the configured detail."""
        if isinstance(self.found, Exception):
            raise self.found
        return self.found


def serve(calls: list[str], *, broken: tuple[str, ...] = ()) -> Callable[[str], FetchResult]:
    """Return a fetcher that records calls and fails on the broken URLs."""

    def fetch(url: str) -> FetchResult:
        calls.append(url)
        status = 500 if any(part in url for part in broken) else 200
        return FetchResult(url, status, b"<html><body>Regulamento</body></html>", "", False)

    return fetch


def run_errors(session: Session) -> list[str]:
    """Return every stored diagnostic."""
    return [row.message for row in session.query(ScrapeRunError).all()]
