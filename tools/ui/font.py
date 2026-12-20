"""Rasterise the UI's glyph set once, including names of installed content packs."""

import argparse
from hashlib import sha1
from pathlib import Path
from struct import pack

from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[2]
FACE = "fb0637bafbcd804fe32152370a1225990745b4bc"


def generate(path, check=False):
    data = path.read_bytes()
    if sha1(b"blob %d\0" % len(data) + data).hexdigest() != FACE:
        raise ValueError("Use the Noto Sans SC source version in docs/authoring.md")
    symbols = {chr(i) for i in range(32, 127)}
    for parent, pattern in (
        ("core/include/picorobot", "*.hpp"),
        ("packs", "*.json"),
        ("scenes", "*/scene.json"),
        ("assets", "*.json"),
    ):
        for file in (ROOT / parent).glob(pattern):
            symbols.update(c for c in file.read_text() if ord(c) > 127 and c.isprintable())
    symbols.update("·°×−＋‹›←→↑↓？—…")
    size = 56
    font = ImageFont.truetype(str(path), size)
    font.set_variation_by_axes([530])
    buf = bytearray(pack("<4sII", b"PRF1", size, len(symbols)))
    for c in sorted(symbols):
        mask, (x, y) = font.getmask2(c, mode="L", anchor="ls")
        w, h = mask.size
        if not h and not c.isspace():
            raise ValueError(f"Missing glyph {c}")
        buf += pack("<IhhHHI", ord(c), x, y, w, h, round(font.getlength(c) * 64))
        buf += bytes(mask)
    print("UI", len(symbols), "glyphs", len(buf), "bytes")
    dst = ROOT / "assets/interface.prfont"
    if check:
        if dst.read_bytes() != buf:
            raise ValueError("Regenerate interface.prfont")
    else:
        dst.write_bytes(buf)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    generate(args.source, args.check)
