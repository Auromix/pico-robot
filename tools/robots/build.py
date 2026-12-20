"""Convert selected local, pinned vendor assets to small simulation packs and visual meshes."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from .description import vector
from .profiles import SEEDS, SOURCES, Profile

ROOT = Path(__file__).resolve().parents[2]
VISUAL = ROOT / "assets/robots"


def clean(data):
    if isinstance(data, dict):
        return {k: clean(v) for k, v in data.items()}
    if isinstance(data, (tuple, list, np.ndarray)):
        return [clean(v) for v in data]
    if isinstance(data, (float, np.floating)):
        return round(float(data), 10) or 0.0
    return data


def profile(bot):
    key = bot.key
    display, repo, rev, file, license_id = SOURCES[key]
    indices = {s: i for i, s in enumerate(bot.links)}
    axes = {}
    arms = []
    for i, (chain, frames, tip) in enumerate(bot.chains):
        joints = []
        for j, (link, t) in enumerate(zip(chain, frames, strict=True)):
            axes[link.joint] = (i, j)
            a = link.inertia
            joints.append(
                {
                    "name": link.joint,
                    "frame": vector(t),
                    "axis": link.axis,
                    "limits": link.bounds,
                    "velocity": link.velocity,
                    "effort": link.effort,
                    "mass": link.mass,
                    "com": link.com,
                    "inertia": [a[0, 0], a[1, 1], a[2, 2], a[0, 1], a[0, 2], a[1, 2]],
                }
            )
        arms.append({"joints": joints, "tcp": vector(tip), "seed": SEEDS[key][i]})
    if key == "franka":
        axes.update(finger_joint1=(0, 8), finger_joint2=(0, 7))
    for i, side in enumerate(("right", "left")):
        axes[f"{side}_gripper_joint"] = (i, 7)
        for j in range(2):
            axes[f"{side}_dex1_finger_joint_{j + 1}"] = (i, 7 + j)
    nodes = []
    for link in bot.links.values():
        name, scale, bias = link.mimic or (link.joint, 1.0, 0.0)
        frame = bot.base if not link.parent else link.frame
        motion = "fixed"
        arm, slot = -1, -1
        if name in axes:
            arm, slot = axes[name]
            motion = link.kind
            if slot >= 7:
                if key == "galbot_g1":
                    motion = "linkage"
                else:
                    scale = -1.0
                    bias = 0.04 if key == "franka" else 0.04 - 0.02293842
        elif link.parent:
            frame = link.relative(bot.rest.get(link.joint, 0.0))
        nodes.append(
            {
                "name": link.name,
                "parent": indices.get(link.parent, -1),
                "frame": vector(frame),
                "kind": motion,
                "arm": arm,
                "slot": slot,
                "axis": link.axis if motion != "fixed" else [0, 0, 1],
                "scale": scale,
                "bias": bias,
            }
        )
    # Tunings are simulator-side gains, independent of any vendor firmware.
    for arm in arms:
        for j, kp, kd in zip(
            arm["joints"],
            (850, 1000, 700, 650, 280, 220, 180),
            (60, 62, 33, 30, 11, 10, 8),
            strict=True,
        ):
            j.update(kp=kp, kd=kd)
    homes = [[-0.14, -0.08, 0.228], [0.275, -0.018, 0.20]][: len(arms)]
    return clean(
        {
            "id": key,
            "name": display,
            "version": 3,
            "architecture": "serial",
            "color": {"galbot_g1": "4B89E5", "franka": "07ABB7", "unitree_g1": "D77F39"}[key],
            "source": {"repository": repo, "revision": rev, "path": file, "license": license_id},
            "home_m": homes,
            "joint_limits": [j["limits"] for j in arms[0]["joints"]],
            "chains": arms,
            "nodes": nodes,
            "mount": [
                {"shape": "box", "center": [0, 0.305, -0.031], "size": [0.296, 0.26, 0.062]},
                {"shape": "box", "center": [0, 0.302, -0.431], "size": [0.217, 0.176, 0.738]},
            ]
            if key == "franka"
            else [],
            "mesh_sha256": hashlib.sha256((VISUAL / (key + ".prmesh")).read_bytes()).hexdigest(),
        }
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path)
    parser.add_argument("--robot", choices=list(SOURCES))
    parser.add_argument("--geometry-ready", action="store_true")
    args = parser.parse_args()
    for key in [args.robot] if args.robot else SOURCES:
        bot = Profile(args.assets, key)
        if not args.geometry_ready:
            from .mesh import pack_geometry

            pack_geometry(
                bot.links,
                VISUAL / (key + ".prmesh"),
                {"franka": 54000, "unitree_g1": 90000, "galbot_g1": 110000}[key],
            )
        data = profile(bot)
        (ROOT / "packs" / (key + ".json")).write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n"
        )
        print(data["id"], len(data["nodes"]), "links", len(data["chains"]), "arms")


if __name__ == "__main__":
    main()
