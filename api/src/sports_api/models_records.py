"""Result, watchlist, and scrape tables."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column

from sports_api.models_base import Base


class RaceResult(Base):
    """One athlete row from a timing provider."""

    __tablename__ = "race_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    race_distance_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("race_distances.id", ondelete="CASCADE")
    )
    bib_number: Mapped[str] = mapped_column(String(20), default="")
    athlete_name: Mapped[str] = mapped_column(String(200))
    normalized_athlete_name: Mapped[str] = mapped_column(String(200))
    team_name: Mapped[str] = mapped_column(String(200), default="")
    normalized_team_name: Mapped[str] = mapped_column(String(200), default="")
    gender: Mapped[str] = mapped_column(String(20), default="")
    age_category: Mapped[str] = mapped_column(String(40), default="")
    overall_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    category_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    finish_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chip_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pace_sec_per_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="finished")
    source_result_url: Mapped[str] = mapped_column(Text, default="")


class HistoricalEventStats(Base):
    """Aggregates recomputed from result rows."""

    __tablename__ = "historical_event_stats"
    __table_args__ = (UniqueConstraint("event_id", "race_distance_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    race_distance_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("race_distances.id", ondelete="CASCADE"),
    )
    finisher_count: Mapped[int] = mapped_column(Integer, default=0)
    dnf_rate_pct: Mapped[float] = mapped_column(Float, default=0)
    winning_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    median_time_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)


class TrackedEntity(Base):
    """A person or club on the operator watchlist."""

    __tablename__ = "tracked_entities"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type: Mapped[str] = mapped_column(String(20))
    display_name: Mapped[str] = mapped_column(String(200))
    aliases: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ResultLink(Base):
    """A watchlist match or a suggestion that was not auto-linked."""

    __tablename__ = "result_links"
    __table_args__ = (UniqueConstraint("tracked_entity_id", "race_result_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tracked_entity_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tracked_entities.id", ondelete="CASCADE"),
    )
    race_result_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("race_results.id", ondelete="CASCADE")
    )
    score: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))
