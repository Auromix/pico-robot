"""Pottery contours and gripper contact geometry in the released scene."""

import json
from itertools import pairwise
from pathlib import Path

import pytest

from tools.author.ceramics import wheel

ROOT = Path(__file__).resolve().parents[1]


def test_wheel_preserves_extrema_and_flat_sections():
    points = [
        (0, 0),
        (0.04, 0),
        (0.058, 0.012),
        (0.071, 0.09),
        (0.04, 0.14),
        (0.041, 0.15),
        (0.035, 0.15),
        (0.033, 0.13),
    ]
    curve = wheel(points)
    assert len(curve) > len(points)
    assert curve[:2] == points[:2]
    for a, b in pairwise(points):
        i, j = curve.index(a), curve.index(b)
        assert i < j
        for u, v in pairwise(curve[i : j + 1]):
            assert u != v
            for k in (0, 1):
                if b[k] >= a[k]:
                    assert a[k] <= u[k] <= v[k] <= b[k]
                else:
                    assert a[k] >= u[k] >= v[k] >= b[k]
    with pytest.raises(ValueError):
        wheel([(0, 0), (0, 0)])
    with pytest.raises(ValueError):
        wheel(points, 0)


def silhouette(parts, heights):
    # Intersect every triangle edge with the horizontal cut plane. Use the Y
    # extent to exclude the handle that extends along X on the coffee mug.
    import numpy as np

    a, b = [], []
    for part in parts:
        tri = part.vertices["p"][part.faces].astype(float)
        a.append(tri.reshape(-1, 3))
        b.append(np.roll(tri, 1, axis=1).reshape(-1, 3))
    a, b = np.vstack(a), np.vstack(b)
    for z in heights:
        crosses = (a[:, 2] < z) != (b[:, 2] < z)
        y, z0 = a[crosses, 1:].T
        dy, dz = (b[crosses, 1:] - a[crosses, 1:]).T
        yield np.max(abs(y + (z - z0) * dy / dz))


def test_contact_bands_track_exported_cross_sections():
    np = pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    from tools.author import library

    world = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())["cloud_home"]
    objects = library.unpack((ROOT / "scenes/cloud_home/model.prscene").read_bytes(), world)
    limits = {"vessel": 0.0025, "grinder": 0.0046, "cup": 0.002, "yunomi": 0.0025}
    checked = set()
    for i, obj in enumerate(world["instances"]):
        name = obj["asset"].removeprefix("household/")
        if name not in limits:
            continue
        assert obj["compound"]
        bands = [s for s in obj["parts"] if s["shape"] == "cylinder"]
        z = np.array([s["center"][2] for s in bands])
        r = np.array([s["size"][0] / 2 for s in bands])
        h = np.array([s["size"][2] for s in bands])
        assert np.allclose(z + h / 2, np.r_[z[1:] - h[1:] / 2, obj["size"][2] / 2])
        assert z[0] - h[0] / 2 == pytest.approx(-obj["size"][2] / 2)
        for offset in (0, -0.37, 0.37):
            visible = np.fromiter(silhouette(objects[i], z + h * offset), float)
            tolerance = limits[name] if offset else 0.0018
            assert abs(visible - r).max() < tolerance, (name, offset)
        checked.add(name)
    assert checked == set(limits)
