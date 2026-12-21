"""Keep the Last-Modified header, for servers that send no ETag.

Revision ID: c7f1a4e86d29
Revises: b5e9f3d72c18
Create Date: 2026-12-21 23:00:00.000000
"""

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations

revision: str = "c7f1a4e86d29"
down_revision: str | None = "b5e9f3d72c18"


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


def upgrade() -> None:
    """Add the column."""
    _ops().add_column(
        "http_cache", sa.Column("last_modified", sa.Text(), nullable=False, server_default="")
    )


def downgrade() -> None:
    """Drop the column."""
    _ops().drop_column("http_cache", "last_modified")
