"""Light chart continuity and solid geometry in the shipped household assets."""

import json
from collections import defaultdict

import pytest

np = pytest.importorskip("numpy")
from tools.author import library
from tools.author.ceramics import ridges
from tools.author.cloth_charts import unroll


def test_cutting_pattern_preserves_both_skins():
    # Two columns, one row, opposite winding on the underside. This mirrors
    # the corner order produced by Cloth.rect and retained in geometry.npz.
    faces = np.array([[0, 2, 3], [0, 3, 1], [2, 4, 5], [2, 5, 3]])
    both = np.concatenate([faces, faces[:, [0, 2, 1]] + 6])
    original = np.arange(39, dtype="f").reshape(-1, 3)
    x, y = [-0.7, 0, 0.7], [-0.4, 0.4]
    cuts = [(0, 2, 1, x, y)]
    proxy, panels = unroll(original, both, cuts)
    assert panels == [(slice(0, 4), 6), (slice(4, 8), 6)]
    expected = np.array([(u, v) for u in x for v in y])
    assert np.allclose(proxy[:6, :2], expected)
    assert np.allclose(proxy[6:12, :2], expected)
    assert (proxy[:6, 2] > proxy[6:12, 2]).all()
    assert np.array_equal(proxy[-1], original[-1])
    assert original[0, 0] == 0
    both[both == 5] = 3
    with pytest.raises(ValueError, match="knot"):
        unroll(original, both, cuts)


def test_ceramic_relief():
    radii, heights = zip(*ridges(0.049, [0.227, 0.235, 0.243], 0.0011, 0.00275))
    assert min(radii) == 0.049
    assert max(radii) == pytest.approx(0.0501)
    assert all(np.diff(heights) > 0)
    with pytest.raises(ValueError):
        list(ridges(0.05, [0.1, 0.11], 0.001, 0.01))


def test_no_coincident_faces_in_pack():
    # A sewn corner can have different UVs, normals or winding on its two
    # sides. Compare the actual positions within each rigid frame.
    name = "cloud_home"
    world = json.loads((library.ROOT / "host/pico_robot/worlds.json").read_text())[name]
    data = (library.ROOT / "scenes" / name / "model.prscene").read_bytes()
    by_body = defaultdict(list)
    for idx, part in library.batches(data, world):
        by_body[idx].append(part.vertices["p"][part.faces])
    for idx, blocks in by_body.items():
        tri = np.concatenate(blocks)
        points = tri.reshape(-1, 3).copy()
        points[points == 0] = 0  # canonicalize signed zero before comparing bytes
        _, ids = np.unique(points.view("V12"), return_inverse=True)
        keys = np.sort(ids.reshape(-1, 3), axis=1)
        assert (np.diff(keys, axis=1) > 0).all(), idx
        assert len(np.unique(keys, axis=0)) == len(tri), idx


def half(value):
    return value.astype(np.float16).astype(np.float32)


def restored(value):
    # Reference model of the procedural mesh buffer and vertex interpolator.
    primary = half(value)
    return primary + half((value - primary) * 1024) / 1024


def twice_area(uv):
    coords = uv.astype(np.float64)
    a, b = (coords[:, i] - coords[:, 0] for i in (1, 2))
    return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]


def test_tiled_materials_have_two_dimensional_texture_coordinates():
    """Check the deployed UV set, including narrow hems and turned edges."""
    from tools.author.palette import TEXTURES

    name = "cloud_home"
    world = json.loads((library.ROOT / "host/pico_robot/worlds.json").read_text())[name]
    data = (library.ROOT / "scenes" / name / "model.prscene").read_bytes()
    tested = set()
    for idx, part in library.batches(data, world):
        # Decal atlases can intentionally address one solid swatch.
        if part.surface not in TEXTURES:
            continue
        tested.add(part.surface)
        coords = part.vertices["uv"][:, :2]
        uniform = np.ptp(part.vertices["color"][:, 3]) == 0
        mobile = restored(coords) if uniform else half(coords)
        original = twice_area(coords[part.faces])
        after = twice_area(mobile[part.faces])
        assert (abs(original) > 1e-12).all(), (idx, part.surface)
        assert (original * after > 0).all(), (idx, part.surface)
    assert {"rough_linen", "Marble001", "leaves", "glaze"}.issubset(tested)


def test_static_light_reconstruction_stays_within_a_thousandth_of_a_texel():
    name = "cloud_home"
    world = json.loads((library.ROOT / "host/pico_robot/worlds.json").read_text())[name]
    data = (library.ROOT / "scenes" / name / "model.prscene").read_bytes()
    sensitive = False
    for idx, part in library.batches(data, world):
        if idx >= 0 or part.surface in {"sky", "light"}:
            continue
        original = part.vertices["uv"][:, 2:]
        mobile = restored(original)
        assert abs(original - mobile).max() * 4096 < 0.001
        area = twice_area(original[part.faces])
        after = twice_area(mobile[part.faces])
        # A sewn cord can borrow the line along its parent panel.
        # Only additional losses introduced by conversion are failures.
        assert not ((area != 0) & (after == 0)).any(), part.surface
        sensitive |= bool((abs(original - half(original)).max() * 4096) > 0.5)
    assert sensitive
