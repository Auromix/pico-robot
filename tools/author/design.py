"""Offline geometry IR. No executable code is ever loaded from an installed pack."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field


@dataclass
class Form:
    kind: str
    material: str
    center: tuple
    size: tuple
    rotation: tuple = (0, 0, 0)
    edge: float = 0
    data: tuple = ()
    smooth: bool = False


@dataclass
class Studio:
    parts: list = field(default_factory=list)
    solid: list = field(default_factory=list)
    group: str = "Architecture"
    index: int = -1
    seed: int = 248
    assemblies: dict = field(default_factory=dict)

    def __post_init__(self):
        self.rng = random.Random(self.seed)

    def mark(self, node=""):
        # Optional names for reusable fixed furniture. These markers must never
        # split the in-game render batches or alter the collision catalogue.
        self.assemblies[len(self.parts)] = node

    def add(self, form, solid=False):
        if any(x <= 0 or not math.isfinite(x) for x in form.size):
            raise ValueError((self.group, form))
        self.parts.append((self.group, self.index, form))
        if solid:
            if self.index != -1:
                raise ValueError("Use a local collider in the asset file")
            self.solid.append(
                {
                    "center": form.center,
                    "size": form.size,
                    "yaw": form.rotation[2],
                    "pitch": form.rotation[0],
                    "roll": form.rotation[1],
                    "shape": form.kind,
                }
            )

    def box(self, m, x, y, z, a, b, h, r=0.007, yaw=0, solid=False, tilt=0, roll=0):
        self.add(Form("box", m, (x, y, z), (a, b, h), (tilt, roll, yaw), r), solid)

    def fillet(self, m, x, y, z, a, b, h, r, *, repeat=1.0, segments=3):
        # Precision radii on objects inspected at fingertip distance.
        self.add(Form("box", m, (x, y, z), (a, b, h), edge=r, data=(segments, repeat)))

    def disk(self, m, x, y, z, r, h, n=24, tilt=0, roll=0, solid=False):
        self.add(
            Form(
                "cylinder", m, (x, y, z), (2 * r, 2 * r, h), (tilt, roll, 0), data=(n,), smooth=True
            ),
            solid,
        )

    def rod(self, m, a, b, r=0.015, n=10):
        length = math.dist(a, b)
        self.add(
            Form(
                "beam",
                m,
                tuple((x + y) * 0.5 for x, y in zip(a, b)),
                (2 * r, 2 * r, length),
                data=(tuple(y - x for x, y in zip(a, b)), n),
                smooth=True,
            )
        )

    def oval(self, m, x, y, z, w, d, h, yaw=0, tilt=0, roll=0, n=12):
        self.add(Form("sphere", m, (x, y, z), (w, d, h), (tilt, roll, yaw), data=(n,), smooth=True))

    def lathe(self, m, x, y, z, profile, n=32):
        r = max(a[0] for a in profile)
        self.add(
            Form(
                "lathe",
                m,
                (x, y, z),
                (2 * r, 2 * r, max(b for _, b in profile) - min(b for _, b in profile)),
                data=(tuple(profile), n),
                smooth=True,
            )
        )

    def pot(self, x, y, z, scale=1, material="terra", leaves=18):
        k = scale
        self.lathe(
            material,
            x,
            y,
            z,
            [
                (a * k, b * k)
                for a, b in [
                    (0, 0),
                    (0.13, 0),
                    (0.156, 0.013),
                    (0.19, 0.31),
                    (0.18, 0.33),
                    (0.167, 0.328),
                    (0.155, 0.29),
                    (0, 0.29),
                ]
            ],
            20,
        )
        self.disk("soil", x, y, z + 0.296 * k, 0.156 * k, 0.009 * k)
        for i in range(leaves):
            a = i * math.pi * 0.764 + c(self.rng, 0, 0.2)
            s = c(self.rng, 0.11, 0.38) * k
            h = k * c(self.rng, 0.44, 1.25)
            x1, y1 = x + s * math.cos(a), y + s * math.sin(a)
            self.rod(
                "stem",
                (x + 0.02 * k * math.cos(a), y + 0.02 * k * math.sin(a), z + 0.293 * k),
                (x1, y1, z + h),
                0.0055 * k,
                6,
            )
            for j in range(2):
                angle = a + (0.6 if j == 1 else -0.6)
                v = self.rng.choice(["ivy", "kelp", "moss"])
                frac = 1.0 if j == 0 else 0.73
                start = (
                    x + (x1 - x) * frac,
                    y + (y1 - y) * frac,
                    z + 0.293 * k + (h - 0.293 * k) * frac,
                )
                self.add(
                    Form(
                        "leaf",
                        v,
                        start,
                        (self.rng.uniform(0.22, 0.371) * k, 0.137 * k, 0.137 * k),
                        (self.rng.uniform(-0.7, 0.7), self.rng.uniform(-0.78, 0.45), angle),
                        data=(h,),
                    )
                )

    def books(self, x, y, z, n, yaw=0):
        for _ in range(n):
            w = self.rng.uniform(0.027, 0.063)
            h = self.rng.uniform(0.21, 0.31)
            self.box(
                self.rng.choice(
                    ["pages", "paper", "forest", "clay", "ink", "honey", "lipstick", "sand"]
                ),
                x + w * 0.5,
                y,
                z + h * 0.5,
                w - 0.002,
                0.174,
                h,
                0.003,
                yaw,
            )
            self.box("gold", x + w * 0.5, y - 0.088, z + h * 0.72, w * 0.72, 0.001, 0.009, 0)
            x += w

    def picture(self, x, y, z, w, h, sign=1):
        self.box("nut", x, y, z, w, 0.045, h, 0.008)
        self.box("chalk", x, y - 0.025 * sign, z, w - 0.045, 0.013, h - 0.045, 0.002)
        gallery = {"Suite": 0, "Guest": 1, "Playroom": 2, "Library": 4, "Reading": 3}
        index = gallery.get(self.group, 5 if x < 10 else 4)
        y0 = (index // 2) * 656 + 8
        x0 = 1024 * (index % 2) + 8
        crop = (x0, y0, x0 + 1008, 2040 if index >= 4 else y0 + 640)
        self.add(
            Form(
                "print",
                "art",
                (x, y - 0.034 * sign, z),
                (w * 0.846, h * 0.817, 0.0001),
                (math.pi * 0.5, 0, 0 if sign > 0 else math.pi),
                data=(crop, 0),
            )
        )

    def pendant(self, x, y, z, r):
        self.rod("bronze", (x, y, 2.06), (x, y, z), 0.007)
        self.disk("bronze", x, y, z + 0.06, 0.032, 0.129)
        self.lathe(
            "linen",
            x,
            y,
            z,
            [(0, 0.09), (0.3 * r, 0.092), (0.95 * r, 0.038), (r, 0.015), (0.99 * r, 0), (0, 0)],
            24,
        )
        self.disk("light", x, y, z - 0.002, r * 0.88, 0.006, 28)

    def cushion(
        self,
        m,
        x,
        y,
        z,
        w,
        b,
        h,
        r=0.061,
        yaw=0,
        tilt=0,
        roll=0,
        solid=False,
        welt=True,
        *,
        detail=None,
    ):
        phase = self.rng.random() if detail is None else detail
        seat = Form("seat", m, (x, y, z), (w, b, h), (tilt, roll, yaw), r, (phase,))
        self.add(seat)
        if welt:
            self.add(
                Form(
                    "welt",
                    (
                        m + "_welt"
                        if m in ("boucle", "twine", "leather")
                        else "leather_edge"
                        if m == "leather_dark"
                        else "piping"
                    ),
                    (x, y, z),
                    (w, b, h),
                    (tilt, roll, yaw),
                    r,
                    (phase,),
                )
            )
        if solid:
            self.solid.append(
                {
                    "center": (x, y, z),
                    "size": (w, b, h),
                    "yaw": yaw,
                    "pitch": tilt,
                    "roll": roll,
                    "shape": "box",
                }
            )

        return seat

    def pillow(self, m, x, y, z, yaw=0, k=1, tilt=-0.31, roll=0):
        phase = self.rng.random()
        dims = (0.501 * k, 0.225 * k, 0.488 * k)
        for kind in ["pillow", "pillow_trim"]:
            self.add(Form(kind, m, (x, y, z), dims, (tilt, roll, yaw), data=(phase,)))


def c(random_, a, b):
    return random_.uniform(a, b)
