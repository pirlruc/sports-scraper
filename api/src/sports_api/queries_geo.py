"""Geographic distance calculations and Haversine SQL expressions."""

import math

from sqlalchemy import func
from sqlalchemy.sql.elements import ColumnElement

from sports_api.models import Event


def km_between(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the spherical distance in kilometres between two coordinates.

    Args:
        lat1: Start latitude.
        lon1: Start longitude.
        lat2: End latitude.
        lon2: End longitude.

    Returns:
        Distance in kilometres.
    """
    rlat1, rlon1, rlat2, rlon2 = (math.radians(value) for value in (lat1, lon1, lat2, lon2))
    inner = math.cos(rlat1) * math.cos(rlat2) * math.cos(rlon2 - rlon1)
    inner += math.sin(rlat1) * math.sin(rlat2)
    clamped = min(1.0, max(-1.0, inner))
    return 6371 * math.acos(clamped)


def haversine_expr(lat: float, lon: float) -> ColumnElement[float]:
    """Return a SQLAlchemy Haversine distance expression in kilometres.

    Args:
        lat: Origin latitude.
        lon: Origin longitude.

    Returns:
        SQL expression yielding distance in kilometres.
    """
    lat1 = func.radians(lat)
    lon1 = func.radians(lon)
    lat2 = func.radians(Event.latitude)
    lon2 = func.radians(Event.longitude)
    inner = func.cos(lat1) * func.cos(lat2) * func.cos(lon2 - lon1)
    inner += func.sin(lat1) * func.sin(lat2)
    clamped = func.least(1.0, func.greatest(-1.0, inner))
    return 6371 * func.acos(clamped)
