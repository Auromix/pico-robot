"""Bake static indirect and direct light. Moving objects cast no permanent shadows."""

import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np

parser = argparse.ArgumentParser()
parser.add_argument("--scene", default="cloud_home")
parser.add_argument("--samples", type=int, default=32)
parser.add_argument("--resolution", type=int, default=4096)
parser.add_argument("--cpu", action="store_true")
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
root = Path(__file__).resolve().parents[2]
out = root / "dist" / args.scene
meta = json.loads((out / "geometry.json").read_text())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from charts import read_chart

arrays = np.load(out / "geometry.npz")
uv = read_chart(out, meta, arrays)

bpy.ops.wm.open_mainfile(filepath=str(out / "Cloud Home.blend"), load_ui=False)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
if not args.cpu:
    addon = bpy.context.preferences.addons["cycles"].preferences
    for device in ("METAL", "OPTIX", "CUDA", "HIP"):
        try:
            addon.compute_device_type = device
            addon.refresh_devices()
            if any(k.type == device for k in addon.devices):
                for k in addon.devices:
                    k.use = k.type == device
                scene.cycles.device = "GPU"
                break
        except TypeError:
            pass
scene.cycles.samples = args.samples
scene.cycles.use_adaptive_sampling = False
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 5
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 2
scene.cycles.sample_clamp_indirect = 5.0
scene.cycles.sample_clamp_direct = 11.0
scene.cycles.bake_type = "DIFFUSE"
scene.render.bake.use_pass_direct = True
scene.render.bake.use_pass_indirect = True
scene.render.bake.use_pass_color = False
scene.render.bake.use_selected_to_active = False
scene.render.bake.use_clear = True
scene.render.bake.margin_type = "EXTEND"
scene.render.bake.margin = max(3, round(args.resolution / uv["dimensions"][0] * 3))

image = bpy.data.images.new(
    "Irradiance", args.resolution, args.resolution, float_buffer=True, alpha=True
)
image.colorspace_settings.name = "Non-Color"
bpy.ops.object.select_all(action="DESELECT")
by_name = {o.name: o for o in scene.objects if o.type == "MESH"}
active = {}
targets = []
for ob in by_name.values():
    if ob["motion_index"] >= 0:
        ob.hide_render = True
for part in meta["sections"]:
    key = part["key"]
    if key not in uv:
        continue
    name = part["group"] + " · " + part["material"]
    obj = by_name[name]
    if part.get("light_from"):
        # A sewn edge shares the light of its support. Avoid duplicate writes
        # and permanently baking a dark line underneath sub-texel stitching.
        obj.hide_render = True
        continue
    mesh = obj.data
    positions = np.empty((len(mesh.vertices), 3), dtype=np.float32)
    loops = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.vertices.foreach_get("co", positions.ravel())
    mesh.loops.foreach_get("vertex_index", loops)
    expected = arrays[key][arrays[key + "_i"].ravel(), :3]
    if not np.array_equal(positions[loops], expected):
        raise ValueError("Rebuild the Blender file and geometry together for " + name)
    mat = mesh.materials[0]
    if mat.name not in active:
        nodes = mat.node_tree.nodes
        # Distant lighting is independent of high-frequency thread and pore relief.
        # Runtime normal maps supply the local perturbation once, at pixel density.
        for n in nodes:
            if n.type == "BSDF_PRINCIPLED":
                for link in list(n.inputs["Normal"].links):
                    mat.node_tree.links.remove(link)
        # Keep the original texture lookup explicitly bound to the surface layer.
        for n in list(nodes):
            if n.type == "TEX_IMAGE" and not n.inputs["Vector"].links:
                value = nodes.new("ShaderNodeUVMap")
                value.uv_map = "Surface"
                mat.node_tree.links.new(value.outputs[0], n.inputs["Vector"])
        for n in nodes:
            n.select = False
        slot = nodes.new("ShaderNodeTexImage")
        slot.image = image
        slot.select = True
        nodes.active = slot
        active[mat.name] = slot
    layer = mesh.uv_layers.new(name="Irradiance")
    layer.data.foreach_set("uv", np.ascontiguousarray(uv[key]).ravel())
    mesh.uv_layers.active_index = len(mesh.uv_layers) - 1
    layer.active_render = True
    obj.select_set(True)
    targets.append(obj)
bpy.context.view_layer.objects.active = targets[0]
# A single bake job gives every part the same light transport solution.
bpy.ops.object.join()
print(
    "BAKING",
    scene.cycles.device,
    args.resolution,
    args.samples,
    "triangles",
    len(bpy.context.object.data.polygons),
    flush=True,
)
bpy.ops.object.bake(
    type="DIFFUSE",
    pass_filter={"DIRECT", "INDIRECT"},
    use_clear=True,
    use_selected_to_active=False,
    margin=scene.render.bake.margin,
    margin_type="EXTEND",
    uv_layer="Irradiance",
)
path = out / "irradiance.npy"
raw = np.empty(args.resolution * args.resolution * 4, dtype=np.float32)
image.pixels.foreach_get(raw)
raw = raw.reshape(args.resolution, args.resolution, 4)
if not np.isfinite(raw).all() or raw[:, :, :3].max() <= 0.001:
    raise ValueError("Invalid bake")
print("BAKED", np.percentile(raw[:, :, :3], [10, 30, 50, 80, 95, 99, 99.9]), flush=True)
np.save(path, raw)
print("IRRADIANCE_PASS_READY", flush=True)
