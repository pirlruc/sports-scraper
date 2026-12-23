"""Stamp the change feed and updated_at at commit, under one advisory lock.

Revision ID: a3c7e9f1b254
Revises: e8b3f1c07a52
Create Date: 2026-12-23 12:00:00.000000

The application stamps a row before its transaction commits, so a transaction that
starts first and commits last carries an older stamp than rows a reader has passed.
A deferred constraint trigger takes the advisory lock 814002 at commit and stamps the
row under it. The lock lasts until the commit is visible, so stamp order is visibility
order. The key is `LOCK_KEYS["event_feed"]` in `sports_api.schedule`.
"""

from alembic import op
from alembic.operations import Operations

revision: str = "a3c7e9f1b254"
down_revision: str | None = "e8b3f1c07a52"

# 814002 is LOCK_KEYS["event_feed"]; a test compares the two. A migration is frozen, so it
# does not import the registry.
_STAMP_CHANGE = """
CREATE FUNCTION event_feed_stamp_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(814002);
    UPDATE event_changes
       SET feed_seq = nextval('event_feed_seq'), detected_at = clock_timestamp()
     WHERE id = NEW.id;
    RETURN NULL;
END
$$
"""

_STAMP_EVENT = """
CREATE FUNCTION event_feed_stamp_event() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_advisory_xact_lock(814002);
    UPDATE events SET updated_at = clock_timestamp() WHERE id = NEW.id;
    RETURN NULL;
END
$$
"""

_TRIGGERS = (
    "CREATE CONSTRAINT TRIGGER event_feed_stamp AFTER INSERT ON event_changes "
    "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (pg_trigger_depth() = 0) "
    "EXECUTE FUNCTION event_feed_stamp_change()",
    "CREATE CONSTRAINT TRIGGER event_feed_stamp_insert AFTER INSERT ON events "
    "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (pg_trigger_depth() = 0) "
    "EXECUTE FUNCTION event_feed_stamp_event()",
    "CREATE CONSTRAINT TRIGGER event_feed_stamp_update AFTER UPDATE OF updated_at ON events "
    "DEFERRABLE INITIALLY DEFERRED FOR EACH ROW "
    "WHEN (OLD.updated_at IS DISTINCT FROM NEW.updated_at AND pg_trigger_depth() = 0) "
    "EXECUTE FUNCTION event_feed_stamp_event()",
)


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


def upgrade() -> None:
    """Add the sequence, a nullable feed_seq, and the stamping triggers.

    Old rows keep a NULL feed_seq until the next migration numbers them. A new row gets a
    provisional number from the default, and the trigger replaces it at commit.
    """
    ops = _ops()
    ops.execute("SET LOCAL lock_timeout = '5s'")
    ops.execute("CREATE SEQUENCE event_feed_seq START WITH 4294967296")
    ops.execute("ALTER TABLE event_changes ADD COLUMN feed_seq bigint")
    ops.execute(
        "ALTER TABLE event_changes ALTER COLUMN feed_seq SET DEFAULT nextval('event_feed_seq')"
    )
    ops.execute(_STAMP_CHANGE)
    ops.execute(_STAMP_EVENT)
    for statement in _TRIGGERS:
        ops.execute(statement)


def downgrade() -> None:
    """Drop the triggers, the functions, the column, and the sequence."""
    ops = _ops()
    ops.execute("SET LOCAL lock_timeout = '5s'")
    ops.execute("DROP TRIGGER event_feed_stamp_update ON events")
    ops.execute("DROP TRIGGER event_feed_stamp_insert ON events")
    ops.execute("DROP TRIGGER event_feed_stamp ON event_changes")
    ops.execute("DROP FUNCTION event_feed_stamp_event()")
    ops.execute("DROP FUNCTION event_feed_stamp_change()")
    ops.execute("ALTER TABLE event_changes DROP COLUMN feed_seq")
    ops.execute("DROP SEQUENCE event_feed_seq")
