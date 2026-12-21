"""Check the editable master against the runtime source and render diagnostic views.

Run inside Blender. This is offline scene-authoring QA. No part of it is in the APK.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charts import read_chart


def audit(scene, directory):
    model = json.loads((directory / "geometry.json").read_text())
    sections = model["sections"]
    arrays = np.load(directory / "geometry.npz")
    uv = read_chart(directory, model, arrays)
    meshes = {o.name: o for o in scene.objects if o.type == "MESH"}
    if len(meshes) != len(sections):
        raise ValueError("Master and export have a different section count")
    packed = 0
    for image in bpy.data.images:
        if image.source != "FILE" or not image.users:
            continue
        if not image.packed_file or not image.filepath.startswith("//"):
            raise ValueError("External image in portable master: " + image.name)
        if min(image.size) < 8:
            raise ValueError("Missing or unreadable image: " + image.name)
        packed += 1
    if scene.unit_settings.system != "METRIC" or scene.unit_settings.scale_length != 1.0:
        raise ValueError("Master must be in metres")
    report = {
        "packed_files": packed,
        "meshes": len(meshes),
        "forms": model["parts"],
        "triangles": 0,
        "lights": len([o for o in scene.objects if o.type == "LIGHT"]),
        "views": sorted(o.name for o in scene.objects if o.type == "CAMERA"),
        "charts": len(uv) - 1,
        "atlas": uv["dimensions"].tolist(),
    }
    source = directory.parents[1] / "host/pico_robot/worlds.json"
    scene_pack = json.loads(source.read_text())[directory.name]
    if model["fingerprint"] != scene_pack["fingerprint"]:
        raise ValueError("Scene manifest changed since tessellation")
    if directory.name == "cloud_home":
        import assembly

        report["furniture"] = assembly.audit(directory, scene_pack, sections, arrays)
    bottoms = {}
    groups = {}
    area = 0.0
    for section in sections:
        k = section["key"]
        ob = meshes[section["group"] + " · " + section["material"]]
        if ob.get("motion_index") != section["index"]:
            raise ValueError("Broken pose binding for " + ob.name)
        data = ob.data
        vertices = np.empty((len(data.vertices), 3), "f")
        corners = np.empty(len(data.loops), "i")
        data.vertices.foreach_get("co", vertices.ravel())
        data.loops.foreach_get("vertex_index", corners)
        tri = arrays[k + "_i"]
        base = arrays[k]
        if not np.array_equal(vertices[corners], base[tri.ravel(), :3]):
            raise ValueError("Mismatched triangles for " + ob.name)
        if not (np.isfinite(base).all() and len(data.polygons) == section["triangles"]):
            raise ValueError("Broken triangles " + ob.name)
        # Surface corners are welded by position in the authoring mesh.
        # The same face flipped over still gives two overlapping surfaces.
        canonical = np.sort(corners.reshape(-1, 3), axis=1)
        if len(np.unique(canonical, axis=0)) != len(tri):
            raise ValueError("Coincident triangles in " + ob.name)
        texture = np.empty((len(corners), 2), "f")
        data.uv_layers["Surface"].data.foreach_get("uv", texture.ravel())
        if not np.array_equal(texture, base[tri.ravel(), 6:]):
            raise ValueError("Mismatched surface UVs for " + ob.name)
        if k in uv:
            coords = uv[k]
            if not (np.isfinite(coords).all() and np.min(coords) >= 0 and np.max(coords) <= 1):
                raise ValueError("Irradiance outside atlas: " + ob.name)
            a, b = (coords[:, i] - coords[:, 0] for i in (1, 2))
            area += float(np.sum(abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])) * 0.5)
        if section["index"] >= 0:
            groups.setdefault(section["group"], []).append(base[:, :3])
            index = section["index"]
            bottoms[index] = min(bottoms.get(index, float("inf")), float(base[:, 2].min()))
        report["triangles"] += len(tri)
    report["uv_area_sum"] = round(area, 5)
    report["item_bounds_mm"] = {}
    for group, parts in groups.items():
        values = np.concatenate(parts)
        report["item_bounds_mm"][group] = np.round(np.ptp(values, axis=0) * 1000, 1).tolist()
    errors = {}
    for idx, item in enumerate(scene_pack["instances"]):
        if idx not in bottoms:
            raise ValueError("Missing geometry for " + item["id"])
        if item["motion"] == "free":
            gap_mm = (bottoms[idx] + 0.5 * item["size"][2]) * 1000.0
            if abs(gap_mm) > 0.25:
                raise ValueError(
                    f"{item['id']} bottom differs from the contact plane by {gap_mm:.3f} mm"
                )
            errors[item["id"]] = round(gap_mm, 4)
    report["rest_offsets_mm"] = errors
    report["max_rest_offset_mm"] = max(map(abs, errors.values()), default=0.0)
    if report["triangles"] != model["triangles"]:
        raise ValueError("Incomplete master")
    print(
        "MESH_AUDIT",
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in ("views", "item_bounds_mm", "rest_offsets_mm")
            }
        ),
        flush=True,
    )
    return report


def configure(scene, args):
    scene.render.use_stamp_filename = False
    scene.render.use_stamp_date = False
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    if not args.cpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for device in ("METAL", "OPTIX", "CUDA", "HIP"):
            try:
                prefs.compute_device_type = device
                prefs.refresh_devices()
                if any(k.type == device for k in prefs.devices):
                    for k in prefs.devices:
                        k.use = k.type == device
                    scene.cycles.device = "GPU"
                    break
            except TypeError:
                continue
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.016
    scene.cycles.samples = args.samples
    scene.render.resolution_x = args.width
    scene.render.resolution_y = round(args.width * 0.6125)
    scene.render.resolution_percentage = 100
    scene.render.use_persistent_data = True


def render(scene, name, out):
    scene.camera = scene.objects[name]
    scene.render.filepath = str(out / (name + ".png"))
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_depth = "8"
    bpy.ops.render.render(write_still=True)
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_depth = "16"
    scene.render.image_settings.exr_codec = "ZIP"
    exr = out / (name + ".exr")
    bpy.data.images["Render Result"].save_render(str(exr), scene=scene)
    src = bpy.data.images.load(str(exr), check_existing=False)
    array = np.empty(len(src.pixels), "f")
    src.pixels.foreach_get(array)
    bpy.data.images.remove(src)
    rgb = array.reshape(-1, 4)[:, :3]
    if not np.isfinite(rgb).all():
        raise ValueError("Invalid linear output: " + name)
    # The strided RGB view of RGBA pixels must stay in the numerical array path.
    y = 0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2]
    if not np.isfinite(y).all():
        raise ValueError("Invalid luminance: " + name)
    if np.percentile(y, 90) - np.percentile(y, 10) < 0.02:
        raise ValueError("Flat values in " + name)
    result = {
        "linear_luminance": np.percentile(y, [1, 10, 50, 90, 99, 100]).round(4).tolist(),
        "linear_max": round(float(rgb.max()), 4),
        "exposure_ev": scene.view_settings.exposure,
    }
    print("SCENE_RENDER", name, json.dumps(result), flush=True)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scene", default="cloud_home")
    parser.add_argument("--master", default="Cloud Home.blend")
    parser.add_argument("--width", type=int, default=1760)
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--render", nargs="+", default=[])
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    out = Path(__file__).resolve().parents[2] / "dist" / args.scene
    bpy.ops.wm.open_mainfile(filepath=str(out / args.master), load_ui=False)
    scene = bpy.context.scene
    report = audit(scene, out)
    configure(scene, args)
    views = report["views"] if args.render == ["all"] else args.render
    report["renders"] = {}
    save = out / "review.json"
    save.write_text(json.dumps(report, indent=2))
    for name in views:
        if name not in report["views"]:
            raise ValueError("Unknown camera " + name)
        report["renders"][name] = render(scene, name, out)
        save.write_text(json.dumps(report, indent=2))
    print("CLOUD_HOME_CHECKED", len(views), "views")


if __name__ == "__main__":
    main()
