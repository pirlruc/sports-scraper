"""Pages that search discovery has examined, and its counts per reason.

Revision ID: c8d1f5a27b63
Revises: b9d4e7a10c35
Create Date: 2026-12-19 22:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c8d1f5a27b63"
down_revision: str | None = "b9d4e7a10c35"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the table of digests and the counts."""
    op.create_table(
        "search_examined",
        sa.Column("url_sha256", sa.String(64), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_search_examined_expires_at", "search_examined", ["expires_at"])
    op.add_column(
        "scrape_runs",
        sa.Column("rejected", postgresql.JSONB(), nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    """Remove both. Discovered races stay."""
    op.drop_column("scrape_runs", "rejected")
    op.drop_table("search_examined")
