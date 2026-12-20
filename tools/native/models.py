"""Build compact local MJCFs without requiring the host service to be running."""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "host"))
from pico_robot.mjcf import local_xml
from pico_robot.model import CATALOG, WORLDS


def compile_models(dest):
    dest.mkdir(parents=True, exist_ok=True)
    for r in CATALOG.values():
        for s in WORLDS.values():
            name = f"{r['id']}_{s['id']}.xml"
            (dest / name).write_text(local_xml(r, s), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dest", type=Path, nargs="?", default=ROOT / "build/physics/models")
    compile_models(parser.parse_args().dest)
