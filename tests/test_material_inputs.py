"""Exercise Unreal's map selection outside the editor and the default residence."""

import json
from pathlib import Path

import pytest

from unreal.Tools.material_inputs import plan


def add(root, scene, names, **rules):
    here = root / scene
    for name in names.split():
        group = "pbr" if name.endswith(("_normal", "_rough")) else "textures"
        target = here / group / (name + ".png")
        target.parent.mkdir(exist_ok=True, parents=True)
        target.touch()
    if rules:
        (here / "materials.json").write_text(json.dumps(rules))


def test_lighting_only_and_extra_unregistered_room(tmp_path):
    add(tmp_path, "lab", "interior irradiance")
    add(tmp_path, "spare", "missing_pair_normal")
    assets, defaults = plan(tmp_path, ["lab"])
    assert len(assets) == 2
    assert defaults["colour"] == defaults["irradiance"]
    assert set(defaults) == {"interior", "irradiance", "colour"}
    interior = assets[defaults["interior"]]
    assert not interior.clamp_x and interior.clamp_y
    assert assets[defaults["irradiance"]].clamp_x


def test_two_rooms_may_use_one_texture_name_with_different_settings(tmp_path):
    add(tmp_path, "lab", "interior irradiance cork", clamp=["cork"])
    add(
        tmp_path,
        "loft",
        "interior irradiance cork cork_normal cork_rough supports",
        resize={"cork": [256, 512]},
    )
    assets, defaults = plan(tmp_path, ["loft", "lab"])
    assert len(assets) == 9
    flat = assets["/Game/EnvironmentTextures/lab/cork"]
    assert flat.clamp_x and flat.clamp_y and not flat.resize
    for key in ("cork", "cork_normal", "cork_rough"):
        src = assets["/Game/EnvironmentTextures/loft/" + key]
        assert not src.clamp_x and not src.clamp_y and src.resize == (256, 512)
    assert assets[defaults["normal"]].normal
    assert assets[defaults["rough"]].mask
    assert assets[defaults["supports"]].mask


@pytest.mark.parametrize(
    ("maps", "rules", "error"),
    [
        ("interior", {}, "irradiance"),
        ("interior irradiance oil oil_rough", {}, "Incomplete PBR"),
        ("interior irradiance oil", {"clamp": ["stone"]}, "Unknown base"),
        ("interior irradiance oil", {"resize": {"oil": [383, 256]}}, "power-of-two"),
    ],
)
def test_pack_diagnostics(tmp_path, maps, rules, error):
    add(tmp_path, "shop", maps, **rules)
    with pytest.raises(ValueError, match=error):
        plan(tmp_path, ["shop"])


def test_home_atlases_and_weaves_have_scene_local_rules():
    sources, _ = plan(Path(__file__).resolve().parents[1] / "scenes", ["cloud_home"])
    by_name = {spec.path.stem: spec for spec in sources.values()}
    assert by_name["bindery"].clamp_x
    assert by_name["supports"].mask
    assert by_name["wool_boucle_normal"].resize == (1024, 1024)
    assert not by_name["wool_boucle_normal"].clamp_y
    assert not by_name["wood_floor"].resize
