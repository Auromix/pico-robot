"""Publish the static collisions and the Blender authoring recipe."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import home

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scenes


def build():
    directory = scenes.ROOT / "scenes/cloud_home"
    source = scenes.read_specs(directory)
    design = home.build(source["instances"])
    path = directory / "collision.json"
    body = "[\n" + ",\n".join("  " + json.dumps(scenes.stable(x)) for x in design.solid) + "\n]\n"
    if "--check" in sys.argv:
        if path.read_text() != body:
            raise RuntimeError("Regenerate collision.json")
        return
    path.write_text(body)
    out = scenes.ROOT / "dist" / "cloud_home"
    out.mkdir(exist_ok=True, parents=True)
    recipe = [(group, index, asdict(s)) for group, index, s in design.parts]
    (out / "forms.json").write_text(json.dumps(recipe))
    print(f"{len(recipe)} parts, {len(design.solid)} static colliders.")


if __name__ == "__main__":
    build()
