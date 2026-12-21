"""Build local macOS resources from the project settings and vector mark."""

import configparser
import json
import plistlib
from pathlib import Path

from resvg_py import svg_to_bytes


def generate():
    root = Path(__file__).resolve().parents[2]
    source = root / "tools/ui/launcher.svg"
    assets = root / "unreal/Build/Mac/Resources/Assets.xcassets"
    icons = assets / "AppIcon.appiconset"
    icons.mkdir(exist_ok=True, parents=True)
    config = configparser.ConfigParser(strict=False)
    config.read(root / "unreal/Config/DefaultGame.ini")
    settings = config["/Script/EngineSettings.GeneralProjectSettings"]
    bundle = {
        "CFBundleDisplayName": settings["ProjectName"],
        "CFBundleShortVersionString": settings["ProjectVersion"],
        "NSHighResolutionCapable": True,
    }
    (assets.parent / "Info.Template.plist").write_bytes(plistlib.dumps(bundle))
    info = {"author": "xcode", "version": 1}
    (assets / "Contents.json").write_text(json.dumps({"info": info}, indent=2) + "\n")
    images = []
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            pixels = size * scale
            code = f"{size}x{size}"
            name = "icon_" + code + ("@2x" if scale == 2 else "") + ".png"
            image = svg_to_bytes(svg_path=str(source), width=pixels, height=pixels)
            (icons / name).write_bytes(image)
            images.append({"idiom": "mac", "size": code, "scale": f"{scale}x", "filename": name})
    descriptor = {"images": images, "info": info}
    (icons / "Contents.json").write_text(json.dumps(descriptor, indent=2) + "\n")


if __name__ == "__main__":
    generate()
