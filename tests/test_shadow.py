"""The support texture remains compatible with a scalar alpha map."""

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("embreex")
from tools.author import supports


def test_footprint_lobes_point_toward_blocker(monkeypatch):
    monkeypatch.setattr(supports, "TILE", 40)
    # A square canopy 8 mm above its support, centred on the local origin.
    arrays = {
        "top": np.array([[-0.04, -0.04, 0], [0.04, -0.04, 0], [0.04, 0.04, 0], [-0.04, 0.04, 0]]),
        "top_i": np.array([[0, 1, 2], [0, 2, 3]]),
    }
    result = supports.integrate(["top"], arrays, [0.08, 0.08, 0.016], 512)
    assert result.shape == (40, 40, 3)
    mean = result[:, :, 1].astype(float)
    dx = result[:, :, 0] - mean
    dy = result[:, :, 2] - mean
    assert not result[[0, -1]].any() and not result[:, [0, -1]].any()
    assert mean[20, 20] > 204 and mean[20, 6] < 40
    assert abs(dx[20, 20]) < 2 and abs(dy[20, 20]) < 2
    assert dx[20, 10] > 21 and dx[20, 29] < -21
    assert dy[10, 20] < -21 and dy[29, 20] > 21
    assert np.mean(np.abs(mean - mean[:, ::-1])) < 1.25
    assert np.mean(np.abs(mean - mean[::-1, :])) < 1.25
