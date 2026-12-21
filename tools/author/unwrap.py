"""A second set of UVs for irradiance. Mesh order remains stable from Blender to Unreal."""

import argparse
import json
from pathlib import Path

import numpy as np
import xatlas
from cloth_charts import panels, unroll
from turned import revolutions, unfold
from welts import inherit_uv


def unwrap(folder, density, padding):
    geo = json.loads((folder / "geometry.json").read_text())
    arrays = np.load(folder / "geometry.npz")
    group = {}
    sections = [
        s for s in geo["sections"] if s["index"] < 0 and s["material"] not in ("sky", "light")
    ]
    flat = panels(folder, sections)
    turned = revolutions(folder, sections)
    checks = {}
    atlas = xatlas.Atlas()
    for section in sections:
        if section.get("light_from"):
            continue
        key = section["key"]
        vertices = arrays[key][:, :3]
        # Preserve UV seams in the base layer only.
        pos, original = np.unique(vertices, axis=0, return_inverse=True)
        idx = original.reshape(-1)[arrays[key + "_i"]].astype(np.uint32)
        # Prioritise soft goods that are visible at arm's length. This only
        # changes chart density. The renderer still samples one 4K lightmap.
        weight = 1.0
        if section["group"] == "Sectional" and section["material"] in (
            "boucle",
            "twine",
            "olive",
            "check",
            "rust",
            "linen",
            "slate",
            "copper",
            "bone",
        ):
            weight = 3.35
        fabric = section["material"]
        if section["group"] in ("Guest", "Suite", "Playroom"):
            if fabric in ("ivory", "forest", "indigo", "ochre", "linen"):
                weight = 1.95
            elif fabric in ("sand", "piping"):
                weight = 2.25
        if section["group"] == "Reading":
            # Give a curved glazed surface a continuous gradient and allow
            # enough samples across each side of the cupped, translucent rays.
            weight = {
                "terra": 8.0,
                "clay": 6.0,
                "petal": 19.0,
                "pollen": 19.0,
                "honey": 9.0,
                "stem": 5.5,
                "sage": 6.0,
                "barkleaf": 6.0,
                "leather": 3.2,
                "leather_dark": 3.2,
                "bindery": 4.5,
                "stone": 3.0,
            }.get(fabric, weight)
        if section["group"] == "Sectional" and fabric in ("copper", "bone"):
            weight = 8.0
        if key in flat:
            pos, checks[key] = unroll(pos, idx, flat[key])
        if key in turned:
            pos, idx, checks[key] = unfold(pos, idx, turned[key])
        group[key] = (pos, idx)
        atlas.add_mesh(pos * weight, idx)
    pack = xatlas.PackOptions()
    pack.padding = padding
    pack.bilinear = True
    pack.texels_per_unit = density
    pack.max_chart_size = 1100
    chart = xatlas.ChartOptions()
    chart.max_iterations = 1
    chart.normal_deviation_weight = 2.5
    print("Unwrapping", len(sections), "sections", flush=True)
    atlas.generate(chart_options=chart, pack_options=pack)
    print(
        "Atlases",
        atlas.atlas_count,
        atlas.width,
        atlas.height,
        "density",
        atlas.texels_per_unit,
        flush=True,
    )
    if atlas.atlas_count != 1 or not atlas.width or not atlas.height:
        raise RuntimeError("Cannot pack UVs")
    dims = (int(atlas.width), int(atlas.height))
    light = {"dimensions": np.array(dims)}
    for i, key in enumerate(group):
        vm, idx, uv = atlas[i]
        pos, tri = group[key]
        if not np.array_equal(vm[idx], tri):
            raise ValueError("Unexpected index order in " + key)
        if not np.isfinite(uv).all():
            raise ValueError("Invalid UVs")
        for subset, count in checks.get(key, []):
            if len(np.unique(idx[subset])) != count:
                raise ValueError("An unrolled panel still contains chart seams in " + key)
        light[key] = uv[idx].astype(np.float32)
    by_material = {(s["group"], s["material"]): s["key"] for s in sections}
    for item in sections:
        if item.get("light_from"):
            panel = by_material[item["group"], item["light_from"]]
            cord = item["key"]
            light[cord] = inherit_uv(
                arrays[panel],
                arrays[panel + "_i"],
                light[panel],
                arrays[cord],
                arrays[cord + "_i"],
                item.get("cord_radius", 0.00245),
            )
            print("Attached", len(light[cord]), "welt faces to", panel, flush=True)
    from charts import save_chart

    save_chart(folder / "light_uv.npz", sections, arrays, light)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", default="cloud_home")
    parser.add_argument("--density", type=float, default=36)
    parser.add_argument("--padding", type=int, default=4)
    args = parser.parse_args()
    unwrap(
        Path(__file__).resolve().parents[2] / "dist" / args.scene,
        args.density,
        args.padding,
    )
