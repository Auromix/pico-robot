"""Keep lightmap corners associated with the correct triangle across Blender runs."""

import hashlib

import numpy as np
from palette import COLOURS, TEXTURES, physical, texture


def signature(sections, geometry):
    digest = hashlib.sha256()
    for section in sections:
        name = section["material"]
        tex = texture(name)
        k = section["key"]
        digest.update(
            repr(
                (
                    section["group"],
                    k,
                    name,
                    COLOURS[name],
                    physical(name),
                    tex,
                    TEXTURES.get(tex),
                    section.get("light_from"),
                    section.get("cord_radius"),
                )
            ).encode()
        )
        digest.update(geometry[k].tobytes())
    return np.frombuffer(digest.digest(), dtype=np.uint8)


def save_chart(path, sections, geometry, chart):
    # The Blender triangulator may emit the exact same triangles in a different order.
    chart["signature"] = signature(sections, geometry)
    for section in sections:
        key = section["key"]
        chart[key + "_faces"] = geometry[key + "_i"]
    np.savez(path, **chart)


def reindex(before, after, values):
    if before.shape != after.shape or values.shape != after.shape + (2,):
        raise ValueError("Geometry and lightmap dimensions differ")
    if np.array_equal(before, after):
        return values
    # Include winding and the first corner. Refuse a changed or flipped face.
    old, new = np.lexsort(before.T), np.lexsort(after.T)
    if not np.array_equal(before[old], after[new]):
        raise ValueError("Static triangles changed. Rebuild UVs and bake lighting.")
    aligned = np.empty_like(values)
    aligned[new] = values[old]
    return aligned


def read_chart(folder, meta, geometry):
    sections = [
        s for s in meta["sections"] if s["index"] < 0 and s["material"] not in ("sky", "light")
    ]
    with np.load(folder / "light_uv.npz") as chart:
        if "signature" not in chart or not np.array_equal(
            chart["signature"], signature(sections, geometry)
        ):
            raise ValueError("Stale static lightmap. Unwrap and bake this scene again.")
        result = {"dimensions": chart["dimensions"]}
        for section in sections:
            k = section["key"]
            result[k] = reindex(chart[k + "_faces"], geometry[k + "_i"], chart[k])
        return result
