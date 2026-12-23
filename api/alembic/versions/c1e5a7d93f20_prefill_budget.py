"""Count the model calls of the public pre-fill apart from the other calls.

Revision ID: c1e5a7d93f20
Revises: b8d2f4a61c93
Create Date: 2026-12-23 13:00:00.000000
"""

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations

revision: str = "c1e5a7d93f20"
down_revision: str | None = "b8d2f4a61c93"


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


def upgrade() -> None:
    """Add a counter that the public pre-fill alone spends."""
    ops = _ops()
    ops.execute("SET LOCAL lock_timeout = '5s'")
    ops.add_column(
        "llm_usage",
        sa.Column("prefill_calls", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    """Drop the counter."""
    ops = _ops()
    ops.execute("SET LOCAL lock_timeout = '5s'")
    ops.drop_column("llm_usage", "prefill_calls")
