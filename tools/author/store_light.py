"""Encode the linear irradiance pass for the mobile material with 2.25 EV of headroom."""

import sys
from pathlib import Path

import bpy
import numpy as np

scene_id = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "cloud_home"
root = Path(__file__).resolve().parents[2]
raw = np.load(
    root / "dist" / scene_id / ("filtered.npy" if "--filtered" in sys.argv else "irradiance.npy")
)
raw[:, :, 3] = 1
image = bpy.data.images.new("Baked", raw.shape[1], raw.shape[0], float_buffer=True, alpha=False)
image.colorspace_settings.name = "Linear Rec.709"
image.pixels.foreach_set(raw.ravel())
image.update()
scene = bpy.context.scene
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"
scene.view_settings.exposure = -2.25
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 98
scene.render.image_settings.color_mode = "RGB"
destination = root / "scenes" / scene_id / "textures/irradiance.jpg"
image.save_render(str(destination), scene=scene)
check = bpy.data.images.load(str(destination))
data = np.empty(raw.size, dtype=np.float32)
check.pixels.foreach_get(data)
mean = data.reshape(-1, 4)[:, :3].mean()
if not 0.01 < mean < 0.85:
    raise ValueError("Unexpected lighting levels")
print("IRRADIANCE_READY", mean)
