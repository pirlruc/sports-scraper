"""The ledger of search queries, and how many each run used.

Revision ID: d9e2a6b38c74
Revises: c8d1f5a27b63
Create Date: 2026-12-19 23:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d9e2a6b38c74"
down_revision: str | None = "c8d1f5a27b63"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the ledger and the counter."""
    op.create_table(
        "search_queries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("query_text", sa.String(200), nullable=False),
        sa.Column("results_count", sa.Integer(), nullable=True),
        sa.Column("fresh_count", sa.Integer(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )
    op.create_index("ix_search_queries_day", "search_queries", ["day"])
    op.add_column(
        "scrape_runs",
        sa.Column("queries_used", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    """Remove both. The budget of the day starts again."""
    op.drop_column("scrape_runs", "queries_used")
    op.drop_table("search_queries")
