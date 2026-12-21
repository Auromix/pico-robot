"""Pack bed linen in its original cutting pattern, before the fabric folds.

xatlas only sees this geometry during parameterization. The actual folded
surface, both its contact sides and the edge strip are lit in world space.
"""

import json
from collections import defaultdict

import numpy as np

if __package__:
    from .bedlinen import Pattern
else:
    from bedlinen import Pattern


def panels(folder, sections):
    recipe = folder / "forms.json"
    if not recipe.exists() or not (folder / "faces.json").exists():
        return {}
    pieces = defaultdict(list)
    for group, index, item in json.loads(recipe.read_text()):
        if index < 0:
            pieces[group, item["material"]].append(item)
    counts = json.loads((folder / "faces.json").read_text())
    result = defaultdict(list)
    for section in sections:
        key = section["key"]
        forms = pieces[section["group"], section["material"]]
        if not any(f["kind"] in ("duvet", "runner") for f in forms):
            continue
        start = 0
        for form, count in zip(forms, counts[key], strict=True):
            if form["kind"] in ("duvet", "runner"):
                pattern = Pattern(form["size"][0], form["data"][0])
                dims = (pattern.x, pattern.y)
                if form["kind"] == "runner":
                    dims = (pattern.run_x, pattern.run_y)
                n, m = (len(v) - 1 for v in dims)
                if count != 4 * (n * m + n + m):
                    raise ValueError("Unexpected hem topology")
                result[key].append((start, n, m, *dims))
            start += count
    return result


def unroll(positions, faces, ranges):
    """Move only the parameterization copy, preserving the face order."""
    proxy = positions.copy()
    skins = []
    for start, n, m, xs, ys in ranges:
        size = n * m * 2
        for side in range(2):
            sl = slice(start + side * size, start + (side + 1) * size)
            panel = faces[sl].reshape(n, m, 2, 3)
            # Cloth.rect emits the first corner in both triangles. Reverse
            # winding on the lower panel swaps the other two corners.
            a, b, c, d = (0, 1, 2, 2) if not side else (0, 2, 1, 1)
            ids = np.empty((n + 1, m + 1), dtype=int)
            ids[:-1, :-1] = panel[:, :, 0, a]
            ids[-1, :-1] = panel[-1, :, 0, b]
            ids[-1, -1] = panel[-1, -1, 0, c]
            ids[:-1, -1] = panel[:, -1, 1, d]
            if len(np.unique(ids)) != ids.size or not np.array_equal(
                np.sort(ids.ravel()), np.unique(panel)
            ):
                raise ValueError("Missing linen knot")
            proxy[ids, 0] = np.asarray(xs)[:, None]
            proxy[ids, 1] = np.asarray(ys)[None, :]
            proxy[ids, 2] = -0.013 * side
            skins.append((sl, ids.size))
    return proxy, skins
