"""Convert the licensed equirectangular HDR to an LDR mobile sky texture in Blender."""

import hashlib
import sys
from pathlib import Path

import bpy

source = Path(sys.argv[sys.argv.index("--") + 1])
expected = "0195a71dd38c0528140b810063125f926b33b1d7f47f6edd0ebc350b4f28438d"
if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
    raise ValueError("Expected shanghai_riverside_4k.hdr from Poly Haven")
root = Path(__file__).resolve().parents[2]
img = bpy.data.images.load(str(source))
scene = bpy.context.scene
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.view_settings.exposure = 0
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 93
out = root / "scenes/cloud_home/textures/sky.jpg"
img.save_render(str(out), scene=scene)
img.scale(1024, 512)
img.save_render(str(root / "dist/cloud_home/horizon.jpg"), scene=scene)
