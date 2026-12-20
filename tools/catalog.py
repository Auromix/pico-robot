"""Compile the same small robot contracts into the C++ app and Python wheel."""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def require(ok, why):
    if not ok:
        raise ValueError(why)


def validate(p):
    require(
        p["version"] == 3 and re.fullmatch("[a-z][a-z0-9_-]{0,22}", p["id"]),
        "invalid schema or id",
    )
    require(re.fullmatch("[A-Za-z0-9 _./-]{1,18}", p["name"]), "use a short display name")
    require(re.fullmatch("[0-9A-Fa-f]{6}", p["color"]), "color must be RGB hex")
    mech = p["architecture"]
    if mech == "serial":
        require(1 <= len(p["chains"]) <= 2, "wrong number of arms")
        require(len(p["home_m"]) == len(p["chains"]), "arm homes")

        def coord(row, n, unit=False):
            require(
                len(row) == n
                and all(type(x) in (float, int) and math.isfinite(x) and abs(x) < 30 for x in row),
                "invalid coordinates",
            )
            if unit:
                require(abs(math.hypot(*row) - 1) < 1e-5, "axis is not a unit vector")

        def pose(row):
            coord(row, 7)
            coord(row[3:], 4, True)

        for chain, home in zip(p["chains"], p["home_m"], strict=True):
            coord(home, 3)
            require(1 <= len(chain["joints"]) <= 7, "serial chain length")
            coord(chain["seed"], len(chain["joints"]))
            pose(chain["tcp"])
            for joint, angle in zip(chain["joints"], chain["seed"], strict=True):
                pose(joint["frame"])
                coord(joint["axis"], 3, True)
                require(re.fullmatch(r"[A-Za-z0-9._-]{1,80}", joint["name"]), "joint name")
                require(joint.get("type", "hinge") in ("slide", "hinge"), "invalid joint")
                require(0 < joint["kp"] < 1e6 and 0 < joint["kd"] < 1e5, "invalid joint gains")
                require(0 < joint["effort"] < 1e5 and 0 < joint["velocity"] < 1e4, "invalid drive")
                coord(joint["limits"], 2)
                require(joint["limits"][0] <= angle <= joint["limits"][1], "seed outside limits")
                require(
                    0 < joint["mass"] < 50 and joint["effort"] > 0 and joint["velocity"] > 0,
                    "actuator data",
                )
                coord(joint["com"], 3)
                coord(joint["inertia"], 6)
        for c in p.get("mount", []):
            require(c["shape"] == "box" and set(c) == {"center", "size", "shape"}, "mount shape")
            coord(c["center"], 3)
            coord(c["size"], 3)
            require(min(c["size"]) > 0, "mount size")
        require(
            p["joint_limits"] == [j["limits"] for j in p["chains"][0]["joints"]], "primary limits"
        )
        require(1 <= len(p["nodes"]) <= 512, "node count or mount")
        for i, node in enumerate(p["nodes"]):
            pose(node["frame"])
            coord(node["axis"], 3, True)
            require(
                type(node["parent"]) is int and (-1 if i == 0 else 0) <= node["parent"] < i,
                "node order",
            )
            require(node["kind"] in ("fixed", "prismatic", "revolute", "linkage"), "motion kind")
            require(all(type(node[n]) is int for n in ("arm", "slot")), "coordinate binding")
            if node["kind"] != "fixed":
                require(
                    0 <= node["arm"] < len(p["chains"]) and 0 <= node["slot"] < 9, "joint binding"
                )
                require(
                    node["slot"] >= 7 or node["slot"] < len(p["chains"][node["arm"]]["joints"]),
                    "invalid joint slot",
                )
            coord([node["scale"], node["bias"]], 2)
        mesh = ROOT / "assets/robots" / (p["id"] + ".prmesh")
        require(
            hashlib.sha256(mesh.read_bytes()).hexdigest() == p["mesh_sha256"],
            "visual does not match pack",
        )
        return p
    raise ValueError("Expected a serial robot pack")


