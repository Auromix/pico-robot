"""Validate and compile scene manifests for both endpoints. No engine or DCC required."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def ident(s):
    check(isinstance(s, str) and re.fullmatch("[a-z][a-z0-9_]{0,30}", s), "Invalid id")
    return s


def text(s):
    check(
        isinstance(s, str) and 0 < len(s) <= 40 and not any(ord(c) < 32 for c in s), "Invalid title"
    )
    return s


def label(obj):
    for k in ["name", "en"]:
        text(obj[k])
    return ident(obj["id"])


def numbers(v, n):
    check(
        len(v) == n
        and all(type(x) in (int, float) and math.isfinite(x) and abs(x) < 10000 for x in v),
        "Expected finite coordinates",
    )
    return v


def collider(x):
    check(min(numbers(x["size"], 3)) > 0.0001, "Empty collider")
    numbers(x.get("center", [0, 0, 0]), 3)
    numbers([x.get(a, 0) for a in ("yaw", "pitch", "roll")], 3)
    kind = x.get("shape", "box")
    check(kind in ("box", "sphere", "cylinder", "capsule"), "Unknown shape")
    a, b, c = x["size"]
    if kind in ("sphere", "cylinder", "capsule"):
        check(a == b, "Non-circular section")
    if kind == "sphere":
        check(c == a, "Not a sphere")
    if kind == "capsule":
        check(c >= a, "Invalid capsule")


def check_patch(a):
    numbers(a["center"], 3)
    check(min(numbers(a["extent"], 2)) > 0.001, "Invalid placement area")


def stable(value):
    """Snap derived metres and radians to the same grid on libSystem and glibc.

    A one-bit difference from sin/cos would otherwise change the transport
    fingerprint. Preserve user input, and normalise signed zero in derived data.
    """
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("Non-finite scene value")
        return round(value, 10) or 0.0
    if isinstance(value, (tuple, list)):
        return [stable(v) for v in value]
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items()}
    return value


def read_specs(directory, root=ROOT):
    raw = load(directory / "scene.json")
    check(
        raw["version"] == 1 and raw["units"] == "m" and raw["up"] == "Z",
        "Expected v1, metres and Z up",
    )
    check(label(raw) == directory.name, "Scene name differs from folder")
    numbers(raw["gravity"], 3)
    low_high = numbers(raw["bounds"], 6)
    check(all(low_high[j] < low_high[j + 3] for j in range(3)), "Invalid scene bounds")
    numbers(raw.get("origin", [0, 0, 0]), 3)
    check(raw.get("origin", [0, 0, 0]) == [0, 0, 0], "Robot station must define the local origin")
    check(0 <= raw.get("area_m2", 0) < 1e5, "Invalid area")
    ids = {}
    check(0 < len(raw["surfaces"]) <= 24, "Expected 1 to 24 named views")
    for i, a in enumerate(raw["surfaces"]):
        check(label(a) not in ids, "Duplicate surface")
        ids[a["id"]] = i
        numbers(a["view"], 4)
        check_patch(a)
        if a.get("floor"):
            check_patch(a["floor"])
    check(raw["default_view"] in ids, "Unknown default view")
    library = {}
    for name in raw["library"]:
        lib = load(root / "assets" / (ident(name) + ".json"))
        check(
            ident(lib["id"]) == name and lib["version"] == 1 and text(lib["license"]),
            "Invalid library",
        )
        for k, x in lib["assets"].items():
            key = name + "/" + ident(k)
            check(key not in library, "Duplicate catalog entry")
            check(
                not (x.keys() & {"id", "asset", "at", "area", "xy", "position", "rotation", "yaw"}),
                "A library entry cannot override instance identity or placement",
            )
            text(x["name"])
            text(x["en"])
            shape = x.get("motion", "free")
            check(shape in ("free", "hinge", "slide", "fixed", "ball"), "Invalid motion")
            check(x.get("placement", "worktop") in ("worktop", "floor"), "Invalid placement")
            collider(x)
            for part in x.get("parts", []):
                collider(part)
            check(not x.get("compound") or x.get("parts"), "Missing compound components")
            check(0 < x["mass"] < 5000 and 0 <= x["friction"] < 100, "Invalid mass or friction")
            for k in ("stiffness", "damping", "force"):
                check(0 <= x.get(k, 0) < 1e6, "Invalid joint coefficient")
            numbers(x.get("pivot", [0] * 3), 3)
            if shape in ("hinge", "slide", "ball"):
                check(abs(math.hypot(*numbers(x["axis"], 3)) - 1) < 1e-6, "Invalid axis")
                lo, hi = numbers(x["limits"], 2)
                check(lo <= 0 <= hi and hi > lo and x["force"] > 0, "Invalid limits")
            library[key] = x
    seen = set()
    check(0 < len(raw["instances"]) <= 48, "Expected 1 to 48 objects")
    for o in raw["instances"]:
        check(ident(o["id"]) not in seen, "Duplicate instance")
        seen.add(o["id"])
        check(
            not (o.keys() - {"id", "asset", "at", "xy", "position", "yaw"}),
            "Unsupported instance override",
        )
        check(o["asset"] in library and o["at"] in ids, "Unresolved instance")
        o.update(library[o["asset"]])
        o["motion"] = o.get("motion", "free")
        o["area"] = ids[o["at"]]
        a = raw["surfaces"][o["area"]]
        angle = math.radians(numbers([o.pop("yaw", 0)], 1)[0])
        o["yaw"] = stable(angle)
        if o["motion"] == "free":
            if o.get("placement") == "floor":
                check(a.get("floor"), "Missing floor zone")
                a = a["floor"]
            x, y = numbers(o.pop("xy"), 2)
            check("position" not in o, "Free objects use xy and a supporting surface")
            w, h, z = o["size"]
            dx, dy = (
                (abs(math.cos(angle)), abs(math.sin(angle)))
                if o.get("shape", "box") == "box"
                else (1, 0)
            )
            for i, (q, r) in enumerate(((x, dx * w + dy * h), (y, dy * w + dx * h))):
                check(
                    abs(q - a["center"][i]) * 2 + r <= a["extent"][i] + 1e-6,
                    "Out of bounds " + o["id"],
                )
            o["position"] = [x, y, round(a["center"][2] + 0.5 * z, 7)]
        else:
            check("xy" not in o, "Mounted bodies use a fixed position")
            numbers(o["position"], 3)
        o["rotation"] = stable([0, 0, math.sin(0.5 * angle), math.cos(0.5 * angle)])
    raw["initial"] = ids[raw["default_view"]]
    return raw


def resolve(directory, root=ROOT):
    s = read_specs(directory, root)
    s["static"] = load(directory / "collision.json")
    check(0 < len(s["static"]) <= 768, "Invalid static geometry")
    for geom in s["static"]:
        check("center" in geom, "A static shape requires a centre")
        collider(geom)
    s["fingerprint"] = hashlib.sha256(
        json.dumps(s, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:24]
    return s


def decorations(items, root):
    """Render-only sections. They never change contact IDs, mass or reset packets."""
    result = {}
    for name in sorted({s for world in items.values() for s in world["library"]}):
        lib = load(root / "assets" / (ident(name) + ".json"))
        for key, spec in lib.get("decorations", {}).items():
            check(key in lib["assets"], "Unknown decorated asset")
            check(
                lib["assets"][key].get("motion", "free") == "free",
                "Decoration needs a movable body",
            )
            surfaces = spec["surfaces"]
            check(
                isinstance(surfaces, list) and 0 < len(surfaces) <= 8,
                "Expected 1 to 8 optional surfaces",
            )
            check(len({ident(s) for s in surfaces}) == len(surfaces), "Duplicate optional surface")
            labels = tuple(text(spec[k]) for k in ("remove", "attach", "remove_en", "attach_en"))
            result[name + "/" + key] = (labels, surfaces)
    return result


def cpp(items, extras=None):
    def block(*args):
        return "{" + ", ".join(str(i) for i in args) + "}"

    def titles(o, keys=("id", "name", "en")):
        return ", ".join(json.dumps(o[k], ensure_ascii=False) for k in keys)

    def f(x):
        return f"{float(x):.8e}f"

    def v(values):
        return block(*map(f, values))

    def patch(a):
        return block(v(a["center"]), *(f(i) for i in a["extent"])) if a else "{}"

    lines = [
        "// Generated by tools/scenes.py",
        "#pragma once",
        '#include "world.hpp"',
        "namespace pr {",
    ]
    ws = []
    for key, s in items.items():
        n = "areas_" + key
        m = "entities_" + key
        lines += ["inline constexpr Area " + n + "[] = {"]
        for a in s["surfaces"]:
            lines.append(
                "    "
                + block(
                    titles(a),
                    v(a["view"][:3]),
                    f(math.radians(a["view"][3])),
                    patch(a),
                    patch(a.get("floor")),
                )
                + ","
            )
        lines += ["};", "inline constexpr Item " + m + "[] = {"]
        for o in s["instances"]:
            optional = []
            if extras and o["asset"] in extras:
                actions, surfaces = extras[o["asset"]]
                optional.append(
                    block(
                        *(json.dumps(label, ensure_ascii=False) for label in actions),
                        block(*(json.dumps(name) for name in surfaces)),
                    )
                )
            lines.append(
                "    "
                + block(
                    titles(o, ("id", "asset", "name", "en")),
                    "Constraint::" + o["motion"].title(),
                    o["area"],
                    str(o.get("placement") == "floor").lower(),
                    v(o["size"]),
                    block(v(o["position"]), v(o["rotation"])),
                    f(o["yaw"]),
                    v(o.get("pivot", [0] * 3)),
                    v(o.get("axis", [0, 0, 1])),
                    f(o.get("limits", [0, 0])[0]),
                    f(o.get("limits", [0, 0])[1]),
                    f(o.get("force", 0)),
                    f(o["mass"]),
                    str(o.get("stiffness", 0) > 0).lower(),
                    str(o.get("shape", "box") == "box").lower(),
                    *optional,
                )
                + ","
            )
        solids = "obstacles_" + key
        lines += ["};", "inline constexpr Obstacle " + solids + "[] = {"]
        for c in s["static"]:
            ax, ay, az = (
                c.get("pitch", 0.0) * 0.5,
                c.get("roll", 0.0) * 0.5,
                c.get("yaw", 0.0) * 0.5,
            )
            sx, sy, sz = map(math.sin, (ax, ay, az))
            cx, cy, cz = map(math.cos, (ax, ay, az))
            quat = [
                sx * cy * cz - cx * sy * sz,
                cx * sy * cz + sx * cy * sz,
                cx * cy * sz - sx * sy * cz,
                cx * cy * cz + sx * sy * sz,
            ]
            lines.append("    " + block(block(v(c["center"]), v(quat)), v(c["size"])) + ",")
        lines += ["};"]
        ws += [
            "    "
            + block(
                titles(s),
                json.dumps(s["fingerprint"]),
                n,
                m,
                len(s["surfaces"]),
                len(s["instances"]),
                s["initial"],
                f(s.get("area_m2", 0)),
                v(s["gravity"]),
                solids,
                len(s["static"]),
                f(s["bounds"][2]),
            )
            + ","
        ]
    return "\n".join(
        lines + ["inline constexpr World worlds[] = {", *ws, "};", "} // namespace pr", ""]
    )


def compile_worlds(root=ROOT):
    scenes = [resolve(path.parent, root) for path in sorted((root / "scenes").glob("*/scene.json"))]
    check(scenes, "No scene packs found")
    scenes.sort(key=lambda scene: scene["id"] != "cloud_home")
    byid = {s["id"]: s for s in scenes}
    return {
        root / "host/pico_robot/worlds.json": json.dumps(byid, ensure_ascii=False, indent=2) + "\n",
        root / "core/include/picorobot/worlds.hpp": cpp(byid, decorations(byid, root)),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    for path, body in compile_worlds().items():
        if args.check:
            check(path.read_text() == body, "Regenerate " + str(path))
        else:
            path.write_text(body)
