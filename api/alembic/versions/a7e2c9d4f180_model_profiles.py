"""Store the model of each use, count its calls apart, and keep tidied names and circuits.

Revision ID: a7e2c9d4f180
Revises: d6a2c8e41b97
Create Date: 2026-12-24 02:00:00.000000
"""

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations
from sqlalchemy.dialects.postgresql import ARRAY

revision: str = "a7e2c9d4f180"
down_revision: str | None = "d6a2c8e41b97"


def _ops() -> Operations:
    """Return the typed operations of the running migration."""
    return Operations(op.get_context())


def upgrade() -> None:
    """Add the table of the profiles, and the columns. Every default is a constant."""
    ops = _ops()
    ops.execute("SET LOCAL lock_timeout = '5s'")
    ops.create_table(
        "llm_profiles",
        sa.Column("use", sa.String(20), primary_key=True),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("sealed_key", sa.Text(), nullable=False, server_default=""),
        sa.Column("key_set_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("daily_budget", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.CheckConstraint("use IN ('worker', 'analysis', 'prefill')", name="llm_profiles_use"),
        sa.CheckConstraint(
            "provider IN ('gemini', 'anthropic', 'openai')", name="llm_profiles_provider"
        ),
        sa.CheckConstraint("daily_budget >= 0", name="llm_profiles_daily_budget"),
    )
    ops.add_column(
        "llm_usage",
        sa.Column("analysis_calls", sa.Integer(), nullable=False, server_default="0"),
    )
    for table, column in (
        ("events", sa.Column("display_name", sa.String(300), nullable=False, server_default="")),
        ("events", sa.Column("locality", sa.String(120), nullable=False, server_default="")),
        ("events", sa.Column("circuits", ARRAY(sa.Text()), nullable=False, server_default="{}")),
        (
            "race_distances",
            sa.Column("display_name", sa.String(120), nullable=False, server_default=""),
        ),
    ):
        ops.add_column(table, column)


def downgrade() -> None:
    """Drop them. The calls of the analysis go back to the shared count."""
    ops = _ops()
    ops.execute("SET LOCAL lock_timeout = '5s'")
    ops.drop_column("race_distances", "display_name")
    for column in ("circuits", "locality", "display_name"):
        ops.drop_column("events", column)
    ops.execute("UPDATE llm_usage SET calls = calls + analysis_calls WHERE analysis_calls > 0")
    ops.drop_column("llm_usage", "analysis_calls")
    ops.drop_table("llm_profiles")
