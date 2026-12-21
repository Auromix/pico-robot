"""Assemble render batches from original Blender meshes with two independent UV sets."""

import argparse
import json
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from palette import COLOURS, TEXTURES, linear, physical, texture

VERTEX = np.dtype([("p", "<3f"), ("n", "3i1"), ("rough", "u1"), ("uv", "<4f"), ("color", "4u1")])
assert VERTEX.itemsize == 36
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from visibility import accessibility


def item_visibility(sections, arrays):
    items = defaultdict(list)
    for section in sections:
        if section["index"] >= 0:
            items[section["index"]].append(section["key"])
    result = {}
    for keys in items.values():
        counts = np.cumsum([0] + [len(arrays[k]) for k in keys])
        points = np.vstack([arrays[k] for k in keys])
        faces = np.vstack([arrays[k + "_i"] + counts[i] for i, k in enumerate(keys)])
        values = accessibility(points[:, :3], points[:, 3:6], faces)
        for i, k in enumerate(keys):
            result[k] = values[counts[i] : counts[i + 1]]
    return result


def batch(section):
    # Keep each private room independently cullable through a doorway.
    # Hall trim spans the whole shell. The open kitchen shares the dining view.
    buckets = (
        ("Shell", "Foyer"),
        ("Skyline",),
        ("Living", "Coffee", "Sectional"),
        ("Kitchen", "Dining"),
        ("Bath", "Dressing"),
        ("Suite",),
        ("Guest",),
        ("Library",),
        ("Playroom",),
        ("Reading",),
        ("Laundry",),
    )
    zone = next((i for i, group in enumerate(buckets) if section["group"] in group), len(buckets))
    material = section["material"]
    key = (
        material
        if material in ("print", "art", "bindery", "dressing", "sky", "light")
        else texture(material)
    )
    return section["index"], zone if section["index"] < 0 else 0, key


def assemble(slug):
    out = ROOT / "dist" / slug
    base = ROOT / "scenes" / slug
    world = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())[slug]
    meta = json.loads((out / "geometry.json").read_text())
    if world["fingerprint"] != meta["fingerprint"]:
        raise ValueError("Rebuild geometry for updated scene")
    arrays = np.load(out / "geometry.npz")
    from charts import read_chart

    uv = read_chart(out, meta, arrays)
    openness = item_visibility(meta["sections"], arrays)
    groups = defaultdict(list)
    sizes = Counter()
    for section in meta["sections"]:
        key, material = section["key"], section["material"]
        verts, idx = arrays[key], arrays[key + "_i"]
        if section["index"] < 0 and material not in ("sky", "light"):
            light = uv[key]
            pairs = np.column_stack((idx.reshape(-1), light.reshape(-1, 2)))
            pairs, indices = np.unique(pairs, axis=0, return_inverse=True)
            verts = verts[pairs[:, 0].astype(int)]
            light = pairs[:, 1:]
            idx = indices.reshape(-1, 3)
        else:
            light = np.zeros((len(verts), 2))
            if key in openness:
                light[:, 0] = openness[key]
        if not np.isfinite(verts).all() or not np.isfinite(light).all():
            raise ValueError(key)
        if np.min(light) < 0 or np.max(light) > 1:
            raise ValueError("UV chart out of range")
        norms = np.linalg.norm(verts[:, 3:6], axis=1)
        if np.max(np.abs(norms - 1)) > 0.002:
            raise ValueError("Check vertex normals in " + key)
        v = np.empty(len(verts), VERTEX)
        rough, metal = physical(material)
        v["p"] = verts[:, :3]
        v["n"] = np.rint(verts[:, 3:6] * 127)
        v["rough"] = round(255 * rough)
        v["uv"] = np.column_stack((verts[:, 6], 1 - verts[:, 7], light[:, 0], 1 - light[:, 1]))
        v["color"] = [*bytes.fromhex(COLOURS[material]), round(255 * metal)]
        groups[batch(section)].append((v, idx))
        sizes[section["index"]] += len(idx)
    if set(sizes) != set(range(-1, len(world["instances"]))):
        raise ValueError("Incomplete visual binding")
    triangle_count = vertex_count = 0
    with (base / "model.prscene").open("wb") as dest:
        dest.write(
            struct.pack("<4s24sI", b"PRS1", meta["fingerprint"].encode("ascii"), len(groups))
        )
        for (index, bucket, key), parts in sorted(groups.items()):
            vertices = np.concatenate([v for v, _ in parts])
            n = 0
            buffers = []
            for v, idx in parts:
                buffers.append(idx + n)
                n += len(v)
            indices = np.concatenate(buffers).astype("<u4").reshape(-1)
            tex = key or "plain"
            if len(tex) >= 32 or not tex.isascii():
                raise ValueError(tex)
            kind = 2 if key in ("sky", "light") else int(index >= 0)
            _, value, contrast = TEXTURES.get(key, (1.0, "ffffff", 1.0))
            gain = [contrast / x for x in linear(value)]
            dest.write(
                struct.pack(
                    "<iIII32s4f",
                    index,
                    bucket,
                    kind,
                    len(vertices),
                    tex.encode("ascii"),
                    *gain,
                    1 - contrast,
                )
            )
            dest.write(struct.pack("<I", len(indices)))
            dest.write(vertices.tobytes())
            dest.write(indices.tobytes())
            triangle_count += len(indices) // 3
            vertex_count += len(vertices)
    assert triangle_count == meta["triangles"]
    print(
        slug,
        meta["fingerprint"],
        len(groups),
        "sections",
        vertex_count,
        "vertices",
        triangle_count,
        "triangles",
        (base / "model.prscene").stat().st_size,
        "bytes",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", default="cloud_home")
    assemble(parser.parse_args().scene)
