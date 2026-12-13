"""Declarative base shared by the schema modules."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base for the calendar schema."""
