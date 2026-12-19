"""ATRP detail fetches from the worker."""

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from sports_api.adapters import EventDraft, build_registry
from sports_api.crawl_detail import _wants_detail
from sports_api.httpclient import FetchResult
from sports_api.models import Event, SyncJob
from sports_api.worker import process_queue
from tests.test_atrp import _calendar, _page


def _listed(count: int) -> bytes:
    """A calendar with count events."""
    lines = ["BEGIN:VCALENDAR"]
    for number in range(count):
        lines.append(
            "BEGIN:VEVENT\n"
            f"UID:e{number}\nSUMMARY:Prova {number}\nDTSTART:20260615\n"
            f"URL:https://example.test/e{number}\nEND:VEVENT"
        )
    lines.append("END:VCALENDAR")
    return "\n".join(lines).encode()


def test_atrp_detail_fetch_stops_at_the_cap(session: Session) -> None:
    """The worker reads the iCal list and at most 20 event pages."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    session.add(SyncJob(kind="events", status="queued", source_id="atrp"))
    session.commit()
    calls: list[str] = []

    def fetch(url: str) -> FetchResult:
        """Fetch."""
        calls.append(url)
        if url.endswith("ical=1"):
            body = _listed(31)
        elif url == "https://example.test/e0":
            body = _calendar("Prova 0", UID="e0", DTSTART="20260615", URL="https://example.test/e0")
        else:
            body = b"<html></html>"
        return _page(body, url)

    registry = build_registry(Path("src/sports_api/islands.yml"))
    assert process_queue(session, registry, fetch, now) == 1
    assert sum(url.startswith("https://example.test/e") for url in calls) == 20
    assert session.query(Event).filter(Event.name == "Prova 0").count() == 1


def test_atrp_skips_a_detail_that_is_the_list_or_fails(session: Session) -> None:
    """A list URL and a failed detail fetch do not add another run."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    session.add(SyncJob(kind="events", status="queued", source_id="atrp"))
    session.commit()
    list_url = "https://atrp.pt/provas/?ical=1"

    def fetch(url: str) -> FetchResult:
        """Fetch."""
        if url == list_url:
            same = _calendar("Mesma", UID="same", DTSTART="20260615", URL=list_url)
            boom = _calendar(
                "Falha", UID="boom", DTSTART="20260615", URL="https://example.test/boom"
            )
            body = same.replace(b"END:VCALENDAR", b"") + boom.replace(b"BEGIN:VCALENDAR\n", b"")
        elif "boom" in url:
            raise RuntimeError("detail failed")
        else:
            body = b"<html></html>"
        return _page(body, url)

    registry = build_registry(Path("src/sports_api/islands.yml"))
    assert process_queue(session, registry, fetch, now) == 1


def test_detail_window() -> None:
    """A past race is not read again."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    past = EventDraft(
        source_id="atrp",
        external_id="old",
        source_url="https://example.test/old",
        name="Old",
        start_date=now.date().replace(year=2020),
        event_type="road",
        sub_discipline="road",
        region="mainland",
    )
    assert _wants_detail(past, now) is False
    assert _wants_detail(replace(past, start_date=now.date()), now) is True
    denied = replace(past, start_date=now.date(), source_url="https://dev.racefinder.pt/x")
    assert _wants_detail(denied, now) is False
