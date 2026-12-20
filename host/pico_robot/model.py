"""Public contracts in metres, radians and seconds. Quaternions are XYZW."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from importlib.resources import files
from typing import Protocol

DT = 0.002
TRAVEL = 0.038
CATALOG = json.loads(files("pico_robot").joinpath("catalog.json").read_text())
WORLDS = json.loads(files("pico_robot").joinpath("worlds.json").read_text())
Pose = tuple[float, float, float, float, float, float, float]
Rotation = tuple[float, float, float, float]
XYZ = tuple[float, float, float]
IDENTITY = (0.0, 0.0, 0.0, 1.0)


def normal(q):
    return len(q) == 4 and abs(math.hypot(*q) - 1) < 0.0025


@dataclass(frozen=True, slots=True)
class Target:
    """Tool centre position, gripper closure (0 open to 1 closed), XYZW orientation."""

    x: float
    y: float
    z: float
    close: float = 0.0
    rotation: Rotation = IDENTITY

    def valid(self):
        return (
            0 <= self.close <= 1
            and all(-2 <= x <= 2 for x in (self.x, self.y, self.z))
            and normal(self.rotation)
        )


@dataclass(frozen=True, slots=True)
class JointTarget:
    """One desired position per driven joint in the selected pack's order."""

    positions: tuple[float, ...]
    close: float = 0.0


Goal = Target | JointTarget


@dataclass(frozen=True, slots=True)
class Interaction:
    item: int = -1
    value: float = 0.0
    point: XYZ = (0.0, 0.0, 0.0)

    def valid(self, scene):
        if self.item == -1:
            return True
        if not 0 <= self.item < len(scene["instances"]):
            return False
        obj = scene["instances"][self.item]
        if obj["motion"] == "free":
            return len(self.point) == 3 and math.hypot(*self.point) < 150
        return (
            obj["motion"] != "fixed"
            and obj["limits"][0] - 1e-5 <= self.value <= obj["limits"][1] + 1e-5
        )


@dataclass(frozen=True, slots=True)
class BodyInput:
    """Runtime's estimated body joints, in station coordinates. None means unavailable."""

    waist: Pose | None = None
    left_leg: Pose | None = None
    right_leg: Pose | None = None


@dataclass(frozen=True, slots=True)
class Body:
    id: str
    pose: Pose
    value: float = 0.0


@dataclass(frozen=True, slots=True)
class Snapshot:
    step: int
    joints: tuple[tuple[float, ...], ...]
    normals: tuple[tuple[float, float], ...]
    objects: tuple[Body, ...]

    def body(self, identifier: str) -> Body:
        for obj in self.objects:
            if obj.id == identifier:
                return obj
        raise KeyError(identifier)


@dataclass(frozen=True, slots=True)
class Input:
    requested: tuple[Goal, ...]
    arm: int = 0
    body: BodyInput = BodyInput()


class Backend(Protocol):
    """A simulation instance. No physical device actuator methods."""

    def reset(self, layout: dict[str, Pose] | None = None) -> None: ...
    def step(self, targets: tuple[Goal, ...], action: Interaction = Interaction()) -> None: ...
    def read(self) -> Snapshot: ...


class Policy(Protocol):
    """A policy runs only when explicitly selected in the headset."""

    def sample(self, state: Snapshot, request: Input) -> tuple[Goal, ...]: ...


def home(pack):
    return tuple(Target(*p) for p in pack["home_m"])


def ik(pack, arm: int, t: Goal) -> tuple[float, ...]:
    if not 0 <= arm < len(pack["chains"]):
        raise ValueError("unknown arm")
    if isinstance(t, JointTarget):
        rows = pack["chains"][arm]["joints"]
        if len(t.positions) != len(rows) or not 0 <= t.close <= 1:
            raise ValueError("joint count or gripper closure")
        for q, j in zip(t.positions, rows, strict=True):
            if not j["limits"][0] - 1e-7 <= q <= j["limits"][1] + 1e-7:
                raise ValueError("joint limit")
        return (
            tuple(
                min(j["limits"][1], max(j["limits"][0], float(q)))
                for q, j in zip(t.positions, rows, strict=True)
            )
            + (TRAVEL * t.close,) * 2
        )
    if not isinstance(t, Target) or not t.valid():
        raise ValueError("invalid tool target")
    from ._kinematics import inverse

    return inverse(pack["id"], pack["fingerprint"], arm, t.x, t.y, t.z, t.close, *t.rotation)


