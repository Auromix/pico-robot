"""Numerical controls for the optional virtual-headset screenshot check."""

import numpy as np
import pytest

from unreal.Tools.check_stereo import check


def features(dx, dy=0.1):
    x = np.linspace(100, 824, 75)
    y = (x * 17) % 700 + 50
    return np.column_stack([x, y, x - dx, y - dy])


def test_parallax_at_multiple_depths():
    points = features(np.repeat([8, 21, 35], 25))
    points[0, 3] -= 25
    dx, dy, errors = check(points, 896)
    assert not errors
    assert len(dx) == 74 and len(dy) == 75
    assert np.median(dy) == pytest.approx(0.1)


@pytest.mark.parametrize(
    "points",
    [
        features(0),
        features(24),
        features(-np.linspace(5, 36, 75)),
        features(np.linspace(5, 36, 75), 2),
        features(10)[:5],
        np.empty((0, 4)),
    ],
)
def test_reject_mono_uniform_reversed_misaligned_and_sparse_pairs(points):
    assert check(points, 896)[2]


def test_window_view_and_opposing_disparities():
    # Large windows can contribute the majority of the feature matches.
    parallax = np.r_[np.full(50, 0.33), np.linspace(8, 40, 25)]
    assert not check(features(parallax), 896)[2]
    parallax[-8:] *= -1
    assert "insufficient positive parallax" in check(features(parallax), 896)[2]


def test_bad_coordinates():
    with pytest.raises(ValueError):
        check(features(np.inf), 896)
    with pytest.raises(ValueError):
        check(features(0)[:, :3], 896)
