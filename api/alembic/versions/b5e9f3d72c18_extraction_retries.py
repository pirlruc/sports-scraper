"""How often the model failed on a document, and when to try again.

Revision ID: b5e9f3d72c18
Revises: a4d8e2c61b07
Create Date: 2026-12-21 22:00:00.000000
"""

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations

revision: str = "b5e9f3d72c18"
down_revision: str | None = "a4d8e2c61b07"


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


def upgrade() -> None:
    """Add both columns."""
    _ops().add_column(
        "http_cache",
        sa.Column("extraction_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    _ops().add_column(
        "http_cache", sa.Column("extraction_retry_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    """Drop both columns. The older code only knows the plain mark."""
    _ops().execute(
        "UPDATE http_cache SET extraction_sha256 = 'retry' WHERE extraction_sha256 LIKE 'retry:%'"
    )
    _ops().drop_column("http_cache", "extraction_retry_at")
    _ops().drop_column("http_cache", "extraction_attempts")
