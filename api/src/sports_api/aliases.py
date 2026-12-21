"""Lead the id and slug of a merged event to the event that was kept."""

import uuid
from collections.abc import Collection

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from sports_api.models_merge import EventAlias


def current_ids(session: Session, idents: Collection[uuid.UUID]) -> list[uuid.UUID]:
    """Replace the ids of merged events, and drop repeats.

    Args:
        session: Open database session.
        idents: Event ids from a client.

    Returns:
        Ids in the order they came. An unknown id is returned as it is.
    """
    rows = session.execute(
        select(EventAlias.old_id, EventAlias.event_id).where(EventAlias.old_id.in_(idents))
    )
    moved = {row.old_id: row.event_id for row in rows}
    return list(dict.fromkeys(moved.get(ident, ident) for ident in idents))


def kept_id(session: Session, ident: uuid.UUID | None, slug: str) -> uuid.UUID | None:
    """Find the event that replaced a merged one.

    Args:
        session: Open database session.
        ident: Old id, when the address has one.
        slug: Old slug.

    Returns:
        The id of the kept event, or None.
    """
    return session.scalars(
        select(EventAlias.event_id).where(
            or_(EventAlias.old_id == ident, EventAlias.old_slug == slug)
        )
    ).first()
