"""Wave 4 zero-PII catalog schema v1.

Revision ID: e5c3a2b18d09
Revises: d4b2f1a09c18
Create Date: 2026-12-18 16:50:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from alembic.operations import Operations


def _ops() -> Operations:
    """Return typed Alembic Operations bound to the active migration context."""
    return Operations(op.get_context())


revision: str = "e5c3a2b18d09"
down_revision: str | None = "d4b2f1a09c18"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COORDS_PRECISION_CHECK = "coords_precision IN ('exact', 'municipality', 'none')"
_EVENT_CHANGE_TYPE_CHECK = (
    "change_type IN ("
    "'date_changed', 'status_changed', 'regulamento_added', 'guia_added', "
    "'gpx_added', 'results_published', 'price_tier_updated', 'news_posted'"
    ")"
)
_SUBMISSION_STATUS_CHECK = "status IN ('pending', 'approved', 'rejected')"


def upgrade() -> None:
    """Drop results/tracked PII tables and add Wave 4 catalog tables, columns, and indexes."""
    _drop_legacy_tables_and_columns()
    _add_wave4_columns()
    _create_wave4_tables()
    _add_wave4_indexes()


def downgrade() -> None:
    """Reverse Wave 4 changes and restore previous tables and columns."""
    _drop_wave4_indexes()
    _drop_wave4_tables()
    _drop_wave4_columns()
    _restore_legacy_tables_and_columns()


_LEGACY_FK_INDEXES: tuple[tuple[str, str], ...] = (
    ("result_links", "race_result_id"),
    ("race_results", "race_distance_id"),
    ("race_results", "event_id"),
    ("historical_event_stats", "race_distance_id"),
    ("historical_event_stats", "event_id"),
)


def _drop_legacy_tables_and_columns() -> None:
    """Remove results, stats, and watchlist tables plus unused Event columns."""
    for name in (
        "race_results_team_trgm",
        "race_results_athlete_trgm",
        "race_results_natural",
    ):
        _ops().execute(f"DROP INDEX IF EXISTS {name}")
    for table, column in _LEGACY_FK_INDEXES:
        _ops().drop_index(f"ix_{table}_{column}", table_name=table)
    _ops().drop_constraint("result_links_kind", "result_links", type_="check")
    _ops().drop_table("result_links")
    _ops().drop_table("race_results")
    _ops().drop_table("historical_event_stats")
    _ops().drop_table("tracked_entities")

    _ops().drop_column("events", "results_stable_at")
    _ops().drop_column("events", "results_checksum")
    _ops().drop_column("events", "poster_image_url")


def _add_wave4_columns() -> None:
    """Add Wave 4 columns on events, race_distances, and enrollment_windows."""
    _ops().add_column(
        "events", sa.Column("guia_do_atleta_url", sa.Text(), server_default="", nullable=False)
    )
    _ops().add_column("events", sa.Column("news_url", sa.Text(), server_default="", nullable=False))
    _ops().add_column(
        "events", sa.Column("results_published_at", sa.DateTime(timezone=True), nullable=True)
    )
    _ops().add_column(
        "events",
        sa.Column("coords_precision", sa.String(length=20), server_default="none", nullable=False),
    )
    _ops().create_check_constraint("events_coords_precision", "events", _COORDS_PRECISION_CHECK)
    _ops().add_column(
        "events",
        sa.Column("extracted_by_model", sa.String(length=120), server_default="", nullable=False),
    )
    _ops().add_column(
        "events",
        sa.Column("extraction_sha256", sa.String(length=64), server_default="", nullable=False),
    )

    _ops().add_column(
        "race_distances",
        sa.Column("results_published_at", sa.DateTime(timezone=True), nullable=True),
    )
    _ops().add_column(
        "race_distances",
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )

    _ops().add_column(
        "enrollment_windows",
        sa.Column("federated_price_cents", sa.Integer(), nullable=True),
    )
    _ops().add_column(
        "enrollment_windows",
        sa.Column("insurance_cents", sa.Integer(), nullable=True),
    )
    _ops().create_check_constraint(
        "enrollment_windows_federated_price",
        "enrollment_windows",
        "federated_price_cents IS NULL OR federated_price_cents >= 0",
    )
    _ops().create_check_constraint(
        "enrollment_windows_insurance",
        "enrollment_windows",
        "insurance_cents IS NULL OR insurance_cents >= 0",
    )


def _create_wave4_tables() -> None:
    """Create event_changes and event_submissions tables."""
    _ops().create_table(
        "event_changes",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("event_id", sa.UUID(), nullable=False),
        sa.Column("change_type", sa.String(length=40), nullable=False),
        sa.Column("old_value", sa.Text(), server_default="", nullable=False),
        sa.Column("new_value", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "detected_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(_EVENT_CHANGE_TYPE_CHECK, name="event_changes_type"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    _ops().create_index(
        "ix_event_changes_detected_event", "event_changes", ["detected_at", "event_id"]
    )
    _ops().create_index("ix_event_changes_event_id", "event_changes", ["event_id"])

    _ops().create_table(
        "event_submissions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("sub_discipline", sa.String(length=40), server_default="", nullable=False),
        sa.Column("region", sa.String(length=20), nullable=False),
        sa.Column("district", sa.String(length=80), server_default="", nullable=False),
        sa.Column("municipality", sa.String(length=120), server_default="", nullable=False),
        sa.Column("official_url", sa.Text(), server_default="", nullable=False),
        sa.Column("registration_url", sa.Text(), server_default="", nullable=False),
        sa.Column("regulamento_url", sa.Text(), server_default="", nullable=False),
        sa.Column("guia_do_atleta_url", sa.Text(), server_default="", nullable=False),
        sa.Column("organizer_name", sa.String(length=200), server_default="", nullable=False),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(length=20), server_default="pending", nullable=False),
        sa.Column("review_note", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_event_id", sa.UUID(), nullable=True),
        sa.CheckConstraint(_SUBMISSION_STATUS_CHECK, name="event_submissions_status"),
        sa.ForeignKeyConstraint(["approved_event_id"], ["events.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    _ops().create_index(
        "ix_event_submissions_status_created", "event_submissions", ["status", "created_at"]
    )


def _add_wave4_indexes() -> None:
    """Add missing B-tree indexes for catalog queries and ops tables."""
    for name, table, cols in (
        ("ix_events_series_key", "events", ["series_key"]),
        ("ix_events_event_type", "events", ["event_type"]),
        ("ix_events_status", "events", ["status"]),
        ("ix_events_is_youth", "events", ["is_youth"]),
        ("ix_events_price_min_cents", "events", ["price_min_cents"]),
        ("ix_events_municipality", "events", ["municipality"]),
        ("ix_events_normalized_name_id", "events", ["normalized_name", "id"]),
        ("ix_events_updated_at", "events", ["updated_at"]),
        (
            "ix_scrape_runs_source_status_started",
            "scrape_runs",
            ["source_id", "status", "started_at"],
        ),
        ("ix_sync_jobs_created_at", "sync_jobs", ["created_at"]),
    ):
        _ops().create_index(name, table, cols)


def _drop_wave4_indexes() -> None:
    """Drop B-tree indexes added in _add_wave4_indexes."""
    for name, table in (
        ("ix_sync_jobs_created_at", "sync_jobs"),
        ("ix_scrape_runs_source_status_started", "scrape_runs"),
        ("ix_events_updated_at", "events"),
        ("ix_events_normalized_name_id", "events"),
        ("ix_events_municipality", "events"),
        ("ix_events_price_min_cents", "events"),
        ("ix_events_is_youth", "events"),
        ("ix_events_status", "events"),
        ("ix_events_event_type", "events"),
        ("ix_events_series_key", "events"),
    ):
        _ops().drop_index(name, table_name=table)


def _drop_wave4_tables() -> None:
    """Drop event_submissions and event_changes."""
    _ops().drop_index("ix_event_submissions_status_created", table_name="event_submissions")
    _ops().drop_table("event_submissions")
    _ops().drop_index("ix_event_changes_event_id", table_name="event_changes")
    _ops().drop_index("ix_event_changes_detected_event", table_name="event_changes")
    _ops().drop_table("event_changes")


def _drop_wave4_columns() -> None:
    """Drop Wave 4 columns and checks."""
    _ops().drop_constraint("enrollment_windows_insurance", "enrollment_windows", type_="check")
    _ops().drop_constraint(
        "enrollment_windows_federated_price", "enrollment_windows", type_="check"
    )
    _ops().drop_column("enrollment_windows", "insurance_cents")
    _ops().drop_column("enrollment_windows", "federated_price_cents")

    _ops().drop_column("race_distances", "is_active")
    _ops().drop_column("race_distances", "results_published_at")

    _ops().drop_constraint("events_coords_precision", "events", type_="check")
    _ops().drop_column("events", "extraction_sha256")
    _ops().drop_column("events", "extracted_by_model")
    _ops().drop_column("events", "coords_precision")
    _ops().drop_column("events", "results_published_at")
    _ops().drop_column("events", "news_url")
    _ops().drop_column("events", "guia_do_atleta_url")


def _restore_legacy_tables_and_columns() -> None:
    """Recreate legacy results/tracked tables and Event columns for downgrade."""
    runner = _ops()
    runner.add_column(
        "events", sa.Column("poster_image_url", sa.Text(), server_default="", nullable=False)
    )
    runner.add_column(
        "events",
        sa.Column("results_checksum", sa.String(length=64), server_default="", nullable=False),
    )
    runner.add_column(
        "events", sa.Column("results_stable_at", sa.DateTime(timezone=True), nullable=True)
    )

    runner.create_table(
        "tracked_entities",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("entity_type", sa.String(length=20), nullable=False),
        sa.Column("display_name", sa.String(length=200), nullable=False),
        sa.Column("aliases", sa.ARRAY(sa.Text()), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    runner.create_table(
        "historical_event_stats",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("event_id", sa.UUID(), nullable=False),
        sa.Column("race_distance_id", sa.UUID(), nullable=False),
        sa.Column("finisher_count", sa.Integer(), nullable=False),
        sa.Column("dnf_rate_pct", sa.Float(), nullable=False),
        sa.Column("winning_time_seconds", sa.Integer(), nullable=True),
        sa.Column("median_time_seconds", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["race_distance_id"], ["race_distances.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    runner.create_table(
        "race_results",
        *[
            sa.Column(col, typ, nullable=nullable)
            for col, typ, nullable in (
                ("id", sa.UUID(), False),
                ("event_id", sa.UUID(), False),
                ("race_distance_id", sa.UUID(), False),
                ("bib_number", sa.String(length=40), False),
                ("athlete_name", sa.String(length=200), False),
                ("normalized_athlete_name", sa.String(length=200), False),
                ("team_name", sa.String(length=200), False),
                ("normalized_team_name", sa.String(length=200), False),
                ("gender", sa.String(length=20), False),
                ("age_category", sa.String(length=40), False),
                ("overall_rank", sa.Integer(), True),
                ("gender_rank", sa.Integer(), True),
                ("category_rank", sa.Integer(), True),
                ("finish_time_seconds", sa.Integer(), True),
                ("chip_time_seconds", sa.Integer(), True),
                ("pace_sec_per_km", sa.Integer(), True),
                ("status", sa.String(length=20), False),
                ("source_result_url", sa.Text(), False),
            )
        ],
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["race_distance_id"], ["race_distances.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    runner.create_table(
        "result_links",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tracked_entity_id", sa.UUID(), nullable=False),
        sa.Column("race_result_id", sa.UUID(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.CheckConstraint("kind IN ('link', 'suggestion')", name="result_links_kind"),
        sa.ForeignKeyConstraint(["race_result_id"], ["race_results.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tracked_entity_id"], ["tracked_entities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tracked_entity_id", "race_result_id"),
    )
    for table, column in reversed(_LEGACY_FK_INDEXES):
        runner.create_index(f"ix_{table}_{column}", table, [column])
    for ddl in (
        "CREATE UNIQUE INDEX race_results_natural ON race_results "
        "(race_distance_id, bib_number, normalized_athlete_name)",
        "CREATE INDEX race_results_athlete_trgm ON race_results "
        "USING gin (normalized_athlete_name gin_trgm_ops)",
        "CREATE INDEX race_results_team_trgm ON race_results "
        "USING gin (normalized_team_name gin_trgm_ops)",
    ):
        runner.execute(ddl)
