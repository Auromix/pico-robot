"""Stage exact, compatible project payloads into Unreal's generated content folders."""

import argparse
import json
import math
import re
import shutil
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UE = ROOT / "unreal"
CONTENT = UE / "Content"


def catalog(name):
    items = json.loads((ROOT / "host/pico_robot" / (name + ".json")).read_text())
    if not items or not all(
        re.fullmatch(r"[a-z][a-z0-9_-]*", k) and k == v["id"] for k, v in items.items()
    ):
        raise ValueError(f"Invalid {name} catalog")
    return items


def check_field(path, fingerprint):
    """Mirror LightVolume::read so a stale optional file fails before cooking."""
    header = struct.Struct("<4s24s3I6f")
    with path.open("rb") as src:
        data = src.read(header.size)
    if len(data) != header.size:
        raise ValueError(f"Truncated light grid header in {path}")
    magic, key, nx, ny, nz, *geometry = header.unpack(data)
    if magic != b"PRL2" or key != fingerprint.encode("ascii"):
        raise ValueError(f"Rebuild {path} with the current scene fingerprint {fingerprint}")
    count = nx * ny * nz
    origin, step = geometry[:3], geometry[3:]
    if (
        not all(2 <= n <= 2048 for n in (nx, ny, nz))
        or count > 250_000
        or path.stat().st_size != header.size + count * 30
        or not all(math.isfinite(v) for v in geometry)
        or math.hypot(*origin) > 1000
        or math.hypot(*step) > 200
        or min(step) < 0.001
    ):
        raise ValueError(f"Invalid light grid in {path}")


def stage(android):
    robots, worlds = catalog("catalog"), catalog("worlds")
    assets = ROOT / "assets"
    native = ROOT / "build/physics"
    sources = {CONTENT / "Scenes/interface.prfont": assets / "interface.prfont"}
    for slug in robots:
        name = slug + ".prmesh"
        sources[CONTENT / "Robots" / name] = assets / "robots" / name
    for slug, scene in worlds.items():
        base = ROOT / "scenes" / slug
        with (base / "model.prscene").open("rb") as src:
            magic, fingerprint = struct.unpack("<4s24s", src.read(28))
        if magic != b"PRS1" or fingerprint.rstrip(b"\0").decode("ascii") != scene["fingerprint"]:
            raise ValueError(f"Re-export geometry for {slug}")
        sources[CONTENT / "Scenes" / (slug + ".prscene")] = base / "model.prscene"
        if (base / "field.prlight").exists():
            check_field(base / "field.prlight", scene["fingerprint"])
            sources[CONTENT / "Scenes" / (slug + ".prlight")] = base / "field.prlight"
        for robot in robots:
            model = f"{robot}_{slug}.xml"
            sources[CONTENT / "Models" / model] = native / "models" / model
    legal = [ROOT / "LICENSE", ROOT / "NOTICE.md", UE / "BINARY-LICENSE.md"]
    legal.extend(sorted((assets / "notices").glob("*.txt")))
    legal.extend(sorted((native / "Notices").glob("*.txt")))
    if android and not (native / "Notices/MuJoCo.txt").is_file():
        raise ValueError("Prepare Android native dependencies and licenses first")
    for src in legal:
        sources[CONTENT / "Notices" / src.name] = src
    for icon in (assets / "launcher").glob("drawable*/icon.png"):
        sources[UE / "Build/Android/res" / icon.parent.name / icon.name] = icon

    for dst, src in sources.items():
        if not src.is_file() or not src.stat().st_size:
            raise ValueError(f"Missing input {src}")
    # Only retire files registered by an earlier successful staging pass.
    manifest = UE / "Intermediate/PicoRobotStage.json"
    if manifest.exists():
        for name in json.loads(manifest.read_text()):
            prev = UE / name
            if (
                prev not in sources
                and prev.parent in [CONTENT / x for x in ("Scenes", "Robots", "Notices", "Models")]
                and prev.is_file()
                and not prev.is_symlink()
            ):
                prev.unlink()
    for dst, src in sources.items():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(sorted(str(p.relative_to(UE)) for p in sources)))
    print(f"Staged {len(sources)} files for {len(robots)} robots and {len(worlds)} scenes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--android", action="store_true")
    stage(parser.parse_args().android)
