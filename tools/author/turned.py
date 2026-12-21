"""Surface and lightmap coordinates for turned stone and ceramic objects."""

import json
from collections import defaultdict

import numpy as np


def distance(profile):
    sections = np.diff(profile, axis=0)
    return np.r_[0.0, np.linalg.norm(sections, axis=1).cumsum()]


def stone_net(profile):
    """Walk the grain from the top centre around the eased edge.

    A thin slab folds back at the hidden underside. A deep bowl has two
    radial panels meeting at the widest ring. The polar caps stay finite
    and a vertical wall receives as much grain as a horizontal one.
    """
    radius, z = np.asarray(profile).T
    if radius[0] or radius[-1] or min(radius[1:-1]) <= 0:
        raise ValueError("Expected an axis at both ends of a stone profile")
    span = distance(profile)
    if np.ptp(z) < radius.max() * 0.25:
        split = 1
        outer = span[-1] - span
        rim = outer[split]
        base = span * rim / span[split]
    else:
        split = int(radius.argmax())
        base = span * radius[split] / span[split]
        outer = (span[-1] - span) * radius[split] / (span[-1] - span[split])
    arc = np.where(np.arange(len(span)) <= split, base, outer)
    return split, np.divide(arc, radius, out=np.ones_like(arc), where=radius > 0)


def revolutions(folder, sections):
    recipe = folder / "forms.json"
    if not recipe.exists() or not (folder / "faces.json").exists():
        return {}
    pieces = defaultdict(list)
    for group, index, form in json.loads(recipe.read_text()):
        if index < 0:
            pieces[group, form["material"]].append(form)
    counts = json.loads((folder / "faces.json").read_text())
    result = defaultdict(list)
    for section in sections:
        key, material = section["key"], section["material"]
        if section["group"] != "Reading" or material not in {"terra", "stone", "nut"}:
            continue
        start = 0
        for form, count in zip(pieces["Reading", material], counts[key], strict=True):
            if form["kind"] == "lathe":
                result[key].append((slice(start, start + count), form))
            start += count
    return result


def flatten(corners, form):
    """Parameterize a copy. The rendered mesh retains every original corner."""
    if any(form["rotation"]):
        raise ValueError("Expected an upright turned object")
    profile, n = form["data"]
    path = np.asarray(profile)
    xyz = corners - form["center"]
    x, y, z = xyz.transpose(2, 0, 1)
    p = np.stack((np.hypot(x, y), z), axis=-1)
    gap = np.linalg.norm(p[..., None, :] - path, axis=-1)
    if gap.min(axis=2).max() > 2e-6:
        raise ValueError("Mesh no longer matches its profile")
    rows = gap.argmin(axis=2)
    if not (np.ptp(rows, axis=1) == 1).all():
        raise ValueError("Unexpected triangle on turned object")
    angle = np.arctan2(y, x)
    index = np.rint(angle * (n / (2 * np.pi))).astype(int)
    # Generate a common ring for the two cap centres, including the poles.
    phase = index * (2 * np.pi / n)
    radial = path[:, 0]
    if form["material"] == "stone":
        cut, scale = stone_net(path)
        radius = (radial * scale)[rows]
        mask = rows.max(axis=1) > cut
        cap = np.broadcast_to(mask[:, None], rows.shape)
        proxy = np.stack((radius * np.cos(phase), radius * np.sin(phase), cap), axis=-1)
        # Canonicalize both sides of the -pi/pi angle discontinuity.
        seam = index % n == n // 2
        if n % 2 == 0:
            proxy[..., 1][seam] = 0
        return proxy, [mask, ~mask]

    # Keep a single chart from the foot across the shoulder, rim and
    # inner wall. Place its only longitudinal seam towards the back wall.
    along = distance(path)
    sleeve = (rows.min(axis=1) > 0) & (rows.max(axis=1) < len(path) - 1)
    s = (index - round(n / 8)) % n
    wrap = np.ptp(s, axis=1) == n - 1
    s[wrap[:, None] & (s == 0)] = n
    strip = np.stack((s * (2 * np.pi * radial.max() / n), along[rows], np.zeros_like(x)), axis=-1)
    cap = ~sleeve
    strip[cap] = xyz[cap]
    strip[cap, :, 2] = np.where(rows[cap].max(axis=1) <= 1, 1.0, 2.0)[:, None]
    return strip, [sleeve]


def unfold(positions, faces, ranges):
    """Return a vertex table for xatlas in the exact source face order."""
    corners = positions[faces].copy()
    checks = []
    for i, (selection, form) in enumerate(ranges):
        net, panels = flatten(corners[selection], form)
        # Use a separate plane for each disconnected set of panels.
        net[..., 2] += 5 * (i + 1)
        corners[selection] = net
        for panel in panels:
            indexes = np.flatnonzero(panel) + selection.start
            checks.append(indexes)
    pos, reverse = np.unique(corners.reshape(-1, 3), axis=0, return_inverse=True)
    tri = reverse.reshape(faces.shape).astype(np.uint32)
    return pos, tri, [(ids, len(np.unique(tri[ids]))) for ids in checks]
