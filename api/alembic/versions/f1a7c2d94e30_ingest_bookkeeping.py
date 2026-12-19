"""Ingest bookkeeping: per-URL extraction hash and raw scrape counters.

Revision ID: f1a7c2d94e30
Revises: e5c3a2b18d09
Create Date: 2026-12-19 16:30:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations


def _ops() -> Operations:
    """Return typed Alembic Operations bound to the active migration context."""
    return Operations(op.get_context())


revision: str = "f1a7c2d94e30"
down_revision: str | None = "e5c3a2b18d09"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Move the extraction hash to the URL it describes and add run counters."""
    runner = _ops()
    runner.add_column(
        "http_cache",
        sa.Column("extraction_sha256", sa.String(64), nullable=False, server_default=""),
    )
    for name in ("raw_cards_found", "pages_fetched"):
        runner.add_column(
            "scrape_runs", sa.Column(name, sa.Integer(), nullable=False, server_default="0")
        )
    runner.drop_column("events", "extraction_sha256")


def downgrade() -> None:
    """Restore the per-event hash. Its values are a cache, so they start empty."""
    runner = _ops()
    runner.add_column(
        "events",
        sa.Column("extraction_sha256", sa.String(64), nullable=False, server_default=""),
    )
    for name in ("pages_fetched", "raw_cards_found"):
        runner.drop_column("scrape_runs", name)
    runner.drop_column("http_cache", "extraction_sha256")
