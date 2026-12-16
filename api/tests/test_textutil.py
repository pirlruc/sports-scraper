"""Property tests for names, money, buckets, and enrollment status."""

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from sports_api.textutil import (
    EVENT_TYPES,
    cents_to_eur,
    derive_enrollment_status,
    distance_bucket,
    is_modality,
    normalize_name,
    pace_sec_per_km,
    parse_clock,
    slug_for,
)


@given(st.text(max_size=40))
@settings(derandomize=True, max_examples=30)
def test_normalize_is_stable(value: str) -> None:
    """Test normalize is stable."""
    folded = normalize_name(value)
    assert folded == normalize_name(folded)
    assert "  " not in folded


def test_normalize_strips_accents() -> None:
    """Test normalize strips accents."""
    assert normalize_name("  São   João ") == "sao joao"


def test_slug_and_money() -> None:
    """Test slug and money."""
    assert slug_for("São João", 2026, "Sintra") == "sao-joao-2026-sintra"
    assert cents_to_eur(2500) == "25.00"
    assert cents_to_eur(1) == "0.01"


@pytest.mark.parametrize(
    ("discipline", "km", "bucket"),
    [
        ("vertical_km", 1, "vertical_km"),
        ("trail", 19, "short_trail"),
        ("ultra_trail", 30, "long_trail"),
        ("skyrunning", 50, "ultra_trail"),
        ("trail", 120, "100k_plus"),
        ("road", 4.5, "5k"),
        ("road", 5.5, "5k"),
        ("road", 4.49, "under_10k"),
        ("road", 8, "under_10k"),
        ("road", 9.5, "10k"),
        ("road", 10.5, "10k"),
        ("road", 12, "other_road"),
        ("road", 14.5, "15k"),
        ("road", 15.5, "15k"),
        ("road", 21, "half_marathon"),
        ("road", 21.3, "half_marathon"),
        ("road", 21.4, "other_road"),
        ("road", 42, "marathon"),
        ("road", 42.4, "marathon"),
        ("road", 43, "other_road"),
        ("walk", 10, "walk"),
    ],
)
def test_buckets(discipline: str, km: float, bucket: str) -> None:
    """Test buckets."""
    assert distance_bucket(discipline, km) == bucket


_ROAD_CODES = frozenset(
    {"5k", "under_10k", "10k", "15k", "half_marathon", "marathon", "other_road"}
)


@given(st.sampled_from(sorted(EVENT_TYPES)))
@settings(derandomize=True, max_examples=6)
def test_known_modalities(value: str) -> None:
    """Each stored event type is a modality. Youth stays a separate flag."""
    assert is_modality(value)


@given(st.text(max_size=12).filter(lambda item: item not in EVENT_TYPES))
@settings(derandomize=True, max_examples=20)
def test_unknown_text_is_not_a_modality(value: str) -> None:
    """A code outside the six modalities is rejected."""
    assert not is_modality(value)


@given(st.floats(min_value=0, max_value=300, allow_nan=False, allow_infinity=False))
@settings(derandomize=True, max_examples=40)
def test_road_and_walk_buckets_stay_in_their_sets(km: float) -> None:
    """Every finite distance maps to a published road code, and a walk stays a walk."""
    assert distance_bucket("road", km) in _ROAD_CODES
    assert distance_bucket("walk", km) == "walk"


def test_clock_and_pace() -> None:
    """Test clock and pace."""
    assert parse_clock("1:02:03") == 3723
    assert parse_clock("02:03") == 123
    with pytest.raises(ValueError):
        parse_clock("nope")
    assert pace_sec_per_km(3600, 10) == 360
    assert pace_sec_per_km(3600, 0) is None


def test_enrollment_statuses() -> None:
    """Test enrollment statuses."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    assert derive_enrollment_status("cancelled", [], [], now) == "cancelled"
    assert derive_enrollment_status("upcoming", [], [0, None], now) == "sold_out"
    windows = [(now - timedelta(days=1), now + timedelta(days=2))]
    assert derive_enrollment_status("upcoming", windows, [3], now) == "closing_soon"
    later = [(now - timedelta(days=1), now + timedelta(days=20))]
    assert derive_enrollment_status("upcoming", later, [], now) == "open"


def test_opening_and_stored_statuses() -> None:
    """Test opening and stored statuses."""
    now = datetime(2026, 6, 1, tzinfo=UTC)
    soon = [(now + timedelta(days=3), now + timedelta(days=10))]
    assert derive_enrollment_status("upcoming", soon, [], now) == "opening_soon"
    assert derive_enrollment_status("open", [], [], now) == "upcoming"
    assert derive_enrollment_status("", [], [], now) == "upcoming"
    assert derive_enrollment_status("closed", [], [], now) == "closed"
