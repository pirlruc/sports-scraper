"""allow the unconfirmed event status

Revision ID: d4b2f1a09c18
Revises: c3a1e8b04d27
Create Date: 2026-12-17 00:50:00.000000
"""

# Alembic operations are provided dynamically. Pylint cannot see them.
# pylint: disable=no-member

from collections.abc import Sequence

from alembic import op

revision: str = "d4b2f1a09c18"  # pylint: disable=invalid-name
down_revision: str | None = "c3a1e8b04d27"  # pylint: disable=invalid-name
branch_labels: str | Sequence[str] | None = None  # pylint: disable=invalid-name
depends_on: str | Sequence[str] | None = None  # pylint: disable=invalid-name

_STATUSES = "status IN ('upcoming', 'cancelled', 'completed', 'unconfirmed')"
_PREVIOUS = "status IN ('upcoming', 'cancelled', 'completed')"


def upgrade() -> None:
    """Allow an event to be marked unconfirmed."""
    op.drop_constraint("events_status", "events", type_="check")
    op.create_check_constraint("events_status", "events", _STATUSES)


def downgrade() -> None:
    """Restore the previous status check."""
    op.execute("UPDATE events SET status = 'upcoming' WHERE status = 'unconfirmed'")
    op.drop_constraint("events_status", "events", type_="check")
    op.create_check_constraint("events_status", "events", _PREVIOUS)
