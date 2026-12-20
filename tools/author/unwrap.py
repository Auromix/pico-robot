"""A second set of UVs for irradiance. Mesh order remains stable from Blender to Unreal."""

import argparse
import json
from pathlib import Path

import numpy as np
import xatlas


def unwrap(folder, density, padding):
    geo = json.loads((folder / "geometry.json").read_text())
    arrays = np.load(folder / "geometry.npz")
    group = {}
    sections = [
        s for s in geo["sections"] if s["index"] < 0 and s["material"] not in ("sky", "light")
    ]
    atlas = xatlas.Atlas()
    for section in sections:
        key = section["key"]
        vertices = arrays[key][:, :3]
        # Preserve UV seams in the base layer only.
        pos, original = np.unique(vertices, axis=0, return_inverse=True)
        idx = original.reshape(-1)[arrays[key + "_i"]].astype(np.uint32)
        group[key] = (pos, idx)
        atlas.add_mesh(pos, idx)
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
        light[key] = uv[idx].astype(np.float32)
    from charts import save_chart

    save_chart(folder / "light_uv.npz", sections, arrays, light)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", default="cloud_home")
    parser.add_argument("--density", type=float, default=36)
    parser.add_argument("--padding", type=int, default=4)
    args = parser.parse_args()
    unwrap(Path(__file__).resolve().parents[2] / "dist" / args.scene, args.density, args.padding)
