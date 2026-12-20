"""First-order RGB irradiance and local sun visibility for independently moving meshes.

Bounce light comes from the finished linear Cycles lightmap. Trace against static
geometry only. In the runtime the grid is sampled per rigid body, never per pixel.
"""

import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
from lighting import fixtures
from palette import COLOURS, linear

ROOT = Path(__file__).resolve().parents[2]


def samples(count):
    i = np.arange(count, dtype=np.float32) + 0.5
    z = i * 2 / count - 1
    t = i * (math.pi * (3.0 - math.sqrt(5.0)))
    r = np.sqrt(1.0 - z * z)
    return np.stack((r * np.cos(t), r * np.sin(t), z), axis=1)


def scene_data(folder):
    meta = json.loads((folder / "geometry.json").read_text())
    from charts import read_chart

    vertices = np.load(folder / "geometry.npz")
    uv = read_chart(folder, meta, vertices)
    faces, chart, colors = [], [], []
    for s in meta["sections"]:
        if s["index"] >= 0 or s["material"] in ("sky", "light"):
            continue
        k = s["key"]
        idx = vertices[k + "_i"]
        faces.append(vertices[k][:, :3][idx])
        chart.append(uv[k])
        shade = linear(COLOURS[s["material"]])
        if s["material"] == "art":
            shade = (0.34, 0.28, 0.19)
        colors.append(np.broadcast_to(shade, (len(idx), 3)))
    tree = EmbreeScene()
    mesh = TriangleMesh(tree, np.ascontiguousarray(np.vstack(faces), dtype=np.float32))
    return tree, mesh, np.vstack(chart), np.vstack(colors).astype("f"), meta["fingerprint"]


def irradiance(tree, chart, colors, bake, centers, directions):
    ray_count = len(directions)
    result = np.zeros((len(centers), 5, 3), np.float32)
    sky = np.array([0.694, 0.824, 1.0], np.float32) * 0.71
    # Cosine convolution of the first two bands of real spherical harmonics.
    coeff = np.column_stack((np.ones(ray_count), 2 * directions)).astype("f") / ray_count
    for start in range(0, len(centers), 512):
        sl = slice(start, start + 512)
        origins = np.repeat(centers[sl], ray_count, axis=0)
        rays = np.tile(directions, (len(centers[sl]), 1))
        hit = tree.run(origins, rays, output=1)
        tri = hit["primID"]
        ids = tri >= 0
        pixel = tri[ids]
        bary = chart[pixel]
        texcoord = (
            bary[:, 0]
            + hit["u"][ids, None] * (bary[:, 1] - bary[:, 0])
            + hit["v"][ids, None] * (bary[:, 2] - bary[:, 0])
        )
        x, y = np.clip(texcoord * bake.shape[0], 0, bake.shape[0] - 1).astype(np.int32).T
        incoming = np.empty_like(rays)
        incoming[ids] = colors[pixel] * bake[y, x, :3]
        incoming[~ids] = sky
        np.clip(incoming, 0, 5, out=incoming)
        result[sl, :4] = coeff.T @ incoming.reshape(-1, ray_count, 3)

    def source(name, loc, target, energy, size, colour, kind="AREA", height=0):
        p = np.asarray(loc, dtype="f")
        aim = p - np.asarray(target, dtype="f")
        aim /= np.linalg.norm(aim)
        if kind == "SUN":
            # Encoded separately to retain a crisp terminator when a link turns.
            outside = tree.run(centers, np.tile(aim, (len(centers), 1))) < 0
            result[outside, 4] = aim * energy / math.pi
            return
        direct = p - centers
        dist = np.linalg.norm(direct, axis=1)
        direct /= np.maximum(1.0e-5, dist[:, None])
        k = (direct * aim).sum(axis=1)
        mask = (k > 0) & (dist < 7)
        ds = dist[mask]
        vec = direct[mask]
        visible = tree.run(centers[mask], vec, dists=np.maximum(0.003, ds - 0.02)) < 0
        spread = max(0.044, (size * height if height else size * size) * 0.31)
        power = energy * k[mask] * visible / ((ds * ds + spread) * math.pi**2)
        light = power[:, None] * np.array(colour, dtype=np.float32)
        result[mask, 0] += light * 0.25
        result[mask, 1:4] += vec[:, :, None] * light[:, None, :] * 0.5

    fixtures(source)
    return result


def build(slug, spacing, rays, preview=False):
    folder = ROOT / "dist" / slug
    scene = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())[slug]
    low, high = np.array(scene["bounds"], dtype="f").reshape(2, 3)
    low += 0.053
    high -= 0.053
    grid = np.ceil((high - low) / spacing).astype("i") + 1
    if not (np.all(grid >= 2) and np.prod(grid.astype(float)) <= 250000):
        raise ValueError("Increase grid spacing")
    step = (high - low) / (grid - 1)
    points = (np.indices(tuple(grid[::-1]))[::-1].reshape(3, -1).T * step + low).astype("f")
    tree, mesh, chart, colors, fingerprint = scene_data(folder)
    if fingerprint != scene["fingerprint"]:
        raise ValueError("Rebuild the scene before its ambient volume")
    light = np.load(folder / "filtered.npy", mmap_mode="r")
    if (
        not preview
        and (folder / "filtered.npy").stat().st_mtime < (folder / "light_uv.npz").stat().st_mtime
    ):
        raise ValueError("Bake and denoise lighting after the current unwrap")
    if preview:
        light = np.full((32, 32, 4), 0.55, dtype=np.float32)
    result = irradiance(tree, chart, colors, light, points, samples(rays))
    del mesh
    if not np.isfinite(result).all():
        raise ValueError("Invalid probes")
    print(slug, grid, len(points), np.percentile(result[:, 0], [1, 25, 50, 75, 95, 99]))
    for item in scene["instances"][:3]:
        p = item["position"]
        print(item["id"], result[np.argmin(np.linalg.norm(points - p, axis=1))].round(2).tolist())
    if preview:
        return
    with (ROOT / "scenes" / slug / "field.prlight").open("wb") as f:
        f.write(struct.pack("<4s24s3I6f", b"PRL2", fingerprint.encode("ascii"), *grid, *low, *step))
        f.write(np.rint(np.clip(result, -7.999, 7.999) * 4096).astype("<i2").tobytes())


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--scene", default="cloud_home")
    p.add_argument("--spacing", type=float, default=0.23)
    p.add_argument("--rays", type=int, default=256)
    p.add_argument("--preview", action="store_true")
    a = p.parse_args()
    build(a.scene, a.spacing, a.rays, a.preview)