def fk(pack, arm: int, positions: tuple[float, ...]) -> Pose:
    from ._kinematics import forward

    return forward(pack["id"], pack["fingerprint"], arm, tuple(positions))


def _placement_size(item, yaw):
    w, d, h = item["size"]
    if item.get("shape", "box") != "box":
        return w, d, h
    c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
    return w * c + d * s, w * s + d * c, h


def _intersect(delta, a, b):
    # Same contact tolerances as the headset editor, including flush placement.
    return all(
        2 * abs(v) < x + y - eps
        for v, x, y, eps in zip(delta, a, b, (0.0001, 0.0001, 0.0005), strict=True)
    )


def _obstacle(c):
    # Columns of Rz(yaw) Ry(roll) Rx(pitch). Each points along a local collider axis.
    x, y, z = (c.get(a, 0.0) for a in ("pitch", "roll", "yaw"))
    sx, sy, sz = map(math.sin, (x, y, z))
    cx, cy, cz = map(math.cos, (x, y, z))
    basis = (
        (cy * cz, cy * sz, -sy),
        (sx * sy * cz - cx * sz, sx * sy * sz + cx * cz, sx * cy),
        (cx * sy * cz + sx * sz, cx * sy * sz - sx * cz, cx * cy),
    )
    return c["center"], c["size"], basis


def _hits_static(point, size, collider):
    center, dims, basis = collider
    d = tuple(u - v for u, v in zip(point, center, strict=True))
    delta = tuple(sum(x * y for x, y in zip(axis, d, strict=True)) for axis in basis)
    projected = tuple(sum(abs(x) * y for x, y in zip(axis, size, strict=True)) for axis in basis)
    return _intersect(delta, projected, dims)


def placed(scene, changes):
    """Validate edited free-body starts. Mounted bodies always use the pack's rest pose."""
    movable = {x["id"]: x for x in scene["instances"] if x["motion"] == "free"}
    if any(key not in movable for key in changes):
        raise ValueError("unknown or mounted asset")
    poses = {}
    rects = [
        (*item["position"], *_placement_size(item, item["yaw"]))
        for item in scene["instances"]
        if item["motion"] != "free"
    ]
    obstacles = [_obstacle(c) for c in scene["static"]]
    for key, o in movable.items():
        pose = changes.get(key, (*o["position"], *o["rotation"]))
        if (
            len(pose) != 7
            or not normal(pose[3:])
            or not all(math.isfinite(v) for v in pose)
            or abs(pose[3]) + abs(pose[4]) > 1e-4
        ):
            raise ValueError("invalid layout pose")
        x, y, z, _, _, s, c = pose
        angle = 2 * math.atan2(s, c)
        w, h, depth = _placement_size(o, angle)
        if abs(math.hypot(s, c) - 1) > 0.0001:
            raise ValueError("invalid layout rotation")
        ok = False
        for area in scene["surfaces"]:
            patch = area.get("floor") if o.get("placement") == "floor" else area
            if not patch:
                continue
            a, b, t = patch["center"]
            if (
                abs(z - depth / 2 - t) <= 0.00012
                and abs(x - a) * 2 + w <= patch["extent"][0] + 0.0001
                and abs(y - b) * 2 + h <= patch["extent"][1] + 0.0001
            ):
                ok = True
                break
        if not ok:
            raise ValueError("placement outside surface " + key)
        for u, v, t, dx, dy, dz in rects:
            if _intersect((x - u, y - v, z - t), (w, h, depth), (dx, dy, dz)):
                raise ValueError("placement overlap " + key)
        if any(_hits_static((x, y, z), (w, h, depth), b) for b in obstacles):
            raise ValueError("placement intersects static geometry " + key)
        rects.append((x, y, z, w, h, depth))
        poses[key] = tuple(pose)
    return poses
