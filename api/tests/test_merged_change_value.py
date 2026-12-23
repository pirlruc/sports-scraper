"""The `merged` change tells the reader which kept distance stands for each one that went."""

import json

from mergekit import make_pair
from rows import make_distance
from sqlalchemy import select
from sqlalchemy.orm import Session

from sports_api.merging import merge_events
from sports_api.models import EventChange


def test_merged_change_carries_the_distance_map(session: Session) -> None:
    """A twin maps to the kept distance, a moved distance to itself, and the event id stays."""
    keep, gone = make_pair(session)
    ten, twin = make_distance(keep, 10, "10k"), make_distance(gone, 10, "10k")
    only = make_distance(gone, 21, "21k")
    session.add_all((ten, twin, only))
    session.commit()
    keep_id, gone_id = keep.id, gone.id
    ten_id, twin_id, only_id = ten.id, twin.id, only.id
    merge_events(session, keep_id, gone_id)
    change = session.scalars(select(EventChange).where(EventChange.change_type == "merged")).one()
    assert change.old_value == str(gone_id)
    assert change.new_value is not None
    moved = {str(twin_id): str(ten_id), str(only_id): str(only_id)}
    assert change.new_value == json.dumps(
        {"event_id": str(keep_id), "distances": moved}, sort_keys=True
    )
