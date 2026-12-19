"""Bucket ranges and the six stored modalities."""

from hypothesis import given, settings
from hypothesis import strategies as st

from sports_api.editions import series_key
from sports_api.textutil import EVENT_TYPES, distance_bucket, is_modality, kilometres_in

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


def test_kilometres_and_series_key() -> None:
    """Distances come from the text, and editions share a series key."""
    assert kilometres_in("Meia 21,1 km e 10 km") == [21.1, 10.0]
    assert kilometres_in("sem distancia") == []
    assert series_key("3ª Trail da Serra 2026") == "trail da serra"


@given(st.floats(min_value=0, max_value=300, allow_nan=False, allow_infinity=False))
@settings(derandomize=True, max_examples=40)
def test_road_and_walk_buckets_stay_in_their_sets(km: float) -> None:
    """Every finite distance maps to a published road code, and a walk stays a walk."""
    assert distance_bucket("road", km) in _ROAD_CODES
    assert distance_bucket("walk", km) == "walk"
