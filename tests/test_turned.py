"""Keep veins and lighting continuous on the reading table and its pottery."""

from itertools import pairwise

import pytest

np = pytest.importorskip("numpy")
from tools.author import turned


def form(path, steps=16, material="terra"):
    return {
        "rotation": [0, 0, 0],
        "center": [8.77, 2.12, -0.312],
        "material": material,
        "data": [path, steps],
    }


def surface(model):
    profile, n = model["data"]
    angles = np.arange(n) * 2 * np.pi / n
    rings = [
        np.column_stack((r * np.cos(angles), r * np.sin(angles), np.full(n, z))) for r, z in profile
    ]
    triangles = []
    for a, b in pairwise(rings):
        for j in range(n):
            if a[j, :2].any():
                triangles.append([a[j - 1], a[j], b[j]])
            if b[j, :2].any():
                triangles.append([a[j - 1], b[j], b[j - 1]])
    return np.float32(np.asarray(triangles) + model["center"])


def test_the_round_slab_keeps_its_grain_on_the_vertical_edge():
    path = [
        (0, 0),
        (0.304, 0),
        (0.318, 0.008),
        (0.318, 0.033),
        (0.313, 0.040),
        (0, 0.040),
    ]
    split, factors = turned.stone_net(path)
    radius = np.asarray(path)[:, 0] * factors
    assert split == 1 and np.isfinite(factors).all()
    assert radius[-2] == pytest.approx(0.313)
    assert radius[2] - radius[3] == pytest.approx(0.025)
    model = form(path, material="stone")
    net, pieces = turned.flatten(surface(model), model)
    assert sum(piece.sum() for piece in pieces) == len(net)
    assert (
        np.linalg.norm(np.cross(net[:, 1] - net[:, 0], net[:, 2] - net[:, 0]), axis=1) > 0
    ).all()


def test_bowl_panels_meet_on_the_widest_ring():
    path = [(0, 0), (0.05, 0), (0.11, 0.06), (0.10, 0.064), (0.03, 0.015), (0, 0.015)]
    split, factors = turned.stone_net(path)
    radii = np.asarray(path)[:, 0] * factors
    assert split == 2 and radii[split] == pytest.approx(0.11)
    assert np.all(np.diff(radii[: split + 1]) > 0) and np.all(np.diff(radii[split:]) < 0)
    with pytest.raises(ValueError):
        turned.stone_net(path[:-1])


def test_vase_has_one_back_seam_and_retains_its_curved_profile():
    path = [
        (0, 0),
        (0.045, 0),
        (0.08, 0.04),
        (0.04, 0.13),
        (0.035, 0.13),
        (0.07, 0.039),
        (0.04, 0.009),
        (0, 0.009),
    ]
    n = 36
    model = form(path, n)
    corners = surface(model)
    original = corners.copy()
    pos, indices = np.unique(corners.reshape(-1, 3), axis=0, return_inverse=True)
    flat, faces, checks = turned.unfold(
        pos, indices.reshape(-1, 3), [(slice(0, len(corners)), model)]
    )
    ids, count = checks[0]
    assert count == (len(path) - 2) * (n + 1)
    sleeve = flat[faces[ids]]
    assert np.ptp(sleeve[:, :, 0], axis=1).max() == pytest.approx(2 * np.pi * 0.08 / n, rel=1e-4)
    expected = turned.distance(path)
    assert np.allclose(np.unique(sleeve[:, :, 1]), expected[1:-1])
    assert np.array_equal(corners, original)
    corners[0, 1, 2] += 0.001
    with pytest.raises(ValueError, match="profile"):
        turned.flatten(corners, model)
