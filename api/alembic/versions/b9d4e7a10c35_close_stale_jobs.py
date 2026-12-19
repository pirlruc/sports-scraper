"""Close jobs of kinds that the worker never ran.

Revision ID: b9d4e7a10c35
Revises: b7c9e4f16a52
Create Date: 2026-12-19 21:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b9d4e7a10c35"
down_revision: str | None = "b7c9e4f16a52"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Close them, or every old press of the button would start a full sync at once."""
    op.execute(
        sa.text(
            "UPDATE sync_jobs SET status = 'error', error = 'this kind was never run', "
            "finished_at = now() WHERE status = 'queued' AND kind IN ('full', 'source')"
        )
    )


def downgrade() -> None:
    """Keep the jobs closed. Nothing would run them."""
