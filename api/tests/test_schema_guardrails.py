"""The schema meets the SQL guardrails that a test can read from the catalog."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from sports_api.models import UNPRICED_CENTS
from sports_api.queries_page import _price

_NO_INDEX = text(
    "SELECT c.conrelid::regclass::text, a.attname FROM pg_constraint c "
    "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = c.conkey[1] "
    "WHERE c.contype = 'f' AND NOT EXISTS (SELECT 1 FROM pg_index i "
    "WHERE i.indrelid = c.conrelid AND i.indkey[0] = c.conkey[1])"
)


def test_every_foreign_key_column_has_an_index(session: Session) -> None:
    """SQL-KEY-001: PostgreSQL does not make one."""
    assert session.execute(_NO_INDEX).all() == []


def test_the_extensions_are_at_the_pinned_versions(session: Session) -> None:
    """SQL-EXT-001: the versions of the image that docker-compose pins."""
    rows = session.execute(
        text("SELECT extname, extversion FROM pg_extension WHERE extname IN ('pg_trgm','unaccent')")
    )
    assert {(row[0], row[1]) for row in rows} == {("pg_trgm", "1.6"), ("unaccent", "1.1")}


def test_the_price_sort_has_an_index_of_its_expression(session: Session) -> None:
    """SQL-KEY-003: same expression as the ORDER BY, and the unique id last."""
    found = session.scalar(
        text("SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_events_price_sort'")
    )
    assert found is not None
    assert f"COALESCE(price_min_cents, {UNPRICED_CENTS}), id" in found
    assert str(_price().compile(compile_kwargs={"literal_binds": True})) == (
        f"coalesce(events.price_min_cents, {UNPRICED_CENTS})"
    )
