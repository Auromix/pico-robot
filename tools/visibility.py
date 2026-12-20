"""Bake short-range ambient accessibility in a moving part's own frame.

Nothing here sees a neighbouring body. Contacts can separate in the simulator
without leaving their shadows painted into the wood or the robot.
"""

from __future__ import annotations

import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh


def accessibility(points, normals, triangles, *, radius=None, samples=72):
    vertices = np.ascontiguousarray(points, dtype=np.float32)
    triangles = np.ascontiguousarray(triangles, dtype=np.int32)
    if triangles.ndim != 2 or triangles.shape[1] != 3 or vertices.shape != normals.shape:
        raise ValueError("Expected positions and normals per vertex, three indices per face")
    if (
        not len(vertices)
        or not len(triangles)
        or triangles.min() < 0
        or triangles.max() >= len(vertices)
    ):
        raise ValueError("Invalid visibility geometry")
    tree = rtcore_scene.EmbreeScene()
    mesh = TriangleMesh(tree, vertices, triangles)
    span = max(0.005, float(np.linalg.norm(np.ptp(vertices, axis=0))))
    radius = radius or np.clip(0.35 * span, 0.008, 0.238)
    # A small push prevents self-intersections on faceted, curved surfaces.
    push = float(np.clip(span * 0.00073, 0.00007, 0.00065))
    unit = np.asarray(normals, np.float32)
    unit = unit / np.maximum(1.0e-7, np.linalg.norm(unit, axis=1, keepdims=True))
    directions = np.eye(3, dtype=np.float32)[np.argmin(np.abs(unit), axis=1)]
    u = np.cross(unit, directions)
    u /= np.maximum(1.0e-7, np.linalg.norm(u, axis=1, keepdims=True))
    v = np.cross(unit, u)
    # Deterministic cosine-weighted spiral. No per-vertex random noise on seams.
    i = np.arange(samples, dtype=np.float32) + 0.5
    phi = i * (np.pi * (3 - np.sqrt(5)))
    r = np.sqrt(i / samples)
    basis = np.asarray([r * np.cos(phi), r * np.sin(phi), np.sqrt(1 - r * r)], dtype=np.float32).T
    frames = np.stack((u, v, unit), axis=1)
    result = np.empty(len(vertices), dtype=np.float32)
    centers = vertices + unit * push
    for start in range(0, len(vertices), 3072):
        sel = slice(start, start + 3072)
        origin = np.repeat(centers[sel], samples, axis=0)
        rays = (basis @ frames[sel]).reshape(-1, 3)
        hit = tree.run(origin, rays, dists=float(radius), query="DISTANCE")
        falloff = np.square(np.clip(1 - hit / radius, 0, 1))
        result[sel] = 1.0 - falloff.reshape(-1, samples).mean(axis=1)
    del mesh
    if not np.isfinite(result).all():
        raise ValueError("Non-finite accessibility")
    return result
