"""What is left of merged events, and the pairs that are not one race."""

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from sports_api.models_base import Base


class EventAlias(Base):
    """The id and slug of a merged event, which still lead to the kept one."""

    __tablename__ = "event_aliases"
    __table_args__ = (Index("ix_event_aliases_event_id", "event_id"),)

    old_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    old_slug: Mapped[str] = mapped_column(String(320), unique=True)
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), index=True
    )


class MergeDismissal(Base):
    """Two events that an operator said are different races. The smaller id comes first."""

    __tablename__ = "merge_dismissals"
    __table_args__ = (
        CheckConstraint("low_id < high_id", name="merge_dismissals_order"),
        Index("ix_merge_dismissals_high_id", "high_id"),
    )

    low_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    high_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True, index=True
    )
