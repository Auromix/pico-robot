"""Transfer diffuse lighting from a sewn panel to its sub-texel piping."""

from itertools import product

import numpy as np


def inherit_uv(cloth, faces, charts, cord, trim, radius=0.00245):
    """A segment must follow a *real* panel edge, including at lightmap cuts.

    Select the more upward-facing of the two neighbouring triangles. Transfer
    both endpoints from that one UV island, never interpolate across a cut.
    A detached cord or a changed panel topology is an authoring error.
    """
    vertices, corners = np.unique(cloth[:, :3], axis=0, return_inverse=True)
    indices = corners.reshape(-1)[faces]
    if charts.shape != indices.shape + (2,) or radius <= 0:
        raise ValueError("Invalid seam chart")
    # Select by the *known* strand radius. A fold in an adjacent cushion
    # may sit a fraction of a millimetre closer than the actual centreline.
    cell_size = radius * 2
    boxes = {}
    for i, cell in enumerate(np.floor(vertices / cell_size).astype(int).tolist()):
        boxes.setdefault(tuple(cell), []).append(i)

    matched = []
    offsets = tuple(product((-1, 0, 1), repeat=3))
    for point in cord[:, :3]:
        x, y, z = np.floor(point / cell_size).astype(int).tolist()
        nearby = [v for a, b, c in offsets for v in boxes.get((x + a, y + b, z + c), ())]
        if not nearby:
            raise ValueError("No cloth vertex under seam")
        diff = vertices[nearby] - point
        d = np.sum(diff * diff, axis=1)
        residual = np.abs(np.sqrt(d) - radius)
        closest = int(np.argmin(residual))
        if residual[closest] > 0.000005:
            raise ValueError("Detached piping")
        matched.append(nearby[closest])

    links = np.asarray(matched, dtype=np.int32)[trim]
    pairs = np.column_stack((links.min(axis=1), links.max(axis=1)))
    if not np.all((links == pairs[:, 0, None]) | (links == pairs[:, 1, None])) or np.any(
        pairs[:, 0] == pairs[:, 1]
    ):
        raise ValueError("Piping must follow one cloth edge per triangle")
    desired = set(map(tuple, pairs.tolist()))
    triangles = vertices[indices]
    n = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    upward = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-12)
    found = {}
    # Ascending order lets the brighter side of the panel win, even if a
    # seam runs along the boundary of a UV island.
    for i in np.argsort(upward, kind="stable"):
        row = indices[i]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if row[a] > row[b]:
                a, b = b, a
            key = (int(row[a]), int(row[b]))
            if key in desired:
                found[key] = charts[i, a], charts[i, b]
    if missing := desired.difference(found):
        raise ValueError(f"Piping crosses {len(missing)} unconnected edges")
    uv = np.asarray([found[tuple(p)] for p in pairs])
    return np.where((links == pairs[:, 0, None])[:, :, None], uv[:, 0, None], uv[:, 1, None])
