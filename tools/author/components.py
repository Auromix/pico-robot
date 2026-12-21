"""Export each named child of an assembly as a centred, reusable GLB.

Run python -m tools.author.components after tools.author.furniture. The files
are visual assets. Attaching a loose collider is a separate scene decision.
"""

import argparse
import json
import re
from pathlib import Path

from . import furniture, library, packed

ROOT = furniture.ROOT
LABELS = json.loads(Path(__file__).with_name("part_names.json").read_text())


def titles(name):
    stem = re.sub(r"_\d+$", "", name)
    suffix = name[len(stem) :].replace("_", " ")
    return [title + suffix for title in LABELS.get(stem, (stem, stem))]


def children(folder, asset, spec, nodes, assembly):
    doc, _ = packed.read(assembly)
    sha = furniture.digest(assembly)
    original = doc["nodes"]
    if [child["name"] for child in original[1:]] != list(nodes):
        raise ValueError("Assembly nodes changed")
    for child in original[1:]:
        name = child["name"]
        parent = {
            "asset": "furniture/" + asset,
            "node": name,
            "sha256": sha,
            "translation_y_up_m": child["translation"],
        }
        cn, en = titles(name)
        local = dict(spec, name=cn, en=en)
        key = f"parts/{asset}/{name}"
        raw, section, count = furniture.model_file(
            folder, asset + "-" + name, local, {name: nodes[name]}, parent=parent
        )
        yield (
            key,
            raw,
            {
                "file": f"part-{asset}-{name}.glb",
                "bytes": len(raw),
                "triangles": count,
                "sha256": furniture.digest(raw),
                "furniture": section,
            },
        )


def build(out, assemblies):
    folder = ROOT / "scenes" / furniture.SLUG
    world = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())[furniture.SLUG]
    data = (folder / "model.prscene").read_bytes()
    sha = furniture.digest(data)
    parents = json.loads((assemblies / "library.json").read_text())
    if parents["source_sha256"] != sha:
        raise ValueError("Rebuild the furniture library for this room")
    index = json.loads((folder / "furniture.json").read_text())
    sections = list(library.batches(data, world))
    objects = {}
    out.mkdir(exist_ok=True, parents=True)
    for asset, nodes in furniture.extract(index, sections, sha):
        item = parents["models"]["furniture/" + asset]
        assembly = (assemblies / f"furniture-{asset}.glb").read_bytes()
        if furniture.digest(assembly) != item["sha256"]:
            raise ValueError("Modified furniture file " + asset)
        spec = index["models"][asset]
        count = 0
        for key, raw, record in children(folder, asset, spec, nodes, assembly):
            (out / record["file"]).write_bytes(raw)
            objects[key] = record
            count += record["triangles"]
        if count != item["triangles"]:
            raise ValueError("Missing surface on " + asset)
        print(asset, len(nodes), "parts", count, "triangles", flush=True)
    furniture.archive(out, objects, world, sha)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=ROOT / "dist")
    base = parser.parse_args().folder.resolve()
    build(base / "Cloud-Home-Parts", base / "Cloud-Home-Furniture")
