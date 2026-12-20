"""Original cosmetic inserts for empty sensor links. No fictitious observations or joints."""

from collections import defaultdict

import numpy as np
import trimesh


def unitree_sensors():
    parts = defaultdict(list)
    graphite = (40, 43, 47)
    glass = (22, 30, 38)
    edge = (91, 99, 104)
    bezel = (59, 67, 73)
    steel = (132, 143, 151)

    def column(rgb, r, h, z):
        parts[rgb].append(trimesh.creation.cylinder(r, h, sections=44).apply_translation((0, 0, z)))

    # The origin and orientation are supplied by the URDF. The optical housing
    # extends down from a fixed, inverted installation on the G1.
    column(graphite, 0.03225, 0.0185, -0.006)
    column(glass, 0.0308, 0.0316, 0.0175)
    column(edge, 0.0323, 0.0015, 0.00125)
    column(graphite, 0.0325, 0.0066, 0.0361)
    column(bezel, 0.0288, 0.0045, 0.0414)
    column(glass, 0.0277, 0.0008, 0.044)
    yield "mid360_link", parts

    parts = defaultdict(list)

    def capsule(rgb, w, h, l, x):
        p = []
        for plane in (x - l / 2, x + l / 2):
            for end in (1, -1):
                for a in np.linspace(0.0, np.pi, 16):
                    p.append(
                        [
                            plane,
                            -0.01753 + end * ((w - h) * 0.5 + h * 0.5 * np.sin(a)),
                            h * 0.5 * np.cos(a),
                        ]
                    )
        parts[rgb].append(trimesh.convex.convex_hull(np.array(p)))

    capsule(edge, 0.090, 0.025, 0.022, -0.012)
    capsule(graphite, 0.089, 0.024, 0.002, -0.0007)
    capsule(glass, 0.087, 0.022, 0.001, 0.00065)
    for y, r in [(0.0, 0.0044), (-0.05, 0.0044), (-0.0235, 0.0041), (0.014, 0.0037)]:
        for radius, rgb, x in [
            (r + 0.00085, bezel, 0.00147),
            (r, graphite, 0.00187),
            (0.69 * r, (37, 63, 76), 0.00231),
            (0.32 * r, (20, 22, 32), 0.00265),
        ]:
            parts[rgb].append(
                trimesh.creation.cylinder(radius, 0.0005, sections=20)
                .apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
                .apply_translation((x, y, 0))
            )
        parts[steel].append(
            trimesh.creation.icosphere(1, 0.00051).apply_translation((0.00271, y + 0.001, 0.0016))
        )
    yield "d435_link", parts


def cosmetic_geometry(pack):
    """Attach missing display-only parts by link name. Original meshes take priority."""
    if pack != "unitree_g1":
        return {}
    return {
        name: [(color, trimesh.util.concatenate(groups)) for color, groups in parts.items()]
        for name, parts in unitree_sensors()
    }


# The public visual STL contains the frame of the face but is open between the
# chin and D435. These curves follow horizontal sections of that frame. Values
# in the sketches are millimetres in head_link, conversion to metres is below.
VISOR = (19, 26, 35)
GUIDE = (98, 191, 255)


def visor():
    from scipy.interpolate import CubicSpline, PchipInterpolator

    # z, centreline depth, half width, depth at edge
    keys = np.array(
        [
            (386, 51.6, 11.0, 51.0),
            (390, 52.5, 19.0, 51.2),
            (396, 53.0, 26.0, 51.3),
            (406, 53.3, 32.5, 49.8),
            (418, 53.0, 37.0, 48.0),
            (433, 51.9, 41.0, 45.7),
            (447, 49.9, 43.9, 44.6),
            (455, 47.8, 44.5, 44.4),
            (459, 46.0, 43.0, 44.5),
        ]
    )
    lines = PchipInterpolator(keys[:, 0], keys[:, 1:], axis=0)
    verts = []
    faces = []
    stride = 21
    for j, z in enumerate(np.linspace(386, 459, 21)):
        x, w, edge = lines(z)
        for i, t in enumerate(np.linspace(-1, 1, stride)):
            k = len(verts)
            verts.append((x + (edge - x) * t * t, w * t, z))
            if i * j:
                faces.extend(((k - stride - 1, k - stride, k), (k - stride - 1, k, k - 1)))
    plate = trimesh.Trimesh(np.array(verts) * 0.001, faces, process=False)
    yield VISOR, plate

    def stroke(points, radius, loop=False):
        p = np.array(points)
        if loop:
            p = np.vstack((p, p[0]))
        s = np.cumsum(np.r_[0, np.linalg.norm(np.diff(p, axis=0), axis=1)])
        f = CubicSpline(s, p, bc_type="periodic" if loop else "natural", axis=0)
        path = np.linspace(0, s[-1], 94 if loop else 22, endpoint=not loop)
        verts, tri = [], []
        for i, u in enumerate(path):
            a = f(u, 1)
            a /= np.linalg.norm(a)
            b = np.cross([1.0, 0.0, 0.0], a)
            b /= np.linalg.norm(b)
            c = np.cross(a, b)
            for j in range(8):
                angle = j * np.pi / 4
                verts.append(f(u) + radius * (b * np.cos(angle) + c * np.sin(angle)))
                if i or loop:
                    base = ((i - 1) % len(path)) * 8
                    k = i * 8 + j
                    m = (j + 1) % 8
                    tri.extend(((base + j, base + m, k), (base + m, i * 8 + m, k)))
        return trimesh.Trimesh(np.array(verts) * 0.001, tri, process=False)

    left = [
        (53.6, 0, 385),
        (53.5, 15, 387),
        (52.9, 24, 392),
        (51.9, 33.5, 402),
        (49.6, 39.5, 415),
        (47.2, 44, 432),
        (45.9, 46.6, 449),
        (46.0, 47.5, 461),
        (50.0, 47.3, 467),
        (58.1, 46, 475),
        (65.5, 39, 483),
        (71.3, 27, 488.1),
        (74.0, 13, 490.4),
        (74.5, 0, 491),
    ]
    contour = left + [(x, -y, z) for x, y, z in left[-2:0:-1]]
    accent = [
        (46.7, -34, 458.9),
        (47.2, -23, 459.2),
        (47.6, 0, 459.5),
        (47.2, 23, 459.2),
        (46.7, 34, 458.9),
    ]
    yield GUIDE, trimesh.util.concatenate([stroke(contour, 1.02, True), stroke(accent, 1.37)])
    yield (49, 64, 80), stroke([(x - 1.38, y, z) for x, y, z in contour], 1.57, True)


def finish(pack, link, rgb):
    """Visual coating samples as roughness, metalness and emitted light in [0,1]."""
    value = tuple(rgb)
    if link == "head_link" and pack == "unitree_g1":
        if value == GUIDE:
            return (0.20, 0.04, 1.0)
        if value == VISOR:
            return (0.082, 0.36, 0.0)
        return (0.276, 0.24, 0.0)
    if link in ("d435_link", "mid360_link"):
        return (0.091, 0.34, 0.0) if min(value) < 26 else (0.29, 0.57, 0.0)
    if pack == "galbot_g1" and "head" in link and min(value) < 49:
        return (0.127, 0.26, 0.0)
    if "wheel" in link or "pad" in link:
        return (0.76, 0.0, 0.0)
    if pack == "unitree_g1" and value == (178, 178, 178):
        return (0.314, 0.36, 0.0)
    if min(value) > 178:
        return (0.36, 0.047, 0.0)
    return (0.448, 0.163, 0.0)
