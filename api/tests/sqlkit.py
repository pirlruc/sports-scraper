"""Read raw SQL results through one typed boundary."""

from sqlalchemy import Connection, text
from sqlalchemy.orm import Session


def rows(link: Connection | Session, sql: str, **binds: object) -> list[tuple[object, ...]]:
    """Return every row of a statement as a tuple."""
    return [tuple(row) for row in link.execute(text(sql), binds)]


def cell(link: Connection | Session, sql: str, **binds: object) -> object:
    """Return the first column of the first row, or None."""
    found = rows(link, sql, **binds)
    return found[0][0] if found else None
