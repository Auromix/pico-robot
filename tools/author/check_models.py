"""Compare the distributed GLBs against the triangles used by Unreal.

Run python -m tools.author.check_models --parts after exporting all three libraries.
This checks our own archive format, including material and pivot conventions.
Use the Khronos validator separately for general glTF conformance.
"""

import argparse
import copy
import json
import math
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from . import furniture, library, packed


def surfaces(sections):
    for section in sections:
        v = section.vertices
        keys = np.column_stack((v["color"], v["rough"]))[section.faces[:, 0]]
        for key in np.unique(keys, axis=0):
            yield (
                section.surface + "-" + key.tobytes().hex(),
                v[section.faces[(keys == key).all(axis=1)]],
            )


def compare(data, entry, groups):
    """Check every triangle corner after undoing the exported placement."""
    doc, array = packed.read(data)
    nodes = doc["nodes"]
    root = nodes[0]
    info = root["extras"]["picoRobot"]
    fixed = "furniture" in entry
    field = "furniture" if fixed else "physics"
    placement = entry[field] if fixed else {}
    if info.get("furniture" if fixed else "asset") != entry[field] or not info["metres"]:
        raise ValueError("GLB metadata mismatch")
    if any(key in root for key in ("rotation", "translation", "scale", "matrix")):
        raise ValueError("Unexpected transform on model root")
    if fixed:
        nodes = nodes[1:]
        if root["children"] != list(range(1, len(groups) + 1)) or placement["parts"] != list(
            groups
        ):
            raise ValueError("Assembly tree mismatch")
    yaw = placement.get("yaw", 0)
    c, s = math.cos(yaw), math.sin(yaw)
    turn = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])
    origin = np.asarray(placement.get("position", [0, 0, 0]))

    def restore(values):
        # glTF's local +Y is up, local -Z is the station's +Y.
        return values[..., [0, 2, 1]] * [1, -1, 1] @ turn

    triangles = 0
    drift = angle = 0.0
    for i, (node, name) in enumerate(zip(nodes, groups, strict=True)):
        if (node["name"], node["mesh"]) != (name, i) or (
            fixed and set(node) != {"name", "translation", "mesh"}
        ):
            raise ValueError("Unexpected part or pivot")
        offset = np.array(node.get("translation", [0, 0, 0]))
        if placement.get("parent") and np.max(abs(offset)) > 1e-7:
            raise ValueError("Loose furniture part must keep its original local origin")
        meshes = doc["meshes"][i]["primitives"]
        for prim, (material, ref) in zip(meshes, surfaces(groups[name]), strict=True):
            attrs = prim["attributes"]
            idx = array(prim["indices"], "SCALAR")
            mat = doc["materials"][prim["material"]]
            if mat["name"] != material or idx.shape != ref.shape:
                raise ValueError(f"{name} has a different material or triangle count")
            points = restore(array(attrs["POSITION"], "VEC3")[idx] + offset) + origin
            normals = restore(array(attrs["NORMAL"], "VEC3")[idx])
            n = ref["n"].astype(float)
            n /= np.linalg.norm(n, axis=2, keepdims=True)
            distances = np.linalg.norm(points - ref["p"], axis=2)
            degrees = np.degrees(np.arccos(np.sum(normals * n, axis=2).clip(-1, 1)))
            if not np.all(distances <= 3e-6) or not np.all(degrees <= 1):
                raise ValueError(f"{name} changed position, winding or shading normal")
            drift = max(drift, float(distances.max()))
            angle = max(angle, float(degrees.max()))
            if "baseColorTexture" in mat["pbrMetallicRoughness"]:
                uv = array(attrs["TEXCOORD_0"], "VEC2")[idx]
                if not np.array_equal(uv, ref["uv"][:, :, :2]):
                    raise ValueError(f"{name} changed UVs")
            if fixed and "COLOR_0" in attrs:
                raise ValueError("Baked room coordinates leaked into furniture vertex colour")
            triangles += len(idx)
    if triangles != entry["triangles"]:
        raise ValueError("Incomplete model")
    return triangles, drift, angle


