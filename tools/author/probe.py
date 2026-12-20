"""Capture a shared specular reflection probe from the furnished home, in linear light."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[2]
args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
slug = args[0] if args else "cloud_home"
bpy.ops.wm.open_mainfile(filepath=str(root / "dist" / slug / "Cloud Home.blend"), load_ui=False)
scene = bpy.context.scene
# Blender writes the absolute path to the editable master into JPEG comments by default.
scene.render.use_stamp_filename = False
scene.render.use_stamp_date = False
camera = scene.camera
camera.data.type = "PANO"
camera.data.panorama_type = "EQUIRECTANGULAR"
camera.rotation_euler = Vector((0, 1, 0)).to_track_quat("-Z", "Y").to_euler()
camera.location = (1.91, 0.19, 0.46)
scene.render.resolution_x = 2048
scene.render.resolution_y = 1024
scene.render.resolution_percentage = 100
scene.cycles.samples = 48
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = -2.25
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 96
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = str(root / "scenes" / slug / "textures" / "interior.jpg")
try:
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
except (TypeError, KeyError, RuntimeError, AttributeError):
    scene.cycles.device = "CPU"
for ob in scene.objects:
    if ob.type == "MESH" and ob.get("motion_index", -1) >= 0:
        ob.hide_render = True
bpy.ops.render.render(write_still=True)
print("PROBE_READY")
