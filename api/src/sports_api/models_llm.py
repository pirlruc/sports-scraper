"""Which model each use asks, and how many calls it made."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from sports_api.models_base import Base


class LlmProfile(Base):
    """The model that an operator chose for one use. Without a row, the environment decides."""

    __tablename__ = "llm_profiles"
    __table_args__ = (
        CheckConstraint("use IN ('worker', 'analysis', 'prefill')", name="llm_profiles_use"),
        CheckConstraint(
            "provider IN ('gemini', 'anthropic', 'openai')", name="llm_profiles_provider"
        ),
        CheckConstraint("daily_budget >= 0", name="llm_profiles_daily_budget"),
    )

    use: Mapped[str] = mapped_column(String(20), primary_key=True)
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(100))
    # Encrypted with SETTINGS_KEY. Empty when the key comes from the environment.
    sealed_key: Mapped[str] = mapped_column(Text, default="", server_default="")
    key_set_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    daily_budget: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LlmUsage(Base):
    """How many model calls were made on one UTC day. Each use has its own count."""

    __tablename__ = "llm_usage"

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    # The calls of the worker.
    calls: Mapped[int] = mapped_column(Integer)
    # The public pre-fill spends this one, so it cannot use up the budget of the operator.
    prefill_calls: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    analysis_calls: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
