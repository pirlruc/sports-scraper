"""schema v2 columns, checks, and indexes

Revision ID: c3a1e8b04d27
Revises: a81df120bf8a
Create Date: 2026-12-16 23:55:00.000000
"""

# Alembic operations are provided dynamically. Pylint cannot see them.
# pylint: disable=no-member

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3a1e8b04d27"  # pylint: disable=invalid-name
down_revision: str | None = "a81df120bf8a"  # pylint: disable=invalid-name
branch_labels: str | Sequence[str] | None = None  # pylint: disable=invalid-name
depends_on: str | Sequence[str] | None = None  # pylint: disable=invalid-name


def upgrade() -> None:
    """Add the v2 columns, map old codes, then add checks and indexes."""
    _add_columns()
    _map_codes()
    _add_checks()
    _add_indexes()


def downgrade() -> None:
    """Drop the v2 indexes and columns and restore the previous codes."""
    _drop_indexes()
    _drop_checks()
    _unmap_codes()
    _drop_columns()


def _add_columns() -> None:
    """Columns the v2 readers expect. Defaults keep existing rows valid."""
    op.add_column(
        "events",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column(
        "events",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column("events", sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "events", sa.Column("series_key", sa.String(length=300), server_default="", nullable=False)
    )
    op.add_column("events", sa.Column("start_time", sa.Time(), nullable=True))
    op.add_column("events", sa.Column("price_min_cents", sa.Integer(), nullable=True))
    op.add_column("events", sa.Column("price_max_cents", sa.Integer(), nullable=True))
    op.add_column(
        "events",
        sa.Column("is_youth", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "events", sa.Column("source_count", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column(
        "race_distances",
        sa.Column("normalized_name", sa.String(length=120), server_default="", nullable=False),
    )
    op.add_column(
        "race_distances",
        sa.Column("sub_discipline", sa.String(length=40), server_default="", nullable=False),
    )
    op.add_column(
        "race_distances", sa.Column("results_url", sa.Text(), server_default="", nullable=False)
    )
    op.add_column("sync_jobs", sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("sync_jobs", sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("sync_jobs", sa.Column("error", sa.Text(), server_default="", nullable=False))
    op.add_column(
        "scrape_runs", sa.Column("events_seen", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column(
        "scrape_runs", sa.Column("events_new", sa.Integer(), server_default="0", nullable=False)
    )


def _map_codes() -> None:
    """Rename codes that are not safe in a URL, and the old modality names."""
    op.execute("UPDATE events SET event_type = 'road' WHERE event_type = 'road_running'")
    op.execute("UPDATE events SET event_type = 'trail' WHERE event_type = 'trail_running'")
    op.execute(
        "UPDATE race_distances SET distance_bucket = 'under_10k' WHERE distance_bucket = '<10k'"
    )
    op.execute(
        "UPDATE race_distances SET normalized_name = lower(trim(name)) WHERE normalized_name = ''",
    )
    op.execute(
        "UPDATE race_distances AS target SET normalized_name = normalized_name || '-' "
        "|| left(id::text, 8) "
        "WHERE id IN (SELECT id FROM (SELECT id, row_number() OVER "
        "(PARTITION BY event_id, normalized_name ORDER BY id) AS n "
        "FROM race_distances) ranked WHERE n > 1)",
    )


def _add_checks() -> None:
    """Enumerations and a non-negative price."""
    op.create_check_constraint(
        "events_event_type",
        "events",
        "event_type IN ('road', 'trail', 'walk', 'cross_country', 'track', 'ocr')",
    )
    op.create_check_constraint(
        "events_region",
        "events",
        "region IN ('mainland', 'madeira', 'azores')",
    )
    op.create_check_constraint(
        "events_status",
        "events",
        "status IN ('upcoming', 'cancelled', 'completed')",
    )
    op.create_check_constraint(
        "enrollment_windows_price",
        "enrollment_windows",
        "price_cents >= 0",
    )
    op.create_check_constraint(
        "result_links_kind",
        "result_links",
        "kind IN ('link', 'suggestion')",
    )


def _add_indexes() -> None:
    """Foreign keys, list filters, and the natural keys used by upsert."""
    for table, column in (
        ("event_sources", "event_id"),
        ("race_distances", "event_id"),
        ("enrollment_windows", "event_id"),
        ("enrollment_windows", "race_distance_id"),
        ("historical_event_stats", "event_id"),
        ("historical_event_stats", "race_distance_id"),
        ("race_results", "event_id"),
        ("race_results", "race_distance_id"),
        ("result_links", "race_result_id"),
        ("scrape_run_errors", "scrape_run_id"),
    ):
        op.create_index(f"ix_{table}_{column}", table, [column])
    op.create_index("events_start_date_id", "events", ["start_date", "id"])
    op.create_index("events_district", "events", ["district"])
    op.create_index("events_region", "events", ["region"])
    op.create_index("race_distances_bucket", "race_distances", ["distance_bucket"])
    op.create_index("enrollment_windows_opens", "enrollment_windows", ["opens_at"])
    op.create_index("enrollment_windows_closes", "enrollment_windows", ["closes_at"])
    op.create_index("sync_jobs_status_kind", "sync_jobs", ["status", "kind"])
    op.create_index(
        "race_distances_event_name",
        "race_distances",
        ["event_id", "normalized_name"],
        unique=True,
    )
    op.execute(
        "CREATE UNIQUE INDEX enrollment_windows_phase ON enrollment_windows "
        "(event_id, race_distance_id, phase_name) NULLS NOT DISTINCT",
    )
    op.execute(
        "CREATE UNIQUE INDEX race_results_natural ON race_results "
        "(race_distance_id, bib_number, normalized_athlete_name)",
    )
    op.execute(
        "CREATE INDEX events_normalized_name_trgm ON events "
        "USING gin (normalized_name gin_trgm_ops)",
    )
    op.execute(
        "CREATE INDEX race_results_athlete_trgm ON race_results "
        "USING gin (normalized_athlete_name gin_trgm_ops)",
    )
    op.execute(
        "CREATE INDEX race_results_team_trgm ON race_results "
        "USING gin (normalized_team_name gin_trgm_ops)",
    )


def _drop_indexes() -> None:
    """Reverse _add_indexes."""
    for name in (
        "race_results_team_trgm",
        "race_results_athlete_trgm",
        "events_normalized_name_trgm",
        "race_results_natural",
        "enrollment_windows_phase",
    ):
        op.execute(f"DROP INDEX IF EXISTS {name}")
    for name in (
        "race_distances_event_name",
        "sync_jobs_status_kind",
        "enrollment_windows_closes",
        "enrollment_windows_opens",
        "race_distances_bucket",
        "events_region",
        "events_district",
        "events_start_date_id",
    ):
        op.drop_index(name)
    for table, column in (
        ("scrape_run_errors", "scrape_run_id"),
        ("result_links", "race_result_id"),
        ("race_results", "race_distance_id"),
        ("race_results", "event_id"),
        ("historical_event_stats", "race_distance_id"),
        ("historical_event_stats", "event_id"),
        ("enrollment_windows", "race_distance_id"),
        ("enrollment_windows", "event_id"),
        ("race_distances", "event_id"),
        ("event_sources", "event_id"),
    ):
        op.drop_index(f"ix_{table}_{column}")


def _drop_checks() -> None:
    """Reverse _add_checks."""
    for name, table in (
        ("result_links_kind", "result_links"),
        ("enrollment_windows_price", "enrollment_windows"),
        ("events_status", "events"),
        ("events_region", "events"),
        ("events_event_type", "events"),
    ):
        op.drop_constraint(name, table, type_="check")


def _unmap_codes() -> None:
    """Restore the codes the previous revision stored."""
    op.execute("UPDATE events SET event_type = 'road_running' WHERE event_type = 'road'")
    op.execute("UPDATE events SET event_type = 'trail_running' WHERE event_type = 'trail'")
    op.execute(
        "UPDATE race_distances SET distance_bucket = '<10k' WHERE distance_bucket = 'under_10k'"
    )


def _drop_columns() -> None:
    """Reverse _add_columns."""
    for table, column in (
        ("scrape_runs", "events_new"),
        ("scrape_runs", "events_seen"),
        ("sync_jobs", "error"),
        ("sync_jobs", "finished_at"),
        ("sync_jobs", "started_at"),
        ("race_distances", "results_url"),
        ("race_distances", "sub_discipline"),
        ("race_distances", "normalized_name"),
        ("events", "source_count"),
        ("events", "is_youth"),
        ("events", "price_max_cents"),
        ("events", "price_min_cents"),
        ("events", "start_time"),
        ("events", "series_key"),
        ("events", "last_seen_at"),
        ("events", "updated_at"),
        ("events", "created_at"),
    ):
        op.drop_column(table, column)
