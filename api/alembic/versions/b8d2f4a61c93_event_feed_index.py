"""Number the old change rows, make feed_seq required, and index the feed.

Revision ID: b8d2f4a61c93
Revises: a3c7e9f1b254
Create Date: 2026-12-23 12:05:00.000000

Runs outside a transaction: the indexes are built concurrently and the backfill commits
every batch. Every step can run again after a failure.
"""

from alembic import op
from alembic.operations import Operations
from sqlalchemy import text

revision: str = "b8d2f4a61c93"
down_revision: str | None = "a3c7e9f1b254"

_BATCH = 1000
_LEGACY_TOP = 2**32 - 1

_NUMBER = text(
    """
WITH batch AS (
    SELECT id, row_number() OVER (ORDER BY detected_at, id) AS n
      FROM event_changes WHERE feed_seq IS NULL ORDER BY detected_at, id LIMIT :batch
)
UPDATE event_changes AS c SET feed_seq = :start + batch.n FROM batch WHERE c.id = batch.id
"""
)


_TOP = text("SELECT coalesce(max(feed_seq), 0) FROM event_changes WHERE feed_seq <= :top")


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


def _backfill(ops: Operations) -> None:
    """Number the rows that have no feed_seq, oldest first, from 1 up to 2^32 - 1."""
    bind = ops.get_bind()
    top = bind.execute(_TOP, {"top": _LEGACY_TOP}).scalar_one()
    while True:
        done = bind.execute(_NUMBER, {"batch": _BATCH, "start": top}).rowcount
        if not done:
            return
        top += done


def upgrade() -> None:
    """Backfill, require the column, and replace the index of the feed."""
    ops = _ops()
    with op.get_context().autocommit_block():
        ops.execute("SET lock_timeout = '5s'")
        _backfill(ops)
        ops.execute(
            "ALTER TABLE event_changes ADD CONSTRAINT event_changes_feed_seq_set "
            "CHECK (feed_seq IS NOT NULL) NOT VALID"
        )
        ops.execute("ALTER TABLE event_changes VALIDATE CONSTRAINT event_changes_feed_seq_set")
        ops.execute("ALTER TABLE event_changes ALTER COLUMN feed_seq SET NOT NULL")
        ops.execute("ALTER TABLE event_changes DROP CONSTRAINT event_changes_feed_seq_set")
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_event_changes_feed_seq")
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_event_changes_detected_id")
        ops.execute(
            "CREATE UNIQUE INDEX CONCURRENTLY ix_event_changes_feed_seq ON event_changes (feed_seq)"
        )
        ops.execute(
            "CREATE INDEX CONCURRENTLY ix_event_changes_detected_id ON event_changes (detected_at, id)"
        )
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_event_changes_detected_event")


def downgrade() -> None:
    """Put the old index back and let feed_seq be empty."""
    ops = _ops()
    with op.get_context().autocommit_block():
        ops.execute("SET lock_timeout = '5s'")
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_event_changes_detected_id")
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_event_changes_feed_seq")
        ops.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_event_changes_detected_event")
        ops.execute(
            "CREATE INDEX CONCURRENTLY ix_event_changes_detected_event "
            "ON event_changes (detected_at, event_id)"
        )
        ops.execute("ALTER TABLE event_changes ALTER COLUMN feed_seq DROP NOT NULL")
