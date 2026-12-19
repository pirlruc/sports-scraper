"""What each source says about the date, and races cancelled by a script.

Revision ID: f2a7c5d81e94
Revises: e1f4a9c25b86
Create Date: 2026-12-19 22:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f2a7c5d81e94"
down_revision: str | None = "e1f4a9c25b86"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# A race that is really cancelled says so again in the next crawl.
_RESTORE = sa.text(
    "UPDATE events SET status = 'upcoming', updated_at = now() "
    "WHERE status = 'cancelled' AND start_date >= current_date"
)


def upgrade() -> None:
    """Add the dates, and give races another chance that a page script cancelled."""
    op.add_column("event_sources", sa.Column("announced_start", sa.Date(), nullable=True))
    op.add_column("event_sources", sa.Column("announced_end", sa.Date(), nullable=True))
    op.execute(_RESTORE)


def downgrade() -> None:
    """Drop the dates."""
    op.drop_column("event_sources", "announced_end")
    op.drop_column("event_sources", "announced_start")
