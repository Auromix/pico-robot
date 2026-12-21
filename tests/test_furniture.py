"""Fixed furniture must remain traceable to the shipped triangles."""

import json
import math
import struct

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL")
from tools.author import furniture as kit
from tools.author import library


def test_assembly_rejects_foreign_or_overlapping_ranges():
    vertices = np.zeros(4, library.VERTEX)
    section = library.Section("plain", (), vertices, np.array([[0, 1, 2], [1, 2, 3]]))
    scene = [(-1, section), (0, section)]
    start = [0, 0, 1, "base"]
    meta = {"scene": kit.SLUG, "source_sha256": "test", "models": {"table": {"ranges": [start]}}}
    assert next(iter(kit.extract(meta, scene, "test")))[0] == "table"
    with pytest.raises(ValueError, match="does not match"):
        list(kit.extract(meta, scene, "other"))
    for more in (start, [1, 0, 1, "seat"], [0, 1, 2, "leg"], [0, -1, 1, "lamp"]):
        meta["models"]["table"]["ranges"] = [start, more]
        with pytest.raises(ValueError):
            list(kit.extract(meta, scene, "test"))


def test_editable_nodes_transform_back_to_station(tmp_path):
    source = np.zeros(4, library.VERTEX)
    source["p"] = [[1, 2, 0.5], [1, 2, 0.7], [2, 2.3, 0.6], [2.1, 2.1, 0.4]]
    source["n"][:, 2] = 127
    source["color"][:, :3] = [230, 215, 197]
    names = ("base", "back")
    slots = ([0, 1, 2], [2, 1, 3])
    nodes = {
        name: [library.Section("plain", (), source.copy(), np.array([ids]))]
        for name, ids in zip(names, slots, strict=True)
    }
    spec = {"name": "座椅", "en": "Chair", "yaw": 1.3}
    raw, details, count = kit.model_file(tmp_path, "chair", spec, nodes)
    assert count == 2
    length = struct.unpack_from("<I", raw, 12)[0]
    doc = json.loads(raw[20 : 20 + length])
    assert doc["nodes"][0]["extras"]["picoRobot"]["furniture"] == details
    assert details["parts"] == list(names) and "mass" not in details
    assert details["motion"] == "fixed"
    binary = raw[28 + length :]
    c, s = math.cos(spec["yaw"]), math.sin(spec["yaw"])
    rotation = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    for i, node in enumerate(doc["nodes"][1:]):
        assert node["name"] == names[i]
        primitive = doc["meshes"][node["mesh"]]["primitives"][0]
        assert "COLOR_0" not in primitive["attributes"]
        a = doc["accessors"][primitive["attributes"]["POSITION"]]
        start = doc["bufferViews"][a["bufferView"]]["byteOffset"]
        points = np.frombuffer(binary, "<f4", a["count"] * 3, start).reshape(-1, 3)
        indices = doc["accessors"][primitive["indices"]]
        address = doc["bufferViews"][indices["bufferView"]]["byteOffset"]
        dtype = {5123: "<u2", 5125: "<u4"}[indices["componentType"]]
        triangle = np.frombuffer(binary, dtype, indices["count"], offset=address)
        pts = points[triangle] + node["translation"]
        station = pts[:, [0, 2, 1]] * [1, -1, 1] @ rotation + details["position"]
        assert np.allclose(station, source["p"][slots[i]], rtol=0, atol=1e-6)


