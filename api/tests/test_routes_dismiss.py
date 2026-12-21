"""An operator says that two events are different races."""

import uuid

from sqlalchemy.orm import Session

from sports_api.settings import Settings
from tests.callapi import call
from tests.test_api import _client
from tests.test_routes_admin import BASE, _key, _stored, _suggested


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
