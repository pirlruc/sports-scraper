"""Addresses of merged events, and pairs that an operator told apart.

Revision ID: a4d8e2c61b07
Revises: f2a7c5d81e94
Create Date: 2026-12-21 20:00:00.000000
"""

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations
from sqlalchemy.dialects import postgresql

revision: str = "a4d8e2c61b07"
down_revision: str | None = "f2a7c5d81e94"


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


_CHANGE_TYPES = (
    "change_type IN ('date_changed', 'status_changed', 'regulamento_added', 'guia_added', "
    "'gpx_added', 'results_published', 'price_tier_updated', 'news_posted'"
)


def upgrade() -> None:
    """Add both tables, and let the change feed report a merge."""
    _ops().drop_constraint("event_changes_type", "event_changes", type_="check")
    _ops().create_check_constraint(
        "event_changes_type", "event_changes", f"{_CHANGE_TYPES}, 'merged')"
    )
    _ops().create_table(
        "event_aliases",
        sa.Column("old_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("old_slug", sa.String(320), nullable=False, unique=True),
        sa.Column(
            "event_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("events.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
    )
    _ops().create_table(
        "merge_dismissals",
        sa.Column(
            "low_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("events.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "high_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("events.id", ondelete="CASCADE"),
            primary_key=True,
            index=True,
        ),
        sa.CheckConstraint("low_id < high_id", name="merge_dismissals_order"),
    )


def downgrade() -> None:
    """Drop both tables, and the merges in the change feed."""
    _ops().execute("DELETE FROM event_changes WHERE change_type = 'merged'")
    _ops().drop_constraint("event_changes_type", "event_changes", type_="check")
    _ops().create_check_constraint("event_changes_type", "event_changes", f"{_CHANGE_TYPES})")
    _ops().drop_table("merge_dismissals")
    _ops().drop_table("event_aliases")
