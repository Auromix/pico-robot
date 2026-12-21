"""Extract independently editable furniture from the app's fixed draw batches.

The checked-in face index is enough for a normal export. Rebuild it only when
compiling the Blender recipe. There is no geometric guessing at zone boundaries.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np

if __package__:
    from . import library
else:
    import library

ROOT = library.ROOT
SLUG = "cloud_home"
MODELS = {
    "sectional": ("羊毛转角沙发", "Wool sectional", 0.0),
    "lounge_chair": ("胡桃木皮革休闲椅", "Walnut sling chair", 2.078),
    "coffee_table": ("洞石双柱茶几", "Travertine coffee table", 0.0),
    "side_table": ("花器与圆边几", "Side table with flowers", 0.0),
    "floor_lamp": ("亚麻落地灯", "Linen floor lamp", 0.0),
    "tree": ("落地阔叶盆栽", "Broadleaf planter", 0.0),
    "rug": ("流苏编织地毯", "Bound wool rug", 0.0),
    "dining_set": ("橡木餐桌与六把餐椅", "Oak dining set", 0.0),
    "primary_bed": ("松绿色亚麻双人床", "Pine linen bed", 0.0),
    "guest_bed": ("靛蓝条纹双人床", "Indigo guest bed", math.pi),
    "single_bed": ("赭黄亚麻单人床", "Ochre single bed", math.pi),
}
ROOMS = {
    "dining_set": ("餐厅", "Dining room"),
    "primary_bed": ("主卧", "Main bedroom"),
    "guest_bed": ("客卧", "Guest room"),
    "single_bed": ("儿童房", "Children's room"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def compile_index(world, sections, sha):
    """Reconcile the authored components with the final optimized triangle order."""
    from assembly import labels
    from export import batch

    raw = ROOT / "dist" / SLUG
    geometry = json.loads((raw / "geometry.json").read_text())
    arrays = np.load(raw / "geometry.npz")
    marked = labels(raw, world, geometry["sections"])
    groups = defaultdict(list)
    for section in geometry["sections"]:
        groups[batch(section)].append(section)
    models = {
        key: {
            "name": title,
            "en": label,
            "yaw": angle,
            "room": ROOMS.get(key, ("客厅", "Living room")),
            "ranges": [],
        }
        for key, (title, label, angle) in MODELS.items()
    }
    for serial, ((index, _, material), rows) in enumerate(sorted(groups.items())):
        if index != -1:
            continue
        item, draw = sections[serial]
        if item != index or (material or "plain") != draw.surface:
            raise ValueError("Recompile the furniture batch order")
        offset = 0
        for row in rows:
            key = row["key"]
            blocks = marked[key]
            if any(tag for tag, _ in blocks):
                points = arrays[key][arrays[key + "_i"], :3]
                actual = draw.vertices["p"][draw.faces[offset : offset + len(points)]]
                if not np.array_equal(actual, points):
                    raise ValueError("Room mesh has changed " + key)
            for tag, length in blocks:
                if tag:
                    asset, node = tag.split("/")
                    spans = models[asset]["ranges"]
                    if (
                        spans
                        and spans[-1][0] == serial
                        and spans[-1][1] + spans[-1][2] == offset
                        and spans[-1][3] == node
                    ):
                        spans[-1][2] += length
                    else:
                        spans.append([serial, offset, length, node])
                offset += length
        if len(draw.faces) != offset:
            raise ValueError("Unindexed triangles")
    return {"scene": SLUG, "source_sha256": sha, "models": models}


def extract(index, sections, sha):
    if index["source_sha256"] != sha or index["scene"] != SLUG:
        raise ValueError("Furniture index does not match the scene mesh")
    claimed = {}
    for asset, spec in index["models"].items():
        if not library.IDENT.fullmatch(asset) or not spec["ranges"]:
            raise ValueError("Unbound furniture asset")
        nodes = defaultdict(list)
        for serial, first, length, node in spec["ranges"]:
            if not library.IDENT.fullmatch(node) or not 0 <= serial < len(sections):
                raise ValueError("Invalid component reference")
            item, draw = sections[serial]
            if item != -1 or first < 0 or length <= 0 or first + length > len(draw.faces):
                raise ValueError("Invalid furniture range")
            if serial not in claimed:
                claimed[serial] = np.zeros(len(draw.faces), dtype=bool)
            region = claimed[serial][first : first + length]
            if region.any():
                raise ValueError("Furniture faces are shared")
            region[:] = True
            faces = draw.faces[first : first + length]
            used, f = np.unique(faces.ravel(), return_inverse=True)
            nodes[node].append(
                library.Section(
                    draw.surface,
                    draw.gain,
                    draw.vertices[used].copy(),
                    f.reshape(-1, 3),
                )
            )
        yield asset, nodes


def y_up(point):
    return [float(point[0]), float(point[2]), -float(point[1])]


def without_lightmap(part):
    """Keep only surface splits when taking a model out of its original room.

    A room UV cut duplicates vertices. Reweld identical surface corners before
    tangents are calculated, even when a new bake moved the cut. Preserve the
    authored triangle order and the original draw section.
    """
    data = part.vertices.copy()
    data["uv"][:, 2:] = 0
    # np.unique returns a lexicographic order. Order by first triangle use
    # instead, so changing the atlas index cannot reorder the exported file.
    corners = part.faces.ravel()
    _, first, inverse = np.unique(data[corners], return_index=True, return_inverse=True)
    order = np.argsort(first)
    lookup = np.empty(len(order), dtype=np.uint32)
    lookup[order] = np.arange(len(order))
    return library.Section(
        part.surface,
        part.gain,
        data[corners[first[order]]],
        lookup[inverse].reshape(-1, 3),
    )


def model_file(folder, asset, spec, nodes, *, parent=None):
    # Recover a natural front view for the chair. Keep the nodes in the same
    # coordinate system as the assembly so a child can be removed or repositioned.
    yaw = spec["yaw"]
    c, s = math.cos(yaw), math.sin(yaw)
    turn = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    points = np.vstack([p.vertices["p"] for group in nodes.values() for p in group]) @ turn
    size = np.ptp(points, axis=0)
    origin = (points.max(0) + points.min(0)) * 0.5
    if parent is None:
        origin[2] = points[:, 2].min()
    elif list(nodes) != [parent["node"]]:
        raise ValueError("Export one centred part from its original parent")
    position = origin @ turn.T
    details = {
        "name": spec["name"],
        "en": spec["en"],
        "room": spec.get("room", ["客厅", "Living room"]),
        "motion": "fixed",
        "size": size.round(7).tolist(),
        "position": position.round(7).tolist(),
        "yaw": yaw,
        "parts": list(nodes),
    }
    if parent is not None:
        # Preserve the assembly's child pivot. Grounding every loose mesh
        # individually would make it impossible to swap one in place.
        details.update(parent=parent, pivot="center")
    output = library.ObjectFile(folder, asset, {})
    root = {
        "name": asset,
        "children": [],
        "extras": {"picoRobot": {"metres": True, "stationFrame": "Z_UP", "furniture": details}},
    }
    output.doc["nodes"] = [root]
    output.doc["meshes"] = []
    triangles = 0
    for name, group in nodes.items():
        output.primitives = []
        xyz = np.vstack([p.vertices["p"] for p in group]) @ turn
        center = (xyz.min(0) + xyz.max(0)) * 0.5
        for original in group:
            part = without_lightmap(original)
            v = part.vertices
            v["p"] = v["p"] @ turn - center
            v["n"] = np.rint(v["n"] @ turn).clip(-127, 127)
            # Fixed geometry stores a room lightmap UV in the second channel.
            # A free object's accessibility calculation has no meaning here.
            output.append(part, cavity=False)
            triangles += len(part.faces)
        root["children"].append(len(output.doc["nodes"]))
        output.doc["nodes"].append(
            {
                "name": name,
                "mesh": len(output.doc["meshes"]),
                "translation": y_up(center - origin),
            }
        )
        output.doc["meshes"].append({"name": name, "primitives": output.primitives})
    return output.serialize(), details, triangles


def build(out, rebuild):
    folder = ROOT / "scenes" / SLUG
    world = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())[SLUG]
    source = (folder / "model.prscene").read_bytes()
    sha = digest(source)
    sections = list(library.batches(source, world))
    path = folder / "furniture.json"
    if rebuild:
        index = compile_index(world, sections, sha)
        path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n")
    else:
        index = json.loads(path.read_text())
    out.mkdir(parents=True, exist_ok=True)
    objects = {}
    for asset, nodes in extract(index, sections, sha):
        raw, info, triangles = model_file(folder, asset, index["models"][asset], nodes)
        name = f"furniture-{asset}.glb"
        (out / name).write_bytes(raw)
        objects[f"furniture/{asset}"] = {
            "file": name,
            "triangles": triangles,
            "sha256": digest(raw),
            "bytes": len(raw),
            "furniture": info,
        }
        print(asset, len(nodes), "nodes", triangles, "triangles", len(raw), flush=True)
    archive(out, objects, world, sha)


def archive(out, objects, world, sha):
    manifest = {
        "scene": SLUG,
        "fingerprint": world["fingerprint"],
        "source_sha256": sha,
        "units": "m",
        "model_axes": "Y up",
        "station_axes": "Z up",
        "models": objects,
    }
    (out / "library.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    with zipfile.ZipFile(out.with_suffix(".zip"), "w") as bundle:
        additions = [
            "LICENSE",
            "NOTICE.md",
            "tools/author/maps.lock.json",
            "docs/objects.md",
        ]
        files = [(ROOT, name) for name in additions]
        files += [(out, record["file"]) for record in objects.values()]
        for base, name in [*files, (out, "library.json")]:
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            bundle.writestr(entry, (base / name).read_bytes(), zipfile.ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--index", action="store_true", help="Recompile the authored triangle ranges"
    )
    parser.add_argument("--out", type=Path, default=ROOT / "dist/Cloud-Home-Furniture")
    options = parser.parse_args()
    build(options.out.resolve(), options.index)
