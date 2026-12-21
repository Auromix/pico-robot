"""Check every inspection camera for changes between two Unreal runs."""

import argparse
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def review_cameras():
    source = (ROOT / "unreal/Source/PicoRobot/RobotPawn.cpp").read_text()
    block = source.split("constexpr FViewpoint Review[] = {", 1)[1].split("};", 1)[0]
    names = re.findall(r'\{TEXT\("(\w+)"\),', block)
    if not names or len(set(names)) != len(names):
        raise ValueError("Expected unique inspection camera names")
    # Nonpositive focal lengths are UI captures driven by the default spawn.
    cameras = {}
    for name, xyz in re.findall(r'\{TEXT\("(\w+)"\),\s*\{([^}]*)\}', block):
        eye = (
            tuple(float(n.strip().removesuffix("f")) for n in xyz.split(",")) if xyz.strip() else ()
        )
        if len(eye) not in (0, 3):
            raise ValueError(f"Invalid eye for {name}")
        cameras[name] = eye
    if list(cameras) != names:
        raise ValueError("Could not read all camera positions")
    return cameras


def review_names():
    return list(review_cameras())


def check_geometry(program, names):
    cameras = review_cameras()
    queries = [f"{n} {' '.join(map(str, cameras[n]))}\n" for n in names if cameras[n]]
    if not queries:
        raise ValueError("Select at least one camera with an explicit eye")
    print(f"Testing {len(queries)} fixed views", flush=True)
    subprocess.run(
        [program.resolve(), "--views"], cwd=ROOT, input="".join(queries), text=True, check=True
    )


def check_frame(image, name):
    """A lit window and a bright dock can mask a room missing all indirect light."""
    from PIL import ImageChops, ImageStat

    contrast = ImageStat.Stat(image.convert("L")).stddev[0]
    if contrast < 5:
        raise ValueError(f"{name} appears blank")
    red, green, blue = image.convert("RGB").split()
    light = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    dark = ImageChops.darker(ImageChops.darker(red, green), blue)
    size = image.width * image.height
    black = sum(light.histogram()[:5]) / size
    white = sum(dark.histogram()[252:]) / size
    # All current inspection cameras are daylight interiors. A full room
    # rendered as a black silhouette still has plenty of local contrast.
    if black > 0.40 or white > 0.54:
        raise ValueError(f"{name} has clipped lighting ({black:.1%} black, {white:.1%} white)")
    return contrast


def inspect(folder, names):
    from PIL import Image

    for name in names:
        with Image.open(folder / f"pico-{name}.png") as image:
            contrast = check_frame(image, name)
            print(name, image.size, round(contrast, 1))
    print(f"Checked lighting in {len(names)} frames")


def compare(first, second, names):
    from PIL import Image, ImageChops

    pixels = changed = peak = 0
    for name in names:
        file = "pico-" + name + ".png"
        before, after = first / file, second / file
        if before.samefile(after):
            raise ValueError(f"{name} refers to the same file twice")
        with Image.open(before) as a, Image.open(after) as b:
            if a.size != b.size:
                raise ValueError(f"{name} dimensions differ: {a.size}, {b.size}")
            check_frame(a, name)
            check_frame(b, name)
            # Unreal can write unrelated alpha values. Count RGB pixels once,
            # even when multiple channels at a position have changed.
            r, g, blue = ImageChops.difference(a.convert("RGB"), b.convert("RGB")).split()
            error = ImageChops.lighter(ImageChops.lighter(r, g), blue)
            count = a.width * a.height
            delta = count - error.histogram()[0]
            maximum = error.getextrema()[1]
            if delta:
                print(f"{name} changed={delta}/{count} max={maximum} area={error.getbbox()}")
            pixels += count
            changed += delta
            peak = max(peak, maximum)
    print(f"cameras={len(names)} pixels={pixels} changed={changed} max={peak}")
    return changed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry", type=Path, help="Path to the native test_partitions binary")
    parser.add_argument(
        "first", type=Path, nargs="?", help="Directory with the first set of screenshots"
    )
    parser.add_argument("second", type=Path, nargs="?", help="Optional comparison set")
    parser.add_argument("--frames", nargs="+", help="Limit the check to selected camera names")
    args = parser.parse_args()
    all_names = review_names()
    requested = args.frames or all_names
    if set(requested) - set(all_names) or len(set(requested)) != len(requested):
        parser.error("Pass unique known camera names")
    if args.geometry:
        check_geometry(args.geometry, requested)
    if not args.first:
        if args.geometry:
            raise SystemExit(0)
        parser.error("Supply a frame directory or --geometry")
    if args.second is None:
        inspect(args.first, requested)
        raise SystemExit(0)
    raise SystemExit(int(compare(args.first, args.second, requested) > 0))
