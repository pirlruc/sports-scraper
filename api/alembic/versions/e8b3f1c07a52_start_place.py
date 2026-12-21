"""Store where the athletes meet or the race starts.

Revision ID: e8b3f1c07a52
Revises: d4a8e2c91f57
Create Date: 2026-12-22 12:00:00.000000
"""

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations

revision: str = "e8b3f1c07a52"
down_revision: str | None = "d4a8e2c91f57"


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


def upgrade() -> None:
    """Add the place. It is empty until a source, the model, or the operator names it."""
    _ops().add_column(
        "events", sa.Column("start_place", sa.Text(), nullable=False, server_default="")
    )


def downgrade() -> None:
    """Drop the place."""
    _ops().drop_column("events", "start_place")
