"""Pin the extension versions, and index the approved event and the price sort.

Revision ID: d6a2c8e41b97
Revises: c1e5a7d93f20
Create Date: 2026-12-23 14:00:00.000000

SQL-EXT-001: the versions are those of the pinned image, postgres 18.6. SQL-KEY-001: the
foreign key ``event_submissions.approved_event_id`` has an index. SQL-KEY-003: the sort by
price has an index on its own expression, with the unique id last. The indexes are built
outside a transaction, and an invalid one from a failed run is dropped first.
"""

from alembic import op
from alembic.operations import Operations

revision: str = "d6a2c8e41b97"
down_revision: str | None = "c1e5a7d93f20"

_EXTENSIONS = (("pg_trgm", "1.6"), ("unaccent", "1.1"))
_UNPRICED = 2_000_000_000


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


def upgrade() -> None:
    """Move each extension to the pinned version and build the two indexes."""
    ops = _ops()
    for name, version in _EXTENSIONS:
        ops.execute(f"CREATE EXTENSION IF NOT EXISTS {name} VERSION '{version}'")
        ops.execute(f"ALTER EXTENSION {name} UPDATE TO '{version}'")
    with op.get_context().autocommit_block():
        ops.execute("SET lock_timeout = '5s'")
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_event_submissions_approved_event_id")
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_events_price_sort")
        ops.execute(
            "CREATE INDEX CONCURRENTLY ix_event_submissions_approved_event_id "
            "ON event_submissions (approved_event_id)"
        )
        ops.execute(
            "CREATE INDEX CONCURRENTLY ix_events_price_sort "
            f"ON events ((coalesce(price_min_cents, {_UNPRICED})), id)"
        )


def downgrade() -> None:
    """Drop the indexes. An extension keeps its version, because it cannot go back."""
    ops = _ops()
    with op.get_context().autocommit_block():
        ops.execute("SET lock_timeout = '5s'")
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_events_price_sort")
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_event_submissions_approved_event_id")
