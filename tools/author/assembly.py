"""Resolve named furniture components without changing the runtime draw groups."""

import json
from collections import defaultdict
from dataclasses import asdict

import numpy as np


def labels(directory, world, sections):
    import home

    counts = json.loads((directory / "faces.json").read_text())
    design = home.build(world["instances"])
    recipe = [(area, i, asdict(form)) for area, i, form in design.parts]
    if json.loads(json.dumps(recipe)) != json.loads((directory / "forms.json").read_text()):
        raise ValueError("Rebuild the current furniture recipe")
    marks = defaultdict(list)
    selected = ""
    for number, (area, index, form) in enumerate(design.parts):
        selected = design.assemblies.get(number, selected)
        if index < 0:
            marks[area, form.material].append(selected)
        elif selected:
            raise ValueError("An assembly overlaps a movable body")
    result = {}
    for row in sections:
        if row["index"] >= 0:
            continue
        key = row["key"]
        if sum(counts[key]) != row["triangles"]:
            raise ValueError("Stale face boundaries")
        names = marks[row["group"], row["material"]]
        result[key] = list(zip(names, counts[key], strict=True))
    return result


def grouped_triangles(directory, world, sections, arrays):
    groups = defaultdict(list)
    for key, spans in labels(directory, world, sections).items():
        if not any(name for name, n in spans):
            continue
        triangles = arrays[key][arrays[key + "_i"], :3]
        start = 0
        for name, length in spans:
            if name:
                groups[name].append(triangles[start : start + length])
            start += length
    return {name: np.concatenate(data) for name, data in groups.items()}


def audit(directory, world, sections, arrays):
    """Run on final triangles, including hems and trim. Requires Blender."""
    from mathutils.bvhtree import BVHTree

    parts = grouped_triangles(directory, world, sections, arrays)
    bounds = {
        name: (float(tri[:, :, 2].min()), float(tri[:, :, 2].max())) for name, tri in parts.items()
    }
    trees = {}

    def tree(name):
        if name not in trees:
            points = parts[name].reshape(-1, 3)
            trees[name] = BVHTree.FromPolygons(
                points.tolist(),
                np.arange(len(points)).reshape(-1, 3).tolist(),
                all_triangles=True,
            )
        return trees[name]

    pairs = [
        ("sectional/throw", "sectional/seat_1"),
        ("sectional/throw", "sectional/base_1"),
        ("side_table/flowers", "side_table/vessel"),
    ]
    pairs.extend(
        (f"{model}/duvet", f"{model}/runner")
        for model in ("primary_bed", "guest_bed", "single_bed")
    )
    pairs.extend(("side_table/vessel", "side_table/book_" + str(i)) for i in (1, 2, 3))
    for a, b in pairs:
        hits = tree(a).overlap(tree(b))
        if hits:
            raise ValueError(f"Intersecting parts {a} and {b}: {len(hits)} triangle pairs")
    # Check contact against the top of the rug backing rather than individual
    # decorative stitches which rise above it. The wood floor is at -0.8 m.
    gaps = {}

    def rests_on(name, height):
        error = (bounds[name][0] - height) * 1000
        if abs(error) > 0.25:
            raise ValueError(f"{name} displaced from support by {error:.4f} mm")
        gaps[name] = round(error, 4)

    for name in ("tree/plant", "lounge_chair/frame", "rug/carpet"):
        rests_on(name, -0.8)
    for name in (
        "side_table/pedestal",
        "floor_lamp/stand",
        "coffee_table/left_pedestal",
        "coffee_table/right_pedestal",
        *(f"sectional/base_{i}" for i in range(1, 5)),
    ):
        rests_on(name, -0.784)
    for model in ("primary_bed", "guest_bed", "single_bed"):
        rests_on(model + "/bedstead", -0.8)
    for name in ["left_pedestal", "right_pedestal"] + [f"dining_chair_{n}" for n in range(1, 7)]:
        rests_on("dining_set/" + name, -0.8)
    rests_on("side_table/vessel", bounds["side_table/top"][1])
    support = "side_table/top"
    for i in range(1, 4):
        name = f"side_table/book_{i}"
        rests_on(name, bounds[support][1])
        support = name
    return {
        "components": len(parts),
        "separation_checks": len(pairs),
        "supported_parts": len(gaps),
        "max_offset_mm": max(map(abs, gaps.values())),
    }
