"""Each field of a submission stops at the size of its column. Too long is a 422, not a 500."""

import pytest
from callapi import call
from sqlalchemy.orm import Session
from test_api import _client
from test_submissions import _BASE_SUBMISSION

from sports_api.config import Settings

URL = "https://example.invalid/"
LIMITS = {
    "name": 300,
    "event_type": 40,
    "sub_discipline": 40,
    "region": 20,
    "district": 80,
    "municipality": 120,
    "official_url": 2000,
    "registration_url": 2000,
    "regulamento_url": 2000,
    "guia_do_atleta_url": 2000,
    "organizer_name": 200,
    "notes": 2000,
}


def _value(field: str, length: int) -> str:
    """Return a value of a given length, shaped like an address when the field is one."""
    if field.endswith("_url"):
        return URL + "a" * (length - len(URL))
    return "a" * length


@pytest.mark.parametrize("field", sorted(LIMITS))
def test_a_field_over_its_limit_is_refused_before_the_database(
    session: Session, settings: Settings, field: str
) -> None:
    """One character more than the column holds."""
    _ = session
    body = {**_BASE_SUBMISSION, field: _value(field, LIMITS[field] + 1)}
    assert call(_client(settings), "POST", "/api/v1/submissions", body=body).status_code == 422


@pytest.mark.parametrize("field", sorted(LIMITS))
def test_a_field_at_its_limit_is_not_a_server_error(
    session: Session, settings: Settings, field: str
) -> None:
    """The column takes what the schema lets through."""
    _ = session
    body = {**_BASE_SUBMISSION, field: _value(field, LIMITS[field])}
    assert call(_client(settings), "POST", "/api/v1/submissions", body=body).status_code < 500


def test_the_review_note_is_bound_too(session: Session, settings: Settings) -> None:
    """The operator note is stored as text, so it has a limit."""
    _ = session
    path = "/api/v1/admin/submissions/00000000-0000-0000-0000-000000000000/reject"
    headers = {"X-API-Key": settings.api_key}
    client = _client(settings)
    long = call(client, "POST", path, headers=headers, body={"review_note": "a" * 2001})
    assert long.status_code == 422
    assert (
        call(client, "POST", path, headers=headers, body={"review_note": "ok"}).status_code == 404
    )