def mesh_signature(data, doc, node):
    """Resolve all local indices to compare a component to its assembled mesh.

    Two visually different materials can have identical labels and UVs. Compare
    the binding, image bytes, tangents and material scalars as well. Offsets and
    indices naturally change when exporting just one mesh.
    """
    payload = memoryview(data)[-doc["buffers"][0]["byteLength"] :]

    def blob(obj):
        view = doc["bufferViews"][obj["bufferView"]]
        start = view["byteOffset"]
        end = start + view["byteLength"]
        if view["buffer"] != 0 or not 0 <= start < end <= len(payload):
            raise ValueError("Invalid embedded buffer range")
        return dict(obj, bufferView=furniture.digest(payload[start:end]))

    def attribute(idx):
        return blob(doc["accessors"][idx])

    def material(idx):
        entry = copy.deepcopy(doc["materials"][idx])
        for group in (entry, entry["pbrMetallicRoughness"]):
            for name, ref in group.items():
                if name.endswith("Texture"):
                    source = doc["textures"][ref["index"]]
                    image = blob(doc["images"][source["source"]])
                    ref["index"] = dict(source, source=image)
        return entry

    return [
        dict(
            p,
            attributes={key: attribute(idx) for key, idx in p["attributes"].items()},
            indices=attribute(p["indices"]),
            material=material(p["material"]),
        )
        for p in doc["meshes"][node["mesh"]]["primitives"]
    ]


def component_sources(path):
    # Keep the exact local pivot from the complete model. A station-space
    # reconstruction alone would miss a stale relative pose on a child.
    expected = {}
    with ZipFile(path) as pack:
        catalog = json.loads(pack.read("library.json"))
        for name, record in catalog["models"].items():
            data = pack.read(record["file"])
            doc, _ = packed.read(data)
            for child in doc["nodes"][1:]:
                key = name.replace("furniture/", "parts/") + "/" + child["name"]
                placement = {
                    "asset": name,
                    "node": child["name"],
                    "sha256": record["sha256"],
                    "translation_y_up_m": child["translation"],
                }
                expected[key] = placement, mesh_signature(data, doc, child)
    return expected


def audit(path, world, source, fixed, *, components=False):
    raw = (source / "model.prscene").read_bytes()
    if fixed:
        idx = json.loads((source / "furniture.json").read_text())
        parts = furniture.extract(idx, list(library.batches(raw, world)), furniture.digest(raw))
        if components:
            parents = component_sources(path.with_name("Cloud-Home-Furniture.zip"))
            expected = {
                f"parts/{name}/{node}": {node: group}
                for name, groups in parts
                for node, group in groups.items()
            }
        else:
            expected = {"furniture/" + name: groups for name, groups in parts}
    else:
        objects = library.group_instances(world, library.unpack(raw, world))
        expected = {name: {name: group} for name, (_, group, _) in objects.items()}

    with ZipFile(path) as pack:
        index = json.loads(pack.read("library.json"))
        entries = index["models"]
        if index["fingerprint"] != world["fingerprint"] or entries.keys() != expected.keys():
            raise ValueError("Different scene or model set")
        if fixed and index["source_sha256"] != furniture.digest(raw):
            raise ValueError("Stale assembly boundaries")
        count = 0
        drift = degrees = 0.0
        for name, entry in entries.items():
            if not fixed:
                spec, _, ids = objects[name]
                if entry["instances"] != ids or entry["physics"] != spec:
                    raise ValueError(f"{name} has inconsistent physics or instance IDs")
            if components:
                info = entry["furniture"]
                parent, signature = parents[name]
                if info.get("parent") != parent or info.get("pivot") != "center":
                    raise ValueError("Component has a different parent or pivot")
            data = pack.read(entry["file"])
            if len(data) != entry["bytes"] or furniture.digest(data) != entry["sha256"]:
                raise ValueError(f"{name} differs from its manifest")
            if components:
                doc, _ = packed.read(data)
                if mesh_signature(data, doc, doc["nodes"][1]) != signature:
                    raise ValueError(f"{name} changed mesh attributes, images or material settings")
            triangles, d, a = compare(data, entry, expected[name])
            count += triangles
            drift = max(drift, d)
            degrees = max(degrees, a)
        print(
            f"{path.name} · {len(entries)} models · {count} triangles · "
            f"max drift {drift * 1e6:.4f} µm · max normal difference {degrees:.4f}°"
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, default=library.ROOT / "dist")
    p.add_argument("--parts", action="store_true", help="Include all standalone furniture parts")
    args = p.parse_args()
    dest = args.folder
    world = json.loads((library.ROOT / "host/pico_robot/worlds.json").read_text())[furniture.SLUG]
    scene = library.ROOT / "scenes" / furniture.SLUG
    audit(dest / "Cloud-Home-Objects.zip", world, scene, False)
    audit(dest / "Cloud-Home-Furniture.zip", world, scene, True)
    if args.parts:
        audit(dest / "Cloud-Home-Parts.zip", world, scene, True, components=True)
