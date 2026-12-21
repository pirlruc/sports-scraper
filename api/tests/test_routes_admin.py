"""Suggestions, merges, and old addresses, through HTTP."""

import uuid
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session
from starlette.testclient import TestClient

from sports_api.matching import Limits
from sports_api.models import Event, EventChange, EventSource
from sports_api.schema_merge import MergeOut, MergeSuggestionsOut
from sports_api.schemas import EventDetailOut, EventPageOut
from sports_api.settings import Settings
from sports_api.suggestions import suggest_merges
from tests.callapi import call
from tests.readjson import read_model
from tests.rows import make_event
from tests.test_api import _client

BASE = "/api/v1/admin"
SOON = datetime.now(UTC).date() + timedelta(days=30)


def _key(settings: Settings) -> dict[str, str]:
    """Return the operator header."""
    return {"X-API-Key": settings.api_key}


def _stored(session: Session) -> tuple[Event, Event]:
    """Store one race twice. Only the second row knows the town."""
    blank, full = make_event("São Silvestre de Mortágua 2026", SOON), make_event("x", SOON)
    blank.municipality, blank.district = "", ""
    full.name, full.normalized_name = "São Silvestre de Mortágua", "sao silvestre de mortagua"
    full.municipality, full.district, full.slug = "Mortágua", "Viseu", "mortagua"
    session.add_all((blank, full))
    session.flush()
    session.add_all(
        (
            EventSource(event_id=blank.id, source_id="aminhacorrida", external_id="1"),
            EventSource(event_id=full.id, source_id="fpatletismo", external_id="2"),
        )
    )
    session.commit()
    return blank, full


def _suggested(client: TestClient, settings: Settings) -> MergeSuggestionsOut:
    """Read the suggestions."""
    answer = call(client, "GET", f"{BASE}/merge-suggestions", headers=_key(settings))
    return read_model(answer, MergeSuggestionsOut)


def test_every_route_needs_the_key(session: Session, settings: Settings) -> None:
    """Without the operator key nothing is shown or changed."""
    blank, full = _stored(session)
    client = _client(settings)
    ids = {"keep_id": str(full.id), "duplicate_id": str(blank.id)}
    pair = {"first_id": str(full.id), "second_id": str(blank.id)}
    assert call(client, "GET", f"{BASE}/merge-suggestions").status_code == 401
    assert call(client, "POST", f"{BASE}/events/merge", body=ids).status_code == 401
    assert call(client, "POST", f"{BASE}/merge-suggestions/dismiss", body=pair).status_code == 401


def test_a_suggested_pair_is_merged(session: Session, settings: Settings) -> None:
    """The row with a town is proposed to stay. The old address keeps working."""
    blank, full = _stored(session)
    blank_id, blank_slug, full_id = str(blank.id), blank.slug, str(full.id)
    client = _client(settings)
    (item,) = _suggested(client, settings).items
    assert (item.keep.id, item.duplicate.id, item.strong) == (full_id, blank_id, True)
    assert item.duplicate.sources == ["aminhacorrida"]
    body = {"keep_id": full_id, "duplicate_id": blank_id}
    answer = call(client, "POST", f"{BASE}/events/merge", headers=_key(settings), body=body)
    assert read_model(answer, MergeOut).source_count == 2
    assert _suggested(client, settings).items == []
    _old_addresses_work(client, (blank_id, blank_slug), full_id)


def _old_addresses_work(client: TestClient, addresses: tuple[str, str], full_id: str) -> None:
    """Check each endpoint that takes the id or slug of an event."""
    blank_id, _ = addresses
    for old in addresses:
        found = call(client, "GET", f"/api/v1/events/{old}")
        assert read_model(found, EventDetailOut).id == full_id
        assert call(client, "GET", f"/api/v1/events/{old}.ics").status_code == 200
    both = {"ids": f"{blank_id},{full_id}"}
    page = read_model(call(client, "GET", "/api/v1/events", params=both), EventPageOut)
    assert [row.id for row in page.items] == [full_id]
    calendar = call(client, "GET", "/api/v1/calendar/events.ics", params=both)
    assert calendar.text.count("BEGIN:VEVENT") == 1
    changes = call(client, "GET", "/api/v1/events/changes", params={"event_ids": blank_id})
    assert full_id in changes.text
    assert call(client, "GET", f"/api/v1/events/{uuid.uuid4()}").status_code == 404


def test_a_dismissed_pair_does_not_come_back(session: Session, settings: Settings) -> None:
    """The answer of the operator is remembered, also when it is given twice."""
    blank, full = _stored(session)
    client = _client(settings)
    url = f"{BASE}/merge-suggestions/dismiss"
    body = {"first_id": str(full.id), "second_id": str(blank.id)}
    for _ in range(2):
        assert call(client, "POST", url, headers=_key(settings), body=body).status_code == 204
    assert _suggested(client, settings).items == []
    same = {"first_id": str(full.id), "second_id": str(full.id)}
    assert call(client, "POST", url, headers=_key(settings), body=same).status_code == 400
    unknown = {"first_id": str(full.id), "second_id": str(uuid.uuid4())}
    assert call(client, "POST", url, headers=_key(settings), body=unknown).status_code == 404


def test_only_near_days_are_compared(session: Session) -> None:
    """Another week is another race, and an old race is not worth an answer."""
    for days in (0, 7, -400, -401):
        event = make_event(f"Corrida Ficticia {days}", SOON + timedelta(days=days))
        event.name, event.normalized_name = "Corrida Ficticia", f"corrida {days}"
        session.add(event)
    session.commit()
    assert suggest_merges(session, date.today(), Limits()) == []
    assert session.query(EventChange).count() == 0


def test_a_race_that_fits_two_towns_is_not_sure(session: Session) -> None:
    """Only one of the towns can be right, so both pairs are marked as doubtful."""
    for town in ("Moura", "Beja", ""):
        event = make_event("Corrida dos Cocheiros", SOON, district="Beja")
        event.municipality, event.slug = town, f"cocheiros-{town}"
        session.add(event)
    session.commit()
    found = suggest_merges(session, date.today(), Limits())
    unsure = [item for item in found if not item.duplicate.municipality]
    assert [item.strong for item in unsure] == [False, False]
