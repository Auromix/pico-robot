"""Photograph the shipped GLBs in Blender. The renderer does not read the master.

The stage follows the model's physical size so the incoming power per square
metre and effective lens angle remain comparable. No prop is rescaled or retouched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review import configure

ROOT = Path(__file__).resolve().parents[2]
# Camera azimuth from the front and inclination above the floor, in degrees.
ANGLES = {
    "sectional": (-27, 19),
    "dining_set": (34, 24),
    "primary_bed": (-33, 28),
    "guest_bed": (29, 24),
    "single_bed": (-30, 30),
    "coffee_table": (31, 20),
    "lounge_chair": (30, 18),
    "floor_lamp": (-34, 13),
    "side_table": (29, 16),
    "rug": (30, 42),
    "tree": (-21, 12),
    "camera": (26, 19),
    "teapot": (19, 22),
    "train": (29, 22),
    "book": (22, 50),
    "folio": (-20, 55),
    "remote": (28, 54),
    "drawer": (30, 31),
    "bowl": (27, 37),
    "cup": (24, 26),
    "clock": (-23, 13),
    "orange": (-24, 30),
    "tea": (21, 30),
    "plant": (-18, 13),
    "fridge": (-39, 12),
    "knob": (28, 29),
    "switch": (-24, 20),
    "washer": (33, 12),
    "ball": (-25, 14),
    "stool": (26, 14),
    "hamper": (27, 23),
    "grinder": (30, 13),
    "vessel": (-22, 14),
    "bottle": (28, 14),
    "wash": (30, 14),
    "can": (10, 14),
    "diffuser": (15, 14),
}


# Components keep the assembly's pivot and orientation. A side or rear
# elevation reveals the folded straps and cable better than the front.
PART_ANGLES = {
    "book": (67, 55),
    "sleep_pillow": (24, 29),
    "flowers": (-18, 18),
    "vessel": (20, 18),
    "switch": (30, 14),
    "stand": (-30, 13),
    "sling": (148, 19),
    "frame": (-148, 26),
    "back": (145, 23),
    "shade": (24, 22),
    "left_arm": (-40, 29),
    "right_arm": (40, 29),
    "top": (22, 37),
    "slab": (-26, 31),
    "throw": (-42, 29),
    "runner": (30, 32),
    "duvet": (-34, 35),
    "carpet": (-28, 45),
    "plant": (-21, 12),
    "cable": (36, 57),
    "headboard": (-32, 16),
    "mattress": (28, 32),
    "dining_chair": (-32, 20),
    "bedstead": (31, 34),
    "seat": (-37, 31),
    "backrest": (-23, 15),
    "base": (36, 24),
}


def load_object(scene, path, record):
    if (
        path.name != record["file"]
        or hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]
    ):
        raise ValueError("Object checksum mismatch")
    old = set(scene.objects)
    result = bpy.ops.import_scene.gltf(
        filepath=str(path), import_pack_images=True, merge_vertices=False
    )
    if result != {"FINISHED"}:
        raise ValueError("Failed to load " + path.name)
    bpy.context.view_layer.update()
    added = set(scene.objects) - old
    meshes = [obj for obj in added if obj.type == "MESH"]
    points = []
    triangles = 0
    for obj in meshes:
        vertices = np.empty((len(obj.data.vertices), 3), "f")
        obj.data.vertices.foreach_get("co", vertices.ravel())
        mat = np.array(obj.matrix_world)
        points.append(np.einsum("ij,kj->ik", vertices, mat[:3, :3]) + mat[:3, 3])
        obj.data.calc_loop_triangles()
        triangles += len(obj.data.loop_triangles)
    xyz = np.concatenate(points)
    if triangles != record["triangles"] or not np.isfinite(xyz).all():
        raise ValueError("Broken geometry in " + path.name)
    physics = record.get("physics")
    if "furniture" in record:
        asset = record["furniture"]
        if asset.get("parent"):
            # Loose exports are centred exactly like the original child node.
            aligned = np.allclose(xyz.min(0) + xyz.max(0), 0.0, atol=1e-5)
        else:
            aligned = abs(xyz[:, 2].min()) <= 1e-5
        if not aligned or not np.allclose(np.ptp(xyz, axis=0), asset["size"], atol=1e-5):
            raise ValueError(f"Furniture frame mismatch in {path.name}")
        if not set(asset["parts"]) <= {ob.name for ob in added}:
            raise ValueError("Lost editable nodes " + path.name)
    elif physics.get("motion", "free") == "free":
        gap = float(xyz[:, 2].min() + physics["size"][2] * 0.5)
        if abs(gap) > 0.00025:
            raise ValueError(f"Support offset {gap} in " + path.name)
    return added, xyz


def frame(scene, xyz, key, component=False):
    lo, hi = xyz.min(0), xyz.max(0)
    size = float(np.max(hi - lo))
    middle = Vector((lo + hi) * 0.5)
    table = PART_ANGLES if component else ANGLES
    stem = re.sub(r"_\d+$", "", key) if component else key
    angles = table.get(stem, (26, 21))
    a, b = map(math.radians, angles)
    direction = Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b)))
    data = bpy.data.cameras.new("Studio portrait")
    data.lens = 78
    data.sensor_width = 36
    data.sensor_fit = "HORIZONTAL"
    data.clip_start = size * 0.025
    data.clip_end = size * 300
    camera = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    rotation = (-direction).to_track_quat("-Z", "Y")
    camera.rotation_euler = rotation.to_euler()
    frame = np.einsum("ij,jk->ik", xyz - np.array(middle), np.array(rotation.to_matrix()))
    tangent = data.sensor_width / data.lens * 0.5
    scale = scene.render.resolution_y / scene.render.resolution_x
    # Fit real vertices, including handles and stems. Recenter in image space.
    fill = 0.855 if component or key in {"sectional", "rug", "dining_set"} else 0.78
    distance = float(
        np.max(
            frame[:, 2]
            + np.maximum(abs(frame[:, 0]) / fill, abs(frame[:, 1]) / (scale * (fill - 0.01)))
            / tangent
        )
    )
    uv = frame[:, :2] / (distance - frame[:, 2, None])
    shift = np.mean([uv.min(0), uv.max(0)], axis=0) / (2 * tangent)
    data.shift_x = float(shift[0])
    data.shift_y = float(shift[1]) + 0.008
    camera.location = middle + direction * distance
    objects = [camera]

    def source(name, position, w, h, power, color):
        lamp = bpy.data.lights.new(name, "AREA")
        lamp.shape = "RECTANGLE"
        lamp.size = size * w
        lamp.size_y = size * h
        lamp.energy = power * size * size
        lamp.color = color
        emitter = bpy.data.objects.new(name, lamp)
        scene.collection.objects.link(emitter)
        emitter.location = middle + Vector(position) * size
        emitter.rotation_euler = (middle - emitter.location).to_track_quat("-Z", "Y").to_euler()
        objects.append(emitter)

    source("North window", (-1.53, -1.24, 1.52), 1.55, 2.20, 118, (1.0, 0.927, 0.839))
    source("Top silk", (0.8, 0.98, 2.34), 1.87, 1.03, 84, (0.972, 0.984, 1.0))
    source("Strip", (1.48, 0.37, 0.824), 0.34, 1.73, 33, (0.835, 0.904, 1.0))
    source("Page", (0.23, -1.77, 0.58), 1.24, 0.47, 18, (1, 0.956, 0.862))
    bpy.ops.mesh.primitive_plane_add(
        size=400 * size, location=(middle.x, middle.y, lo[2] - 0.0000001)
    )
    seamless = bpy.context.object
    seamless.name = "Warm paper"
    stock = bpy.data.materials.new("Warm grey card")
    stock.use_nodes = True
    bsdf = stock.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.38, 0.363, 0.342, 1)
    bsdf.inputs["Roughness"].default_value = 0.82
    seamless.data.materials.append(stock)
    objects.append(seamless)
    return objects, angles


def photograph(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    configure(scene, args)
    scene.render.resolution_y = round(args.width * 0.8)
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.quality = 96
    scene.render.use_persistent_data = False
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.18
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.sample_clamp_indirect = 10
    scene.cycles.use_denoising = True
    scene.world = bpy.data.worlds.new("Off-white bounce")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (
        0.24,
        0.25,
        0.27,
        1,
    )
    manifest = json.loads((args.folder / "library.json").read_text())
    output = args.folder / "preview"
    output.mkdir(exist_ok=True)
    report = {}
    wanted = set(args.only)
    models = manifest["models"]
    keys = {ident.split("/")[-1] for ident in models}
    unknown = wanted - keys - set(models)
    if unknown:
        raise ValueError(f"Unknown assets: {sorted(unknown)}")
    selected = {k for k in models if k in wanted or k.split("/")[-1] in wanted}
    for ident, record in models.items():
        key = ident.split("/")[-1]
        if selected and ident not in selected:
            continue
        path = args.folder / record["file"]
        target = output / (path.stem + ".jpg")
        rendered, xyz = load_object(scene, path, record)
        report[ident] = {
            "sha256": record["sha256"],
            "size_m": np.ptp(xyz, axis=0).round(7).tolist(),
            "bounds_m": [xyz.min(0).round(7).tolist(), xyz.max(0).round(7).tolist()],
        }
        component = "parent" in record.get("furniture", {})
        scene.view_settings.exposure = -0.47 if "furniture" in record else -0.18
        accessories, angles = frame(scene, xyz, key, component)
        report[ident]["view_deg"] = angles
        scene.render.filepath = str(target)
        bpy.ops.render.render(write_still=True)
        report[ident]["image"] = str(target.relative_to(args.folder))
        report[ident]["image_sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
        print("OBJECT_PORTRAIT", ident, report[ident]["size_m"], flush=True)
        for obj in [*rendered, *accessories]:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.orphans_purge(do_recursive=True)
    if not report or (selected and len(report) != len(selected)):
        raise ValueError("Unknown asset")
    # Keep earlier shots when selecting just one object, but never identify an
    # old portrait as a render of a newer mesh or of a different material.
    index = output / "index.json"
    if selected and index.is_file():
        previous = json.loads(index.read_text())
        for ident, record in models.items():
            if ident in report or ident not in previous:
                continue
            photo = previous[ident]
            image = output / (Path(record["file"]).stem + ".jpg")
            if (
                photo.get("sha256") == record["sha256"]
                and photo.get("image") == str(image.relative_to(args.folder))
                and image.is_file()
                and hashlib.sha256(image.read_bytes()).hexdigest() == photo.get("image_sha256")
            ):
                report[ident] = photo
    records = {ident: report[ident] for ident in models if ident in report}
    index.write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder", type=Path, default=ROOT / "dist" / "Cloud-Home-Objects")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--samples", type=int, default=72)
    p.add_argument("--only", nargs="+", default=[])
    p.add_argument("--cpu", action="store_true")
    photograph(p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []))
