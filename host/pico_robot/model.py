"""Shared SI conventions and fixed-orientation kinematics. No simulator dependency."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from importlib.resources import files
from typing import Protocol

DT = 0.002
START = (-0.14, -0.08, 0.025)
GOAL = (0.14, -0.08, 0.025)
CATALOG = json.loads(files("pico_robot").joinpath("catalog.json").read_text())


@dataclass(frozen=True, slots=True)
class Target:
    x: float
    y: float
    z: float
    close: float = 0.0

    def valid(self):
        return (
            -0.33 <= self.x <= 0.33
            and -0.22 <= self.y <= 0.16
            and 0.023 <= self.z <= 0.29
            and 0 <= self.close <= 1
        )


@dataclass(frozen=True, slots=True)
class Snapshot:
    step: int
    joints: tuple[tuple[float, ...], ...]
    normals: tuple[tuple[float, float], ...]
    cube: tuple[float, ...]  # xyz, xyzw
    velocity: tuple[float, ...]
    grounded: bool


class Backend(Protocol):
    """One isolated world. Reset belongs to simulation only."""

    def reset(self) -> None: ...
    def step(self, targets: tuple[Target, ...]) -> None: ...
    def read(self) -> Snapshot: ...


class Policy(Protocol):
    def sample(
        self, state: Snapshot, requested: tuple[Target, ...], arm: int
    ) -> tuple[Target, ...]: ...


def home(pack):
    return tuple(Target(*v) for v in pack["home_m"])


def ik(pack, arm: int, t: Target) -> tuple[float, ...]:
    if not t.valid() or not 0 <= arm < len(pack["home_m"]):
        raise ValueError("target outside bench")
    if pack["architecture"] == "cartesian":
        axes = (t.x, t.y, t.z)
    else:
        x, y, z = pack["shoulders_m"][arm]
        x, y, z = t.x - x, t.y - y, t.z + pack["tool_offset_m"] - z
        a, b = pack["links_m"]
        distance = math.hypot(x, y)
        c = (x * x + y * y + z * z - a * a - b * b) / (2 * a * b)
        if not -1 <= c <= 1 or distance < 0.03:
            raise ValueError("unreachable wrist")
        yaw = math.atan2(x, -y)
        elbow = math.acos(c)
        shoulder = -math.atan2(z, distance) - math.atan2(b * math.sin(elbow), a + b * c)
        axes = (yaw, shoulder, elbow, -shoulder - elbow, -yaw)
    if not all(lo <= v <= hi for v, (lo, hi) in zip(axes, pack["joint_limits"], strict=True)):
        raise ValueError("joint limit")
    return (*axes, 0.025 * t.close, 0.025 * t.close)


def demo(pack, seconds: float, grasp=True):
    def ramp(start, end):
        x = min(1, max(0, (seconds - start) / (end - start)))
        return x * x * (3 - 2 * x)

    first, *rest = home(pack)
    d = ramp(0.55, 1.6)
    return (
        Target(
            first.x + (START[0] - first.x) * d + 0.28 * ramp(6.9, 8.65),
            first.y + (START[1] - first.y) * d,
            first.z
            + (0.028 - first.z) * d
            + 0.143 * ramp(2.45, 3.48)
            - 0.131 * ramp(8.65, 9.64)
            + 0.14 * ramp(10.35, 11.3),
            float(grasp) * ramp(1.7, 2.15) * (1 - ramp(9.75, 10.1)),
        ),
        *rest,
    )
