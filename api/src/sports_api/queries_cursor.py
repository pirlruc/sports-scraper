"""Date keyset cursors for the event list."""

import base64
import uuid
from datetime import date


def encode_cursor(day: date, ident: uuid.UUID) -> str:
    """Encode a date keyset cursor.

    Args:
        day: Start date of the last row.
        ident: Identifier of the last row.

    Returns:
        A URL-safe cursor.
    """
    raw = f"{day.isoformat()}|{ident}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def decode_cursor(cursor: str) -> tuple[date, uuid.UUID]:
    """Decode a date keyset cursor.

    Args:
        cursor: Value from a previous page.

    Returns:
        The start date and identifier.

    Raises:
        ValueError: The cursor is not a date and a UUID.
    """
    raw = base64.urlsafe_b64decode(cursor.encode()).decode()
    day, ident = raw.split("|", 1)
    return date.fromisoformat(day), uuid.UUID(ident)
