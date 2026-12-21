"""Validate the content boundary with an independent scene and library."""

import copy
import hashlib
import json
from pathlib import Path

import pytest
from pico_robot.mjcf import local_xml
from pico_robot.model import CATALOG, WORLDS, placed

from tools import scenes

BASE = Path(__file__).resolve().parents[1]


def test_map_sources():
    index = json.loads((BASE / "tools/author/maps.lock.json").read_text())
    assert index["license"] == "CC0-1.0"
    assert len(index["maps"]) >= 33
    for name, entry in index["maps"].items():
        path = BASE / "scenes/cloud_home" / name
        assert entry["page"].startswith(
            ("https://polyhaven.com/a/", "https://ambientcg.com/view?id=")
        )
        assert len(path.read_bytes()) == entry["size"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"], name
    pano = index["panorama"]
    assert (
        hashlib.sha256((BASE / "scenes/cloud_home" / pano["output"]).read_bytes()).hexdigest()
        == pano["output_sha256"]
    )


def test_public_media_has_no_authoring_paths():
    for folder in ("scenes", "docs/images", "assets"):
        for source in (BASE / folder).rglob("*"):
            if source.suffix.lower() not in {".png", ".jpg", ".prfont", ".prscene", ".prmesh"}:
                continue
            data = source.read_bytes()
            assert b"Blender:File:" not in data and b"Blender:File\x00" not in data, source
            assert not any(k in data for k in (b"/" + b"Users/", b"/home/", b":\\Users\\")), source


def test_lightmap_triangle_order(monkeypatch):
    np = pytest.importorskip("numpy")
    monkeypatch.syspath_prepend(str(BASE / "tools/author"))
    from charts import reindex

    original = np.array([[0, 1, 2], [4, 3, 2], [5, 7, 8]])
    uv = np.arange(18).reshape(3, 3, 2)
    order = [1, 2, 0]
    assert np.array_equal(reindex(original, original[order], uv), uv[order])
    with pytest.raises(ValueError, match="Static triangles"):
        reindex(original, original[:, ::-1], uv)
    with pytest.raises(ValueError, match="dimensions"):
        reindex(original, original[:2], uv)


@pytest.fixture
def new_pack(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    directory = tmp_path / "scenes/assembly"
    directory.mkdir(parents=True)
    # No dependency on a Cloud Home entity, area name, or library.
    library = {
        "id": "workshop",
        "version": 1,
        "license": "Apache-2.0",
        "assets": {
            "case": {
                "name": "工具盒",
                "en": "Case",
                "mass": 0.61,
                "size": [0.21, 0.14, 0.09],
                "friction": 0.7,
            },
            "cover": {
                "name": "上盖",
                "en": "Top",
                "motion": "hinge",
                "mass": 0.17,
                "size": [0.2, 0.1, 0.013],
                "friction": 0.63,
                "axis": [1, 0, 0],
                "pivot": [0, 0.05, 0],
                "limits": [-1.41, 0],
                "force": 0.81,
            },
        },
    }
    (assets / "workshop.json").write_text(json.dumps(library))
    scene = {
        "id": "assembly",
        "version": 1,
        "name": "工作间",
        "en": "Workshop",
        "area_m2": 25,
        "units": "m",
        "up": "Z",
        "bounds": [-2, -2, -0.8, 3, 3, 2],
        "gravity": [0, 0, -9.81],
        "library": ["workshop"],
        "default_view": "station",
        "surfaces": [
            {
                "id": "station",
                "name": "平台",
                "en": "Station",
                "view": [0, -1.1, 0.71, 0],
                "center": [0, 0, 0],
                "extent": [1.6, 0.6],
            }
        ],
        "instances": [
            {
                "id": "holder",
                "asset": "workshop/case",
                "at": "station",
                "xy": [-0.18, 0],
                "yaw": 25,
            },
            {"id": "lid", "asset": "workshop/cover", "at": "station", "position": [0.6, 0, 0.09]},
        ],
    }
    (directory / "scene.json").write_text(json.dumps(scene))
    (directory / "collision.json").write_text(
        json.dumps(
            [
                {"center": [0, 0, -0.02], "size": [1.6, 0.6, 0.04]},
                {"center": [0, 0, -0.82], "size": [5, 5, 0.04]},
            ]
        )
    )
    return directory, scene


def test_independent_library_and_surface(tmp_path, new_pack):
    directory, _ = new_pack
    world = scenes.resolve(directory, tmp_path)
    compiled = scenes.compile_worlds(tmp_path)
    source = compiled[tmp_path / "core/include/picorobot/worlds.hpp"]
    data = json.loads(compiled[tmp_path / "host/pico_robot/worlds.json"])
    assert data["assembly"] == world
    assert world["fingerprint"] in source and "cloud_home" not in source
    assert set(placed(world, {})) == {"holder"}
    assert len(world["instances"]) == 2
    assert world["instances"][0]["position"][2] == 0.045
    with pytest.raises(ValueError, match="mounted"):
        placed(world, {"lid": (0, 0, 0, 0, 0, 0, 1)})
    with pytest.raises(ValueError, match="outside"):
        placed(world, {"holder": (1, 0, 0.045, 0, 0, 0, 1)})
    for pack in CATALOG.values():
        xml = local_xml(pack, world)
        assert xml.startswith(f"<!-- PR3 {pack['fingerprint']} {world['fingerprint']} -->")
        assert "dof_lid" in xml and "dof_holder" in xml and "dof_tea" not in xml


@pytest.mark.parametrize(
    "bad", ["reference", "support", "duplicate", "bounds", "collision", "identity"]
)
def test_reject_invalid_content(tmp_path, new_pack, bad):
    directory, original = new_pack
    s = copy.deepcopy(original)
    if bad == "reference":
        s["instances"][0]["asset"] = "workshop/typo"
    if bad == "support":
        s["instances"][0]["xy"] = [0, 0.61]
    if bad == "duplicate":
        s["instances"].append(s["instances"][0])
    if bad == "bounds":
        s["bounds"][3] = -2
    if bad == "identity":
        p = tmp_path / "assets/workshop.json"
        lib = json.loads(p.read_text())
        lib["assets"]["case"]["id"] = "lid"
        p.write_text(json.dumps(lib))
    if bad == "collision":
        (directory / "collision.json").write_text('[{"size":[1,1,1]}]')
    (directory / "scene.json").write_text(json.dumps(s))
    with pytest.raises(ValueError):
        scenes.resolve(directory, tmp_path)


def test_other_scene_does_not_change_saved_world(tmp_path, new_pack):
    directory, _ = new_pack
    world = scenes.resolve(directory, tmp_path)
    together = scenes.cpp({"assembly": world, **WORLDS})
    assert world["fingerprint"] in together
    assert all(w["fingerprint"] in together for w in WORLDS.values())


def test_scene_fingerprint_tolerates_only_subprecision_libm_noise(tmp_path, new_pack, monkeypatch):
    import math

    directory, description = new_pack
    original = scenes.resolve(directory, tmp_path)
    sin, cos = math.sin, math.cos
    monkeypatch.setattr(scenes.math, "sin", lambda x: math.nextafter(sin(x), 1.0))
    monkeypatch.setattr(scenes.math, "cos", lambda x: math.nextafter(cos(x), 0.0))
    assert scenes.resolve(directory, tmp_path) == original
    description["instances"][0]["yaw"] += 0.00001
    (directory / "scene.json").write_text(json.dumps(description))
    assert scenes.resolve(directory, tmp_path)["fingerprint"] != original["fingerprint"]
    assert scenes.stable([-1e-16, (1.0 + 1e-15,)]) == [0.0, [1.0]]
    assert json.dumps(scenes.stable(-1.0e-18)) == "0.0"
    assert scenes.stable(0.05000001) != scenes.stable(0.05)
    with pytest.raises(ValueError):
        scenes.stable(math.inf)


def test_decoration_compiler(tmp_path):
    # Optional trim is metadata for the renderer. Physics specs do not depend on it.
    d = scenes.decorations(WORLDS, BASE)
    labels, surfaces = d["household/vessel"]
    assert labels == ("取下花枝", "插回花枝", "Remove stems", "Add stems")
    assert set(surfaces) == {"plain", "american_walnut_veneer", "leaves"}
    assert all("decorations" not in item for item in WORLDS["cloud_home"]["instances"])
    folder = tmp_path / "assets"
    folder.mkdir()
    catalog = json.loads((BASE / "assets/household.json").read_text())
    spec = catalog["decorations"]["vessel"]
    spec["surfaces"].append(spec["surfaces"][0])
    (folder / "household.json").write_text(json.dumps(catalog))
    with pytest.raises(ValueError, match="Duplicate optional"):
        scenes.decorations(WORLDS, tmp_path)
    spec["surfaces"] = ["leaves"]
    catalog["decorations"]["unknown"] = spec
    (folder / "household.json").write_text(json.dumps(catalog))
    with pytest.raises(ValueError, match="Unknown decorated asset"):
        scenes.decorations(WORLDS, tmp_path)
