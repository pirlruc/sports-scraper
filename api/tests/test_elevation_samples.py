"""Downsampling a GPX track."""

from sports_api.elevation import parse_points, to_samples


def test_long_tracks_are_capped() -> None:
    """More than 200 points become 200 samples, keeping both ends."""
    points = [(38.8 + (index * 0.001), -9.4, float(index)) for index in range(250)]
    samples = to_samples(points)
    assert len(samples) == 200
    assert samples[0] == (0.0, 0.0)
    assert samples[-1][1] == 249.0
    assert parse_points(b"not gpx") == []
