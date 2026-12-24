"""The operator chooses models over HTTP. No answer and no log line holds a key."""

from collections.abc import Iterator

import pytest
from callapi import BodyValue, call
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy.orm import Session
from starlette.testclient import TestClient

from sports_api.app import create_app
from sports_api.config import Settings
from sports_api.db import make_engine, make_session_factory

KEY = "sk-very-secret-key"
URL = "/api/v1/admin/models"
BODY: dict[str, BodyValue] = {
    "provider": "anthropic",
    "model": "claude-haiku-5-5",
    "daily_budget": 9,
    "api_key": KEY,
}


@pytest.fixture(name="client")
def _client(settings: Settings, session: Session) -> Iterator[TestClient]:
    """Client of a server that can store keys. The session empties the tables."""
    _ = session
    ready = settings.model_copy(
        update={"settings_key": SecretStr(Fernet.generate_key().decode()), "llm_default_model": ""}
    )
    engine = make_engine(ready)
    yield TestClient(create_app(ready, make_session_factory(engine)))
    engine.dispose()


def _auth(settings: Settings) -> dict[str, str]:
    """Return the header of the operator."""
    return {"X-API-Key": settings.api_key}


def test_a_key_goes_in_and_never_comes_out(client: TestClient, settings: Settings) -> None:
    """Every answer after the change is searched for it."""
    head = _auth(settings)
    answers = [
        call(client, "PUT", f"{URL}/worker", headers=head, body=BODY),
        call(client, "GET", URL, headers=head),
        call(client, "GET", "/api/v1/admin/capabilities", headers=head),
        call(client, "DELETE", f"{URL}/worker", headers=head),
    ]
    assert [answer.status_code for answer in answers] == [200] * 4
    assert all(KEY not in answer.text for answer in answers)
    assert '"origin":"interface"' in answers[1].text
    assert '"origin":"interface"' not in answers[3].text


@pytest.mark.parametrize(
    "change",
    [
        {"provider": "https://evil.example"},
        {"model": "a b"},
        {"daily_budget": -1},
        {"api_key": f"{KEY}\r\nX-Other: 1"},
        {"base_url": "http://127.0.0.1"},
    ],
)
def test_a_refused_body_is_not_repeated(
    client: TestClient, settings: Settings, change: dict[str, BodyValue]
) -> None:
    """The error names the field. A validation error of the framework would echo the body."""
    answer = call(client, "PUT", f"{URL}/worker", headers=_auth(settings), body=BODY | change)
    assert answer.status_code == 422
    assert KEY not in answer.text and next(iter(change)) in answer.text


def test_a_missing_field_does_not_echo_the_key(client: TestClient, settings: Settings) -> None:
    """The framework repeats the whole object for a field that is missing."""
    body: dict[str, BodyValue] = {"provider": "anthropic", "api_key": KEY}
    answer = call(client, "PUT", f"{URL}/worker", headers=_auth(settings), body=body)
    assert (answer.status_code, KEY in answer.text) == (422, False)


def test_only_the_operator_reaches_the_models(client: TestClient) -> None:
    """Reading them needs the key of the operator too."""
    for method, path in (("GET", URL), ("PUT", f"{URL}/worker"), ("POST", f"{URL}/worker/test")):
        assert call(client, method, path, headers={"X-API-Key": "wrong"}).status_code == 401


def test_a_use_without_a_model_cannot_be_tried(client: TestClient, settings: Settings) -> None:
    """The answer says that none is configured."""
    off = call(client, "POST", f"{URL}/worker/test", headers=_auth(settings))
    assert (off.status_code, '"model_off"' in off.text) == (409, True)