def test_rebaked_room_cuts_do_not_change_a_model(tmp_path):
    source = np.zeros(6, library.VERTEX)
    source["p"] = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 1, 0], [1, 0, 0], [1, 1, 0]]
    source["n"][:, 2] = 127
    source["color"][:, :3] = [188, 137, 104]
    source["uv"][:, :2] = source["p"][:, :2]
    source["uv"][:, 2:] = np.arange(12).reshape(6, 2) / 12
    spec = {"name": "底座", "en": "Base", "yaw": 0.71}

    def export(data, faces):
        node = library.Section("plain", (), data, np.array(faces))
        merged = kit.without_lightmap(node)
        raw, *_ = kit.model_file(tmp_path, "chair", spec, {"base": [node]})
        return raw, len(merged.vertices)

    before = source.copy()
    result = export(source, [[0, 1, 2], [3, 4, 5]])
    assert result[1] == 4 and np.array_equal(source, before)
    assert export(source[[5, 0, 1, 2]], [[1, 2, 3], [3, 2, 0]]) == result
    source["uv"][3, 0] += 0.1
    assert export(source, [[0, 1, 2], [3, 4, 5]])[1] == 5
    source["n"][4] = [0, 127, 0]
    assert export(source, [[0, 1, 2], [3, 4, 5]])[1] == 6


def test_fixed_furniture_matches_compiled_scene():
    folder = library.ROOT / "scenes" / kit.SLUG
    world = json.loads((library.ROOT / "host/pico_robot/worlds.json").read_text())[kit.SLUG]
    raw = (folder / "model.prscene").read_bytes()
    index = json.loads((folder / "furniture.json").read_text())
    batches = list(library.batches(raw, world))
    groups = dict(kit.extract(index, batches, kit.digest(raw)))
    assert set(groups) == set(kit.MODELS)
    assert {f"seat_{i + 1}" for i in range(4)}.issubset(groups["sectional"])
    assert "throw" in groups["sectional"]
    assert sum(k.startswith("pillow_") for k in groups["sectional"]) == 5
    assert sum(map(len, groups.values())) == 95
    assert {f"sling_{i}" for i in range(1, 7)} <= groups["lounge_chair"].keys()
    assert set(groups["dining_set"]) == {"top", "left_pedestal", "right_pedestal"} | {
        f"dining_chair_{i}" for i in range(1, 7)
    }
    for bed in ("primary_bed", "guest_bed", "single_bed"):
        assert set(groups[bed]) == {"mattress", "bedstead", "headboard", "duvet", "runner"} | {
            f"{name}_{i}" for name in ("sleep_pillow", "linen_sham", "accent") for i in (1, 2)
        }
    for nodes in groups.values():
        for parts in nodes.values():
            assert all(len(p.faces) and p.faces.max() < len(p.vertices) for p in parts)


def test_reimport_catches_moved_pivot_and_a_modified_surface(tmp_path):
    from tools.author import check_models, packed

    data = np.zeros(3, library.VERTEX)
    data["p"] = [[0, 0, 0.54], [1, 0, 0.54], [0, 1, 0.54]]
    data["n"][:, 2] = 127
    data["color"][:, 0] = 75
    section = library.Section("plain", (), data, np.array([[0, 1, 2]]))
    groups = {"surface": [section]}
    spec = {"name": "茶几", "en": "Table", "yaw": 0.42}
    raw, info, count = kit.model_file(tmp_path, "table", spec, groups)
    entry = {"furniture": info, "triangles": count}
    assert check_models.compare(raw, entry, groups)[0] == 1

    doc, _ = packed.read(raw)
    mesh = doc["meshes"][0]["primitives"][0]
    a = doc["accessors"][mesh["attributes"]["POSITION"]]
    offset = doc["bufferViews"][a["bufferView"]]["byteOffset"]
    start = 28 + struct.unpack_from("<I", raw, 12)[0] + offset
    shifted = bytearray(raw)
    points = np.frombuffer(shifted, "<f4", count=9, offset=start).reshape(-1, 3)
    points[:, 1] += 0.001
    with pytest.raises(ValueError, match="changed position"):
        check_models.compare(shifted, entry, groups)

    data["rough"] += 1
    with pytest.raises(ValueError, match="different material"):
        check_models.compare(raw, entry, groups)
    with pytest.raises(ValueError, match="Invalid GLB"):
        packed.read(raw[:-8])


