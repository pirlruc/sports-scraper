"""Two stored rows of one race, for the merge tests."""

import uuid
from datetime import date

import pytest
from sqlalchemy.orm import Session

from sports_api.merging import merge_events
from sports_api.models import Event
from sports_api.present import ApiError
from tests.rows import make_event

DAY = date(2026, 8, 1)


def make_pair(session: Session) -> tuple[Event, Event]:
    """Store two rows of one race. The first one is meant to stay."""
    keep = make_event("Corrida Ficticia", DAY)
    gone = make_event("GP Corrida Ficticia", DAY)
    session.add_all((keep, gone))
    session.flush()
    return keep, gone


def refused_code(session: Session, keep: uuid.UUID, gone: uuid.UUID) -> str:
    """Return the code of a refused merge."""
    with pytest.raises(ApiError) as caught:
        merge_events(session, keep, gone)
    session.rollback()
    return caught.value.code
