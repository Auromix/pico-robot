"""Integrate the occlusion beneath each movable mesh at its resting height.

One optional atlas per scene. All rays are in body space. Moving a book must
never leave a dark rectangle on the original table. The app rotates the result
with the mesh and falls back to a diffuse projection when it tips or rises.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
GRID, TILE, SPAN = 8, 128, 2.11  # shared with contact.hpp


def integrate(parts, arrays, size, rays):
    widths = np.array(size, dtype="f")
    y, x = np.mgrid[:TILE, :TILE].astype("f")
    u = (x + 0.5) / TILE - 0.5
    v = 0.5 - (y + 0.5) / TILE
    points = np.stack((SPAN * u, SPAN * v, np.full_like(u, -0.5)), axis=-1).reshape(-1, 3)
    points *= widths
    # Start just underneath the lowest surface, including the soles of thin feet.
    base = min(arrays[k][:, 2].min() for k in parts)
    points[:, 2] = min(base, -0.5 * widths[2]) - 0.00024
    scene = rtcore_scene.EmbreeScene()
    geometry = [
        TriangleMesh(
            scene,
            np.ascontiguousarray(arrays[k][:, :3], dtype="f"),
            np.ascontiguousarray(arrays[k + "_i"], dtype="i"),
        )
        for k in parts
    ]
    # A cosine-weighted hemisphere, with a decorrelated azimuth per texel.
    i = np.arange(rays, dtype="f") + 0.5
    phi = i * (np.pi * (3 - np.sqrt(5.0)))
    slope = np.sqrt(i / rays)
    directions = np.stack(
        (slope * np.cos(phi), slope * np.sin(phi), np.sqrt(1 - slope * slope)), axis=-1
    ).astype("f")
    azimuth = np.random.default_rng(1217).uniform(0, 2 * np.pi, len(points)).astype("f")
    visibility = np.zeros(len(points), dtype="f")
    scale = float(max(0.016, np.sqrt(widths[0] * widths[1])))
    for start in range(0, len(points), 1024):
        rows = slice(start, start + 1024)
        c = np.cos(azimuth[rows])[:, None]
        s = np.sin(azimuth[rows])[:, None]
        d = np.broadcast_to(directions, (len(c), rays, 3)).copy()
        d[:, :, 0] = directions[:, 0] * c - directions[:, 1] * s
        d[:, :, 1] = directions[:, 0] * s + directions[:, 1] * c
        distances = scene.run(
            np.repeat(points[rows], rays, axis=0),
            d.reshape(-1, 3),
            dists=2.0 * scale,
            query="DISTANCE",
        )
        contribution = np.maximum(0.0, 1.0 - distances / (2.0 * scale))
        visibility[rows] = contribution.reshape(-1, rays).mean(axis=1)
    del geometry
    # A narrow guard band prevents islands bleeding at the first mip levels.
    edge = np.clip((0.47 - np.maximum(abs(u), abs(v))) * 7.5, 0, 1)
    mask = visibility.reshape(TILE, TILE) * edge * edge * (3 - 2 * edge)
    if not np.isfinite(mask).all() or mask.max() < 0.05:
        raise ValueError("Invalid resting shadow")
    return np.rint(255 * np.clip(mask, 0, 1)).astype("u1")


def build(slug, rays=256):
    folder = ROOT / "dist" / slug
    scene = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())[slug]
    meta = json.loads((folder / "geometry.json").read_text())
    if scene["fingerprint"] != meta["fingerprint"] or len(scene["instances"]) > GRID * GRID:
        raise ValueError("Incompatible scene")
    arrays = np.load(folder / "geometry.npz")
    pixels = np.zeros((TILE * GRID, TILE * GRID), dtype="u1")
    count = 0
    for index, item in enumerate(scene["instances"]):
        if item["motion"] != "free":
            continue
        keys = [s["key"] for s in meta["sections"] if s["index"] == index]
        mask = integrate(keys, arrays, item["size"], rays)
        row, col = divmod(index, GRID)
        pixels[row * TILE : (row + 1) * TILE, col * TILE : (col + 1) * TILE] = mask
        count += 1
    path = ROOT / "scenes" / slug / "textures/supports.png"
    Image.fromarray(np.repeat(pixels[:, :, None], 3, axis=2)).save(path)
    print(slug, count, "resting shadows", rays, "rays per sample", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", default="cloud_home")
    parser.add_argument("--rays", default=256, type=int)
    args = parser.parse_args()
    build(args.scene, args.rays)
