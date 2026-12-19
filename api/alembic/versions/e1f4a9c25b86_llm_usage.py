"""Daily model calls, and approved races that were wrongly unconfirmed.

Revision ID: e1f4a9c25b86
Revises: d9e2a6b38c74
Create Date: 2026-12-19 23:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e1f4a9c25b86"
down_revision: str | None = "d9e2a6b38c74"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_RESTORE = sa.text(
    "UPDATE events SET status = 'upcoming', updated_at = now() "
    "WHERE status = 'unconfirmed' "
    "AND id IN (SELECT approved_event_id FROM event_submissions WHERE status = 'approved') "
    "AND NOT EXISTS (SELECT 1 FROM event_sources s WHERE s.event_id = events.id)"
)


def upgrade() -> None:
    """Add the counter. A race an operator approved has no source to fall silent."""
    op.create_table(
        "llm_usage",
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("calls", sa.Integer(), nullable=False),
    )
    op.execute(_RESTORE)


def downgrade() -> None:
    """Remove the counter. The budget of the day starts again."""
    op.drop_table("llm_usage")