def test_standalone_download_keeps_pivot_material_and_positions(tmp_path):
    from tools.author import check_models, components, packed

    base = np.zeros(4, library.VERTEX)
    base["p"] = [[0, 0, 0], [0.3, 0, 0], [0, 0.4, 0.1], [0.25, 0.35, 0.2]]
    base["n"][:, 2] = 127
    base["color"][:, :3] = [177, 156, 118]
    base["rough"] = 130
    pieces = {}
    for name, shift in [("seat_1", [0, 0, 0]), ("pillow_check", [0.18, 0.27, 0.34])]:
        points = base.copy()
        points["p"] += shift
        pieces[name] = [library.Section("plain", (), points, np.array([[0, 1, 2], [2, 1, 3]]))]
    spec = {"name": "座椅", "en": "Chair", "yaw": 1.2}
    whole, _, _ = kit.model_file(tmp_path, "chair", spec, pieces)
    child_files = list(components.children(tmp_path, "chair", spec, pieces, whole))
    parent, attributes = packed.read(whole)
    assert len(child_files) == 2
    for index, (path, data, record) in enumerate(child_files):
        node = parent["nodes"][index + 1]
        name = node["name"]
        assert path == f"parts/chair/{name}"
        placement = record["furniture"]
        assert placement["parent"]["node"] == name
        assert placement["parent"]["sha256"] == kit.digest(whole)
        assert placement["parent"]["translation_y_up_m"] == node["translation"]
        doc, values = packed.read(data)
        assert doc["nodes"][1]["translation"] == [0.0, 0.0, 0.0]
        prim = doc["meshes"][0]["primitives"][0]
        original = parent["meshes"][index]["primitives"][0]
        before = attributes(original["attributes"]["POSITION"], "VEC3")
        after = values(prim["attributes"]["POSITION"], "VEC3")
        assert np.array_equal(after, before)
        assert doc["materials"][prim["material"]] == parent["materials"][original["material"]]
        count, drift, _ = check_models.compare(data, record, {name: pieces[name]})
        assert count == 2 and drift < 1e-6
    with pytest.raises(ValueError, match="Assembly nodes"):
        list(components.children(tmp_path, "chair", spec, {"seat_1": pieces["seat_1"]}, whole))
    assert components.titles("seat_1") == ["座垫 1", "Seat cushion 1"]
    assert components.titles("pillow_check") == ["格纹抱枕", "Check pillow"]


def test_standalone_part_matches_the_original_texture_not_just_its_name(tmp_path):
    from tools.author import check_models, components, packed

    vertices = np.zeros(3, library.VERTEX)
    vertices["p"] = [[0, 0, 0], [1, 0, 0], [0, 1, 0]]
    vertices["uv"][:, :2] = vertices["p"][:, :2]
    vertices["n"][:, 2] = 127
    vertices["color"][:, :3] = 201
    vertices["rough"] = 128
    folder = tmp_path / "textures"
    folder.mkdir()
    parts = {}
    for i, name in enumerate(("base", "seat")):
        (folder / (name + ".png")).write_bytes(library.encode(np.full((2, 2, 3), 128 + i, "u1")))
        section = library.Section(name, (1, 1, 1, 0), vertices, np.array([[0, 1, 2]]))
        parts[name] = [section]
    spec = {"name": "座椅", "en": "Seat", "yaw": 0.0}
    whole, _, _ = kit.model_file(tmp_path, "chair", spec, parts)
    doc, _ = packed.read(whole)
    expected = check_models.mesh_signature(whole, doc, doc["nodes"][2])

    def export():
        _, data, _ = list(components.children(tmp_path, "chair", spec, parts, whole))[1]
        gltf, _ = packed.read(data)
        return check_models.mesh_signature(data, gltf, gltf["nodes"][1])

    assert export() == expected
    (folder / "seat.png").write_bytes((folder / "base.png").read_bytes())
    assert export() != expected
