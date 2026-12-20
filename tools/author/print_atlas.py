"""Rebuild the original vector packaging atlas with resvg. The cooked atlas is checked in."""

from pathlib import Path

from resvg_py import svg_to_bytes

root = Path(__file__).resolve().parents[2]
for name in ["print", "art", "dressing"]:
    (root / "scenes/cloud_home/textures" / (name + ".png")).write_bytes(
        svg_to_bytes(svg_path=str(Path(__file__).with_name(name + ".svg")))
    )
