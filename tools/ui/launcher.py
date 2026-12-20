"""Rasterize the app's vector mark at Android launcher densities."""

from pathlib import Path

from resvg_py import svg_to_bytes

source = Path(__file__).with_name("launcher.svg")
base = source.parents[2] / "assets" / "launcher"
for qualifier, side in [
    ("", 512),
    ("-ldpi", 36),
    ("-mdpi", 48),
    ("-hdpi", 72),
    ("-xhdpi", 96),
    ("-xxhdpi", 144),
    ("-xxxhdpi", 192),
]:
    path = base / ("drawable" + qualifier) / "icon.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(svg_to_bytes(svg_path=str(source), width=side, height=side))
