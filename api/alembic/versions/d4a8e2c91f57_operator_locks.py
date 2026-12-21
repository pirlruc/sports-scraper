"""Keep what an operator corrected, whatever a source says later.

Revision ID: d4a8e2c91f57
Revises: c7f1a4e86d29
Create Date: 2026-12-22 09:00:00.000000
"""

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations
from sqlalchemy.dialects.postgresql import ARRAY

revision: str = "d4a8e2c91f57"
down_revision: str | None = "c7f1a4e86d29"


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


def upgrade() -> None:
    """Add the locks. Nothing is locked at first."""
    _ops().add_column(
        "events", sa.Column("locked_fields", ARRAY(sa.Text()), nullable=False, server_default="{}")
    )
    _ops().add_column(
        "race_distances",
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    """Drop the locks. The corrected values stay until the next crawl."""
    _ops().drop_column("race_distances", "is_locked")
    _ops().drop_column("events", "locked_fields")
