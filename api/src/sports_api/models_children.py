"""Distances, sources, and enrollment windows for an event."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from sports_api.models_base import Base
from sports_api.tidy import shown_name

if TYPE_CHECKING:
    from sports_api.models import Event


class EventSource(Base):
    """A platform URL that contributed fields to an event."""

    __tablename__ = "event_sources"
    __table_args__ = (
        UniqueConstraint("source_id", "external_id"),
        Index("ix_event_sources_event_id", "event_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    source_id: Mapped[str] = mapped_column(String(40))
    source_url: Mapped[str] = mapped_column(Text, default="")
    external_id: Mapped[str] = mapped_column(String(120))
    # What this source said last. Null for a link from before the dates were kept.
    announced_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    announced_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    event: Mapped[Event] = relationship(back_populates="sources")


class RaceDistance(Base):
    """One distance inside an event."""

    __tablename__ = "race_distances"
    __table_args__ = (
        Index("ix_race_distances_event_id", "event_id"),
        Index("race_distances_bucket", "distance_bucket"),
        Index("race_distances_event_name", "event_id", "normalized_name", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(120))
    display_name: Mapped[str] = mapped_column(String(120), default="", server_default="")
    normalized_name: Mapped[str] = mapped_column(String(120), default="")
    sub_discipline: Mapped[str] = mapped_column(String(40), default="")
    results_url: Mapped[str] = mapped_column(Text, default="")
    distance_km: Mapped[float] = mapped_column(Float)
    distance_bucket: Mapped[str] = mapped_column(String(40))
    elevation_gain_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    elevation_loss_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_altitude_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_youth: Mapped[bool] = mapped_column(Boolean, default=False)
    min_age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    surface_type: Mapped[str] = mapped_column(String(40), default="mixed")
    start_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cutoff_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    aid_stations_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gpx_url: Mapped[str] = mapped_column(Text, default="")
    course_map_url: Mapped[str] = mapped_column(Text, default="")
    itra_points: Mapped[int | None] = mapped_column(Integer, nullable=True)
    utmb_index_category: Mapped[str] = mapped_column(String(40), default="")
    max_participants: Mapped[int | None] = mapped_column(Integer, nullable=True)
    spots_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    results_published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # An operator corrected this distance, so a crawl changes neither it nor its phases.
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    event: Mapped[Event] = relationship(back_populates="distances")

    @property
    def title(self) -> str:
        """The name to show. A tidied one counts only while it spells the same name."""
        return shown_name(self.name, self.display_name)


class EnrollmentWindow(Base):
    """A priced registration phase."""

    __tablename__ = "enrollment_windows"
    __table_args__ = (
        Index("enrollment_windows_closes", "closes_at"),
        Index("enrollment_windows_opens", "opens_at"),
        Index("ix_enrollment_windows_event_id", "event_id"),
        Index("ix_enrollment_windows_race_distance_id", "race_distance_id"),
        Index(
            "enrollment_windows_phase",
            "event_id",
            "race_distance_id",
            "phase_name",
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"))
    race_distance_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("race_distances.id", ondelete="CASCADE"),
        nullable=True,
    )
    phase_name: Mapped[str] = mapped_column(String(80))
    opens_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    price_cents: Mapped[int] = mapped_column(Integer)
    federated_price_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    insurance_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event: Mapped[Event] = relationship(back_populates="windows")
