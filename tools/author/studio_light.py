"""Local preview lighting for editable furniture, stored separately from the GLB.

The first byte at each vertex belongs to the full assembly. The second is
calculated with just that part present. An isolated cushion must not have a
dark patch where another cushion used to touch it.
"""

import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np

from tools.visibility import accessibility

from . import library, packed, supports


def geometry(raw):
    """Read the packed, translated primitives emitted by furniture.model_file."""
    doc, array = packed.read(raw)
    xyz, normals, triangles, parts = [], [], [], []
    count = 0
    for i, node in enumerate(doc["nodes"][1:]):
        if node["mesh"] != i or set(node) != {"name", "mesh", "translation"}:
            raise ValueError("Expected one translated mesh per part")
        first = count
        begin = len(triangles)
        for mesh in doc["meshes"][i]["primitives"]:
            attrs = mesh["attributes"]
            x = array(attrs["POSITION"], "VEC3")
            xyz.append(x + np.asarray(node["translation"], dtype=np.float32))
            normals.append(array(attrs["NORMAL"], "VEC3"))
            triangles.append(array(mesh["indices"], "SCALAR") + count)
            count += len(x)
        parts.append((slice(first, count), slice(begin, len(triangles))))
    return np.vstack(xyz), np.vstack(normals), triangles, parts


def shade(raw, *, samples=144, tile=192):
    vertices, normals, faces, parts = geometry(raw)
    triangles = np.vstack(faces)
    result = np.empty((len(vertices), 2), dtype=np.float32)
    together = accessibility(vertices, normals, triangles, radius=0.32, samples=samples)
    result[:, 0] = together
    if len(parts) == 1:
        result[:, 1] = together
    else:
        for v, f in parts:
            submesh = np.vstack(faces[f]) - v.start
            result[v, 1] = accessibility(
                vertices[v], normals[v], submesh, radius=0.32, samples=samples
            )
    # Use the real support footprint only for the complete freestanding piece.
    points = vertices[:, [0, 2, 1]] * np.array([1, -1, 1], dtype=np.float32)
    points -= (points.min(0) + points.max(0)) * 0.5
    mask = supports.integrate(
        ["full"],
        {"full": points, "full_i": triangles},
        np.ptp(points, axis=0),
        samples,
        tile=tile,
    )
    return np.rint(result.clip(0, 1) * 255).astype("u1"), mask[:, :, 1]


def build(folder):
    manifest = json.loads((folder / "library.json").read_text())
    dest = folder / "preview"
    dest.mkdir(exist_ok=True)
    for item in manifest["models"].values():
        file = folder / item["file"]
        raw = file.read_bytes()
        source = hashlib.sha256(raw).digest()
        if source.hex() != item["sha256"]:
            raise ValueError("Unexpected GLB revision")
        values, mask = shade(raw)
        # An explicit side length lets the viewer validate all payload lengths.
        header = struct.pack("<32sII", source, len(values), len(mask))
        (dest / file.with_suffix(".light").name).write_bytes(
            header + values.tobytes() + mask.tobytes()
        )
        print(
            file.stem,
            len(values),
            "vertices",
            int((values[:, 0] < values[:, 1]).sum()),
            "shaded by neighbours",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=library.ROOT / "dist/Cloud-Home-Furniture")
    build(parser.parse_args().folder)
