"""Mobile visual mesh compiler. All vertex positions remain in link coordinates (metres)."""

from __future__ import annotations

import struct
from collections import defaultdict

import fast_simplification
import numpy as np
import trimesh

from ..visibility import accessibility

VERTEX = np.dtype(
    [
        ("p", "<u2", (3,)),
        ("n", "i1", (3,)),
        ("rgb", "u1", (3,)),
        ("visibility", "u1"),
        ("finish", "3u1"),
    ]
)


def parts(link):
    groups = defaultdict(list)
    for source, transform, rgb in link.sources:
        model = trimesh.load_scene(source, process=False)
        for geometry in model.dump():
            if not isinstance(geometry, trimesh.Trimesh) or not len(geometry.faces):
                continue
            c = rgb
            if c is None:
                material = getattr(geometry.visual, "material", None)
                base = getattr(material, "baseColorFactor", None)
                # glTF baseColorFactor is linear. Convert once to the renderer's sRGB input.
                if base is not None:
                    c = (np.asarray(base[:3], float) / 255.0) ** (1 / 2.2)
                else:
                    c = np.array([0.8, 0.83, 0.86])
            c = tuple(np.clip(np.round(np.asarray(c) * 255), 22, 249).astype(int))
            geometry.apply_transform(transform)
            groups[c].append(geometry)
    for color, meshes in groups.items():
        group = trimesh.util.concatenate(meshes)
        group.merge_vertices(merge_tex=True, merge_norm=True)
        group.update_faces(group.nondegenerate_faces())
        group.remove_unreferenced_vertices()
        if len(group.faces) > 0:
            yield color, group


def simplify(g, goal):
    # Decimate by component and material, preserving small accent geometry.
    if len(g.faces) > goal * 1.08:
        p, i = fast_simplification.simplify(
            np.array(g.vertices), np.array(g.faces), target_count=goal, agg=5
        )
        if len(i) > 4:
            g = trimesh.Trimesh(p, i, process=True)
    return trimesh.graph.smooth_shade(g, angle=np.radians(48))


def pack_geometry(links, path, budget):
    from .detail import cosmetic_geometry, finish, visor

    cosmetics = cosmetic_geometry(path.stem)
    meshes = []
    for index, link in enumerate(links.values()):
        if not link.sources and link.name not in cosmetics:
            continue
        groups = list(parts(link)) if link.sources else cosmetics[link.name]
        if path.stem == "unitree_g1" and link.name == "head_link":
            groups.extend(visor())
        if not groups:
            raise ValueError(f"Empty visual {link.name}")
        for color, g in groups:
            size = max(float(np.linalg.norm(g.extents)), 0.02)
            weight = size**0.85 * min(1.0, (len(g.faces) / 3000) ** 0.5)
            meshes.append((index, color, g, weight))
    total = sum(e[-1] for e in meshes)
    groups = defaultdict(list)
    for index, color, g, weight in meshes:
        mesh = simplify(g, max(64, int(weight * budget / total)))
        groups[index].append((mesh, color))
    vertices = triangles = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as out:
        out.write(struct.pack("<4sI", b"PRM3", len(groups)))
        for link, group in groups.items():
            positions = []
            normals = []
            colors = []
            finishes = []
            indices = []
            start = 0
            for g, rgb in group:
                positions.append(g.vertices)
                normals.append(g.vertex_normals)
                colors.append(np.tile(np.asarray(rgb, dtype="u1"), (len(g.vertices), 1)))
                values = finish(path.stem, list(links.values())[link].name, rgb)
                finishes.append(
                    np.tile(np.rint(np.asarray(values) * 255).astype("u1"), (len(g.vertices), 1))
                )
                indices.append(g.faces + start)
                start += len(g.vertices)
            p = np.vstack(positions)
            n = np.vstack(normals)
            lo = p.min(0)
            span = np.maximum(p.max(0) - lo, 1e-8)
            if len(p) >= 65536 or not np.isfinite(p).all() or not np.isfinite(n).all():
                raise ValueError("Invalid mesh bounds")
            a = np.empty(len(p), dtype=VERTEX)
            a["p"] = np.rint((p - lo) / span * 65535)
            a["n"] = np.rint(n * 127).clip(-127, 127)
            a["rgb"] = np.vstack(colors)
            a["finish"] = np.vstack(finishes)
            idx = np.vstack(indices).astype("<u2")
            a["visibility"] = np.rint(255 * accessibility(p, n, idx))
            out.write(struct.pack("<3I6f", link, len(a), idx.size, *lo, *span))
            out.write(a.tobytes())
            out.write(idx.tobytes())
            vertices += len(p)
            triangles += len(idx)
    print(
        path.name,
        "links",
        len(groups),
        "vertices",
        vertices,
        "triangles",
        triangles,
        "bytes",
        path.stat().st_size,
    )