def digest(p):
    return hashlib.sha256(
        json.dumps(p, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:24]


def cpp(x):
    if isinstance(x, list):
        return "{" + ",".join(map(cpp, x)) + "}"
    if isinstance(x, str):
        return json.dumps(x)
    return str(float(x)) + "f"


def braces(items):
    return "{" + ",".join(items) + "}"


def pose_cpp(row):
    return braces([cpp(row[:3]), cpp(row[3:])])


def emit_rig(p):
    label = p["id"].replace("-", "_")
    decl = ["inline constexpr Chain chains_" + label + "[] = {"]
    for chain in p["chains"]:
        joints = [
            braces(
                [
                    pose_cpp(j["frame"]),
                    cpp(j["axis"]),
                    cpp(j["limits"]),
                    cpp(j["velocity"]),
                    cpp(j["effort"]),
                    cpp(j["kp"]),
                    cpp(j["kd"]),
                    str(j.get("type") == "slide").lower(),
                    cpp(j["name"]),
                ]
            )
            for j in chain["joints"]
        ]
        decl.append(
            braces([braces(joints), pose_cpp(chain["tcp"]), cpp(chain["seed"]), str(len(joints))])
            + ","
        )
    decl += ["};", "inline constexpr Node nodes_" + label + "[] = {"]
    for n in p["nodes"]:
        decl.append(
            braces(
                [
                    str(n["parent"]),
                    pose_cpp(n["frame"]),
                    "Motion::" + n["kind"].title(),
                    str(n["arm"]),
                    str(n["slot"]),
                    cpp(n["axis"]),
                    cpp(n["scale"]),
                    cpp(n["bias"]),
                ]
            )
            + ","
        )
    mounts = p.get("mount", [])
    if mounts:
        decl += ["};", "inline constexpr Mount mounts_" + label + "[] = {"]
        for m in mounts:
            decl.append(braces([cpp(m["center"]), cpp(m["size"])]) + ",")
    decl += [
        "};",
        "inline constexpr Rig rig_"
        + label
        + " = "
        + braces(
            [
                "chains_" + label,
                "nodes_" + label,
                str(len(p["nodes"])),
                ("mounts_" + label) if mounts else "nullptr",
                str(len(mounts)),
            ]
        )
        + ";",
    ]
    return "\n".join(decl)


def build():
    items = []
    for path in sorted((ROOT / "packs").glob("*.json")):
        pack = validate(json.loads(path.read_text()))
        require(path.stem == pack["id"], "filename must equal id")
        items.append(pack)
    require(1 <= len(items) <= 128, "catalog size")
    require(
        len({p["id"].replace("-", "_") for p in items}) == len(items),
        "robot IDs must remain distinct in C++",
    )
    rows = []
    declarations = []
    for p in items:
        declarations.append(emit_rig(p))
        fields = [
            cpp(p["id"]),
            cpp(p["name"]),
            cpp(digest(p)),
            "0x" + p["color"],
            str(len(p["home_m"])),
            cpp(p["home_m"]),
            "&rig_" + p["id"].replace("-", "_"),
        ]
        rows.append("    " + braces(fields) + ",")
    head = (
        "// Generated by tools/catalog.py. Edit packs/*.json.\n#pragma once\nnamespace pr {\n"
        + "\n".join(declarations)
        + "\ninline constexpr Robot robots[] = {\n"
    )
    header = (
        head
        + "\n".join(rows)
        + "\n};\nconstexpr int robotCount = sizeof(robots) / sizeof(Robot);\n} // namespace pr\n"
    )
    return {
        ROOT / "core/include/picorobot/catalog.hpp": header,
        ROOT / "host/pico_robot/catalog.json": json.dumps(
            {p["id"]: {**p, "fingerprint": digest(p)} for p in items},
            indent=2,
        )
        + "\n",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    for path, data in build().items():
        if parser.parse_args().check:
            require(path.read_text() == data, f"Regenerate {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data)
