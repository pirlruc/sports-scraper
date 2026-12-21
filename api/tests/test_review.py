"""The operator sees the upcoming races that lack facts or that a model filled."""

from datetime import date, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from sports_api.models import EnrollmentWindow, Event
from sports_api.review import review_list
from sports_api.schema_edit_out import ReviewPageOut
from sports_api.settings import Settings
from tests.callapi import call
from tests.editkit import DAY, crawled, draft, edited
from tests.readjson import read_model
from tests.test_api import _client


def _race(session: Session, name: str, day: date = DAY) -> Event:
    """Store a race with its own identity at the source."""
    item = draft(name, day)
    item.external_id = name
    return crawled(session, item)


def _unpriced(session: Session, name: str, day: date = DAY) -> Event:
    """Store a race whose phases are unknown."""
    event = _race(session, name, day)
    session.execute(delete(EnrollmentWindow).where(EnrollmentWindow.event_id == event.id))
    return event


def test_races_without_facts_or_with_facts_of_a_model_are_listed(session: Session) -> None:
    """A complete race read by rules, a past one, and a cancelled one are left out."""
    complete = _race(session, "Completa")
    edited(session, complete, {"facts": {"start_place": "Largo da Feira"}})
    _unpriced(session, "Sem preço")
    read = _race(session, "Lida")
    read.extracted_by_model = "gemini-test"
    _unpriced(session, "Antiga", DAY - timedelta(days=400))
    gone = _unpriced(session, "Anulada")
    gone.status = "cancelled"
    session.commit()
    page = review_list(session, DAY - timedelta(days=1), 10)
    assert page.total == 2
    rows = {row.name: (row.missing, row.model) for row in page.items}
    assert rows == {
        "Sem preço": (["prices", "start_place", "regulation"], ""),
        "Lida": (["start_place", "regulation"], "gemini-test"),
    }
    assert len(review_list(session, DAY - timedelta(days=1), 1).items) == 1
    assert review_list(session, date.max, 10).total == 0


def test_the_list_needs_the_key(session: Session, settings: Settings) -> None:
    """It is an operator route."""
    _unpriced(session, "Sem preço")
    session.commit()
    client = _client(settings)
    assert call(client, "GET", "/api/v1/admin/review").status_code == 401
    answer = call(
        client, "GET", "/api/v1/admin/review?limit=5", headers={"X-API-Key": settings.api_key}
    )
    assert read_model(answer, ReviewPageOut).items[0].missing[0] == "prices"
