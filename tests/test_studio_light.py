"""The viewer's contact pass must never dirty a standalone furniture part."""

import struct

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")
pytest.importorskip("embreex")
from tools.author import furniture, library, studio_light


def plates(tmp_path):
    # The lower square's centre is just 10 mm below the second square.
    points = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1], [0, 0]], dtype="f") * 0.13
    faces = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    nodes = {}
    for layer, name in enumerate(("lower", "upper")):
        v = np.zeros(len(points), dtype=library.VERTEX)
        v["p"][:, :2] = points
        v["p"][:, 2] = 0.01 * layer
        v["n"][:, 2] = 127
        v["color"][:, :3] = 207
        nodes[name] = [library.Section("plain", (), v, faces)]
    spec = {"name": "层板", "en": "Shelves", "yaw": 0.62}
    return furniture.model_file(tmp_path, "shelves", spec, nodes)[0]


def test_a_loose_part_never_keeps_the_neighbours_shadow(tmp_path):
    raw = plates(tmp_path)
    positions, normals, _, parts = studio_light.geometry(raw)
    assert len(parts) == 2
    assert np.allclose(normals, [0, 1, 0])
    centre = np.argmin(np.linalg.norm(positions, axis=1))
    samples, mask = studio_light.shade(raw, samples=96, tile=36)
    assert samples.shape == (10, 2)
    assert samples[centre, 0] < 64
    assert (samples[:, 1] == 255).all()
    assert (samples[5:, 0] == 255).all()
    assert mask.shape == (36, 36) and mask[18, 18] > 235
    assert not mask[[0, -1]].any() and not mask[:, [0, -1]].any()
    assert raw == plates(tmp_path)


def test_assembly_light_rejects_unknown_storage(tmp_path):
    raw = plates(tmp_path)
    length = struct.unpack_from("<I", raw, 12)[0]
    metadata = raw[20 : 20 + length].replace(b'"componentType":5126', b'"componentType":5123', 1)
    with pytest.raises(ValueError, match="Unexpected GLB attribute"):
        studio_light.geometry(raw[:20] + metadata + raw[20 + length :])
