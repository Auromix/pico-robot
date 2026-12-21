"""Tests for the portable asset pack, independently of Blender and Unreal."""

import json
import struct
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")
from tools.author import library as lib

ROOT = Path(__file__).resolve().parents[1]


def test_glb_axes_and_reflected_texture():
    p = lib.y_up(np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]]))
    assert p.tolist() == [[0, 0, 0], [1, 0, 0], [0, 0, -1]]
    normals = np.tile([0, 1, 0], (3, 1))
    for sign in (-1, 1):
        uv = np.array([[0.0, 0], [1, 0], [0, sign]])
        tangents = lib.tangents(p, normals, uv, np.array([[0, 1, 2]]))
        assert np.allclose(tangents, [[1, 0, 0, sign]])
    # Zero-area UVs still need a valid orthogonal frame.
    t = lib.tangents(p, normals, uv * 0, np.array([[0, 1, 2]]))
    assert np.allclose(np.linalg.norm(t[:, :3], axis=1), 1)
    assert np.allclose(t[:, 1], 0)


def test_export_rejects_stale_unbound_or_invalid_triangles():
    w = {"fingerprint": "a" * 24, "instances": [{}]}
    prefix = lib.HEADER.pack(b"PRS1", b"a" * 24, 1)
    section = lib.BATCH.pack(0, 0, 1, 3, b"plain", 1, 1, 1, 0, 3)
    verts = np.zeros(3, lib.VERTEX)
    valid = prefix + section + verts.tobytes() + struct.pack("<3I", 0, 1, 2)
    with pytest.raises(ValueError, match="do not match"):
        lib.unpack(valid, dict(w, fingerprint="b" * 24))
    with pytest.raises(ValueError, match="Invalid prop"):
        lib.unpack(valid[:-4] + struct.pack("<I", 3), w)
    with pytest.raises(ValueError, match="Incomplete"):
        lib.unpack(valid + b"trailing", w)
    with pytest.raises(ValueError, match="Incomplete"):
        lib.unpack(valid, dict(w, instances=[{}, {}]))
    verts["p"][1, 0] = np.nan
    with pytest.raises(ValueError, match="Invalid prop"):
        lib.unpack(prefix + section + verts.tobytes() + valid[-12:], w)
    assert len(lib.unpack(valid, w)[0][0].faces) == 1


def test_camera_glb_contains_mesh_textures_and_collision_parameters():
    w = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())["cloud_home"]
    folder = ROOT / "scenes/cloud_home"
    objects = lib.unpack((folder / "model.prscene").read_bytes(), w)
    key = "household/camera"
    i = next(i for i, item in enumerate(w["instances"]) if item["asset"] == key)
    spec = json.loads((ROOT / "assets/household.json").read_text())["assets"]["camera"]
    model = lib.ObjectFile(folder, key, spec)
    for part in objects[i]:
        model.append(part)
    raw = model.serialize()
    magic, version, size, length, chunk = struct.unpack_from("<4sIII4s", raw)
    assert (magic, version, size, chunk) == (b"glTF", 2, len(raw), b"JSON")
    meta = json.loads(raw[20 : 20 + length])
    offset = 20 + length
    assert struct.unpack_from("<I4s", raw, offset) == (size - offset - 8, b"BIN\0")
    assert meta["nodes"][0]["extras"]["picoRobot"]["asset"] == spec
    assert len(spec["parts"]) >= 1
    assert all("uri" not in a for a in meta["buffers"] + meta["images"])
    assert any("normalTexture" in m for m in meta["materials"])
    assert all(
        v["byteOffset"] % 4 == 0
        and v["byteOffset"] + v["byteLength"] <= meta["buffers"][0]["byteLength"]
        for v in meta["bufferViews"]
    )
    triangles = 0
    positions = []
    payload = memoryview(raw)[offset + 8 :]
    for p in meta["meshes"][0]["primitives"]:
        a = meta["accessors"][p["attributes"]["POSITION"]]
        indices = meta["accessors"][p["indices"]]
        assert indices["type"] == "SCALAR" and indices["componentType"] == 5125
        indices_start = meta["bufferViews"][indices["bufferView"]]["byteOffset"]
        assert np.frombuffer(payload, "<u4", indices["count"], indices_start).max() < a["count"]
        triangles += indices["count"] // 3
        start = meta["bufferViews"][a["bufferView"]]["byteOffset"]
        positions.append(np.frombuffer(payload, "<f4", a["count"] * 3, start).reshape(-1, 3))
    assert triangles == sum(len(section.faces) for section in objects[i])
    scene_xyz = np.concatenate([p.vertices["p"] for p in objects[i]])
    glb = np.concatenate(positions)
    assert np.allclose(np.ptp(glb, axis=0), np.ptp(scene_xyz, axis=0)[[0, 2, 1]])
    assert abs(glb[:, 1].min() + spec["size"][2] / 2) < 0.00025


def test_shared_models_keep_instance_ids_and_reject_a_variant():
    world = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())["cloud_home"]
    groups = lib.unpack((ROOT / "scenes/cloud_home/model.prscene").read_bytes(), world)
    merged = lib.group_instances(world, groups)
    key = "household/drawer"
    drawers = [i for i, inst in enumerate(world["instances"]) if inst["asset"] == key]
    assert len(drawers) > 1
    assert merged[key][2] == [world["instances"][i]["id"] for i in drawers]
    assert sum(len(ids) for _, _, ids in merged.values()) == len(world["instances"])
    i = drawers[-1]
    piece = groups[i][0]
    piece.vertices = piece.vertices.copy()
    for name in ("p", "n", "uv", "rough", "color"):
        field = piece.vertices[name]
        original = field.copy()
        field.flat[0] = 0 if field.flat[0] != 0 else 1
        with pytest.raises(ValueError, match="Conflicting meshes for household/drawer"):
            lib.group_instances(world, groups)
        field[:] = original
    piece.faces = piece.faces[:, ::-1]
    with pytest.raises(ValueError, match="Conflicting meshes"):
        lib.group_instances(world, groups)
    piece.faces = piece.faces[:, ::-1]
    world["instances"][i]["size"] = [8, 8, 8]
    with pytest.raises(ValueError, match="Rebuild scene"):
        lib.group_instances(world, groups)
