"""Build the artist-facing Blender file without changing the render batches.

Run in Blender after furniture.py. The bake source stays in dist/cloud_home.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assembly import labels

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "dist/cloud_home"
DEST = ROOT / "dist/Cloud-Home.blend"
REST = "Design coordinates"


def collection(parent, name):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


def make_object(c, name, mesh=None, parent=None, xyz=(0, 0, 0), yaw=0.0):
    ob = bpy.data.objects.new(name, mesh)
    c.objects.link(ob)
    ob.parent = parent
    ob.location = xyz
    ob.rotation_euler.z = yaw
    if mesh is None:
        ob.empty_display_size = 0.13
        ob.empty_display_type = "PLAIN_AXES"
    return ob


def anchored(material):
    # Noise uses the original object coordinates. Keep the grain in place when
    # we centre a mesh on its new pivot, including after it moves or rotates.
    targets = [
        link.to_socket
        for node in material.node_tree.nodes
        if node.type == "TEX_COORD"
        for link in node.outputs["Object"].links
    ]
    if not targets:
        return False
    tree = material.node_tree
    attr = tree.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = REST
    attr.location = (-810, -630)
    for target in targets:
        tree.links.new(attr.outputs["Vector"], target)
    return True


def collect(meta, world, arrays):
    """Map the original corner streams to a single physical instance or part."""
    sections = meta["sections"]
    tagged = labels(DATA, world, sections)
    chunks = defaultdict(list)
    original = {}
    materials = {}
    for row in sections:
        k, group = row["key"], row["group"]
        ob = bpy.data.objects[group + " · " + row["material"]]
        material = ob.data.materials[0]
        materials[material.name] = material
        faces = arrays[k][arrays[k + "_i"]]
        if row["index"] >= 0:
            chunks["object/" + group].append((material.name, faces))
            bpy.data.objects.remove(ob, do_unlink=True)
            continue
        if not any(name for name, size in tagged[k]):
            continue
        start = 0
        for name, size in tagged[k]:
            key = "furniture/" + name if name else k
            chunks[key].append((material.name, faces[start : start + size]))
            start += size
        if k in chunks:
            original[k] = ob
        else:
            bpy.data.objects.remove(ob, do_unlink=True)
    # Keep procedural detail on shared materials, including the wall batches
    # that remain untouched. Each vertex stores its pre-edit coordinates.
    anchored_names = {name for name, material in materials.items() if anchored(material)}
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH" and ob.data.materials[0].name in anchored_names:
            mesh = ob.data
            xyz = np.empty(len(mesh.vertices) * 3, "f")
            mesh.vertices.foreach_get("co", xyz)
            mesh.attributes.new(REST, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", xyz)
    return chunks, original, materials, anchored_names


def make_mesh(name, pieces, materials, anchored_names, center, axes):
    """Rebuild the welded vertices, keeping UVs and normals per face corner."""
    mesh = bpy.data.meshes.new(name)
    ids = {}
    indices = []
    for key, faces in pieces:
        if key not in ids:
            ids[key] = len(ids)
            mesh.materials.append(materials[key])
        indices.extend([ids[key]] * len(faces))
    rows = np.concatenate([f for _, f in pieces]).reshape(-1, 8)
    xyz, remap = np.unique(rows[:, :3], axis=0, return_inverse=True)
    vertices = np.einsum("ni,ij->nj", xyz - center, axes)
    mesh.from_pydata(vertices.tolist(), [], remap.reshape(-1, 3).tolist())
    mesh.polygons.foreach_set("material_index", np.array(indices, "i"))
    mesh.polygons.foreach_set("use_smooth", np.ones(len(indices), dtype=bool))
    layer = mesh.uv_layers.new(name="Surface")
    layer.data.foreach_set("uv", np.ascontiguousarray(rows[:, 6:]).ravel())
    if anchored_names.intersection(ids):
        attr = mesh.attributes.new(REST, "FLOAT_VECTOR", "POINT")
        attr.data.foreach_set("vector", xyz.ravel())
    mesh.update()
    mesh.normals_split_custom_set(np.einsum("ni,ij->nj", rows[:, 3:6], axes).tolist())
    return mesh


def constrain(ob, spec):
    motion = spec["motion"]
    ob.lock_scale = (True,) * 3
    ob.lock_location = (True,) * 3
    if motion == "ball":
        return
    rot = motion == "hinge"
    axis = np.array(spec["axis"])
    slot = int(np.argmax(abs(axis)))
    if motion not in ("hinge", "slide") or abs(axis[slot]) != 1:
        raise ValueError("Expected a principal local joint axis")
    ob.lock_location = tuple(bool(rot or i != slot) for i in range(3))
    ob.lock_rotation = tuple(bool(not rot or i != slot) for i in range(3))
    constraint = ob.constraints.new("LIMIT_ROTATION" if rot else "LIMIT_LOCATION")
    constraint.name = "Travel · " + spec["id"]
    constraint.owner_space = "LOCAL"
    constraint.use_transform_limit = True
    key = "xyz"[slot]
    low, high = sorted(axis[slot] * value for value in spec["limits"])
    if rot:
        setattr(constraint, "use_limit_" + key, True)
    else:
        setattr(constraint, "use_min_" + key, True)
        setattr(constraint, "use_max_" + key, True)
    setattr(constraint, "min_" + key, low)
    setattr(constraint, "max_" + key, high)


def inspect(chunks, frames, total):
    """Check the saved file in its rest pose. Every corner must round-trip."""
    bpy.ops.wm.open_mainfile(filepath=str(DEST), load_ui=False)
    bpy.context.view_layer.update()
    objects = [ob for ob in bpy.context.scene.objects if ob.type == "MESH"]
    count = sum(len(ob.data.polygons) for ob in objects)
    if count != total or any(
        img.users and img.source == "FILE" and not img.packed_file for img in bpy.data.images
    ):
        raise ValueError("Lost surface or unpacked image")
    err = 0.0
    minimum = 1.0
    corners = 0
    if set(frames) != set(chunks):
        raise ValueError("Missing named objects")
    for key, (name, base) in frames.items():
        ob = bpy.data.objects[name]
        mesh = ob.data
        verts = np.empty((len(mesh.vertices), 3), "f")
        idx = np.empty(len(mesh.loops), "i")
        uv = np.empty((len(idx), 2), "f")
        normal = np.empty((len(idx), 3), "f")
        slots = np.empty(len(mesh.polygons), "i")
        mesh.vertices.foreach_get("co", verts.ravel())
        mesh.loops.foreach_get("vertex_index", idx)
        mesh.uv_layers["Surface"].data.foreach_get("uv", uv.ravel())
        mesh.corner_normals.foreach_get("vector", normal.ravel())
        mesh.polygons.foreach_get("material_index", slots)
        frame = np.asarray(base.inverted_safe() @ ob.matrix_world)
        xyz = np.einsum("ni,ji->nj", verts[idx], frame[:3, :3]) + frame[:3, 3]
        start = 0
        for material, triangles in chunks[key]:
            end = start + len(triangles)
            if any(mesh.materials[i].name != material for i in np.unique(slots[start:end])):
                raise ValueError("Material mismatch on " + name)
            sl = slice(start * 3, end * 3)
            rows = triangles.reshape(-1, 8)
            if not np.array_equal(rows[:, 6:], uv[sl]):
                raise ValueError("UV mismatch on " + name)
            drift = np.linalg.norm(xyz[sl] - rows[:, :3], axis=1)
            if not np.isfinite(drift).all() or np.max(drift) > 0.000005:
                raise ValueError(f"Misplaced part {name} by {drift.max()} m")
            err = max(err, float(np.max(drift)))
            dots = np.sum(np.einsum("ni,ji->nj", normal[sl], frame[:3, :3]) * rows[:, 3:6], axis=1)
            if not np.isfinite(dots).all() or np.min(dots) < 0.996:
                raise ValueError(f"Normal mismatch on {name} at {dots.min()}")
            minimum = min(minimum, float(np.min(dots)))
            start = end
            corners += len(rows)
        if start != len(slots):
            raise ValueError("Unexpected faces on " + name)
    print(
        f"ARTIST_FILE {count} triangles, {len(objects)} meshes, {corners} remapped corners, max {err * 1e6:.4f} um, normal dot {minimum:.6f}"
    )


def test_travel(world, frames):
    """Check local joint stops in the saved hierarchy, including rotated cabinets."""
    tests = []
    for spec in world["instances"]:
        if spec["motion"] not in ("hinge", "slide"):
            continue
        name, _ = frames["object/" + spec["id"]]
        tests.append((spec, bpy.data.objects[name]))
    # Work on the reloaded in-memory file only. The release stays at rest.
    for end in (0, 1):
        for spec, ob in tests:
            extra = 0.12 if end else -0.12
            value = Vector(spec["axis"]) * (spec["limits"][end] + extra)
            if spec["motion"] == "hinge":
                ob.rotation_euler = value
            else:
                ob.location = value
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        for spec, ob in tests:
            local = ob.evaluated_get(deps).matrix_local
            goal = Vector(spec["axis"]) * spec["limits"][end]
            expected = Matrix.Identity(4)
            if spec["motion"] == "hinge":
                expected = Matrix.Rotation(spec["limits"][end], 4, Vector(spec["axis"]))
            else:
                expected.translation = goal
            if not np.allclose(np.asarray(local), np.asarray(expected), atol=2e-5):
                raise ValueError("Incorrect motion stop on " + ob.name)
    print("JOINT_STOPS", 2 * len(tests))


def main():
    world = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())["cloud_home"]
    meta = json.loads((DATA / "geometry.json").read_text())
    if meta["fingerprint"] != world["fingerprint"]:
        raise ValueError("Rebuild the authoring pack first")
    models = json.loads((DEST.parent / "Cloud-Home-Furniture/library.json").read_text())["models"]
    bpy.ops.wm.open_mainfile(filepath=str(DATA / "Cloud Home.blend"), load_ui=False)
    scene = bpy.context.scene
    with np.load(DATA / "geometry.npz") as arrays:
        chunks, original, materials, anchored_names = collect(meta, world, arrays)
    frames = {}
    neutral = Matrix.Identity(4)
    eye = np.eye(3)
    zero = np.zeros(3)

    def build(key, name, center=zero, axes=eye):
        return make_mesh(name, chunks[key], materials, anchored_names, center, axes)

    for key, ob in original.items():
        ob.data = build(key, ob.name)
        frames[key] = ob.name, neutral

    kits = collection(scene.collection, "01 · Furniture")
    parts = 0
    for asset, record in models.items():
        spec = record["furniture"]
        title = spec["name"] + " · " + spec["en"]
        folder = collection(kits, title)
        root = make_object(folder, title, xyz=spec["position"], yaw=spec["yaw"])
        root["pico_asset"] = asset
        root["room"] = spec["room"][0]
        root["motion"] = "fixed"
        axes = np.array(Matrix.Rotation(spec["yaw"], 3, "Z"))
        for part in spec["parts"]:
            key = asset + "/" + part
            points = np.concatenate([faces for _, faces in chunks[key]]).reshape(-1, 8)[:, :3]
            xyz = np.einsum("ni,ij->nj", points, axes)
            center = (xyz.max(0) + xyz.min(0)) / 2
            local = center - np.einsum("i,ij->j", spec["position"], axes)
            name = key.removeprefix("furniture/")
            mesh = build(key, name, np.einsum("i,ji->j", center, axes), axes)
            ob = make_object(folder, name, mesh, root, local)
            ob["pico_part"] = part
            frames[key] = ob.name, neutral
            parts += 1

    loose = collection(scene.collection, "02 · Movable")
    mounts = collection(scene.collection, "03 · Mechanisms")
    for index, spec in enumerate(world["instances"]):
        key = "object/" + spec["id"]
        name = spec["name"] + " · " + spec["id"]
        angle = spec["yaw"]
        base = Matrix.Translation(spec["position"]) @ Matrix.Rotation(angle, 4, "Z")
        if spec["motion"] == "free":
            ob = make_object(loose, name, build(key, name), xyz=spec["position"], yaw=angle)
        else:
            pivot = Vector(spec.get("pivot", (0, 0, 0)))
            mount = make_object(mounts, "Joint · " + spec["id"], xyz=base @ pivot, yaw=angle)
            mesh = build(key, name, np.asarray(pivot))
            ob = make_object(mounts, name, mesh, mount)
            constrain(ob, spec)
            ob["axis"] = spec["axis"]
            ob["travel"] = spec["limits"]
        ob["motion_index"] = index
        ob["motion"] = spec["motion"]
        ob["mass_kg"] = spec["mass"]
        ob["pico_asset"] = spec["asset"]
        frames[key] = ob.name, base

    for group in list(bpy.data.collections):
        if group.name.startswith("Physics • ") and not group.objects:
            bpy.data.collections.remove(group)
    # Use an interior view with unobstructed selection. Cameras and lights are
    # still available in the Outliner and render as in the source.
    scene.camera = bpy.data.objects["salon"]
    scene.render.filepath = "//renders/"
    bpy.context.preferences.filepaths.save_version = 0
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                if space.type == "FILE_BROWSER" and space.params:
                    space.params.directory = b"/" * 256
                    space.params.directory = b"//"
                if space.type == "VIEW_3D":
                    space.overlay.show_extras = False
                    space.overlay.show_relationship_lines = False
                    space.overlay.show_floor = False
                    space.shading.color_type = "MATERIAL"
                    space.region_3d.view_perspective = "CAMERA"
                    space.region_3d.view_camera_zoom = 6.5
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(DEST), compress=True, relative_remap=False)
    print(f"EDITABLE {len(models)} assemblies, {parts} parts, {len(world['instances'])} objects")
    inspect(chunks, frames, meta["triangles"])
    test_travel(world, frames)


main()
