"""Unit and property tests for modality, sub-discipline, and youth classification."""

from hypothesis import given, settings
from hypothesis import strategies as st

from sports_api.modalities import classify_distance, classify_event, sounds_like_running
from sports_api.textutil import EVENT_TYPES


def test_classify_event_trail_and_specialties() -> None:
    """Detect trail sub-disciplines, cross-country, track, and OCR."""
    assert classify_event("MIUT Ultra Trail 115 km") == ("trail", "ultra_trail", False)
    assert classify_event("Pico Ruivo Vertical KM") == ("trail", "vertical_km", False)
    assert classify_event("Madeira Skyrace") == ("trail", "skyrunning", False)
    assert classify_event("Corta-Mato de Coimbra") == ("cross_country", "cross_country", False)
    assert classify_event("Meeting de Pista 5000m") == ("track", "track", False)
    assert classify_event("Brutal OCR Obstáculos") == ("ocr", "ocr", False)


def test_classify_event_road_walk_and_youth() -> None:
    """Detect walk, road, youth flags, and ultra threshold by km."""
    assert classify_event("Caminhada Solidária") == ("walk", "walk", False)
    assert classify_event("Maratona de Lisboa") == ("road", "road", False)
    assert classify_event("Trail Kids Benjamins") == ("trail", "trail", True)
    assert classify_event("Trail da Serra", distance_km=50.0) == ("trail", "ultra_trail", False)


def test_run_counts_at_the_edge_of_a_word() -> None:
    """RunPorto and Night Run are races. Brunch is a meal."""
    assert all(sounds_like_running(name) for name in ("RunPorto", "Night Run", "ColorRun"))
    assert not sounds_like_running("Brunch solidário")


def test_classify_distance_respects_distance_and_fallback() -> None:
    """Distance classifier overrides parent sub-discipline when specific."""
    assert classify_distance("Caminhada 6 km", 6.0, "trail") == "walk"
    assert classify_distance("Ultra 50 km", 50.0, "trail") == "trail"
    assert classify_distance("Estrada 10 km", 10.0, "trail") == "road"
    assert classify_distance("21 km", 21.1, "trail") == "trail"


@given(st.text(max_size=60), st.text(max_size=40))
@settings(derandomize=True, max_examples=40)
def test_classify_event_always_returns_valid_event_type(name: str, desc: str) -> None:
    """Every input maps to one of the six canonical event_type values."""
    event_type, sub, youth = classify_event(name, desc)
    assert event_type in EVENT_TYPES
    assert isinstance(sub, str) and sub
    assert isinstance(youth, bool)
