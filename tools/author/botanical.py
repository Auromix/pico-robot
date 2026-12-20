"""Three-dimensional, seeded plant growth. No billboarded leaves."""

from math import cos, pi, sin
from random import Random

from design import Form


def step(p, length, azimuth, rise):
    flat = length * cos(rise)
    return p[0] + flat * cos(azimuth), p[1] + flat * sin(azimuth), p[2] + length * sin(rise)


def sprig(d, rng, root, bearing, tilt, height, pairs, reach, shade):
    here = root
    for node in range(1, pairs + 1):
        f = node / pairs
        yaw = bearing + 0.206 * sin(f * 3 + root[0])
        end = step(here, height / pairs, yaw, tilt + 0.28 * sin(2.2 * f) - 0.24 * f * f)
        d.rod(shade, here, end, reach * (0.027 - f * 0.018), 5)
        for s in (-1, 1):
            pointing = yaw + (1.14 - 0.55 * f) * s + rng.uniform(-0.38, 0.38)
            lean = 0.32 + tilt * 0.31 + rng.uniform(-0.45, 0.55)
            if node == pairs and s < 0:
                lean += 0.17
            length = reach * rng.uniform(0.72, 1.07) * (1.12 - 0.36 * f)
            dark = rng.choice(["sage", "barkleaf", "sage", "moss", "fern"])
            d.add(
                Form(
                    "olive_leaf",
                    dark,
                    end,
                    (length, 0.276 * length, 0.178 * length),
                    (rng.uniform(-0.83, 0.83), -lean, pointing),
                    data=(rng.uniform(0, 6),),
                )
            )
        here = end


def olive(d):
    rng = Random(571)
    for i in range(4):
        a = i * 2.39 + 0.57
        root = (0.009 * cos(a), 0.009 * sin(a), 0.061)
        bend = step(root, 0.084, a, 1.456)
        d.rod("nut", root, bend, 0.0027, 7)
        reach = [0.261, 0.248, 0.19, 0.213][i]
        sprig(d, rng, bend, a, [1.03, 0.86, 1.531, 0.753][i], reach, 6, 0.086, "stem")
        branch = step(bend, reach * 0.353, a, 1.13)
        d.rod("stem", bend, branch, 0.00155, 5)
        sprig(d, rng, branch, a - 0.857, 0.593, reach * 0.543, 3, 0.065, "stem")


def tree(d, x, y, base):
    """Airy indoor olive. Raked terracotta, soil and forked, curved branches."""
    rng = Random(1173)
    d.lathe(
        "terra",
        x,
        y,
        base,
        [
            (0, 0),
            (0.178, 0),
            (0.193, 0.012),
            (0.195, 0.03),
            (0.19, 0.037),
            (0.215, 0.159),
            (0.211, 0.273),
            (0.203, 0.317),
            (0.203, 0.347),
            (0.211, 0.35),
            (0.211, 0.361),
            (0.191, 0.366),
            (0.188, 0.359),
            (0.189, 0.342),
            (0.168, 0.28),
            (0, 0.261),
        ],
        36,
    )
    d.disk("soil", x, y, base + 0.317, 0.178, 0.019, 32)
    for i in range(32):
        a = i * 2.39
        r = rng.uniform(0.027, 0.149)
        d.oval(
            rng.choice(["latte", "nut", "terra", "bronze"]),
            x + r * cos(a),
            y + r * sin(a),
            base + 0.325,
            0.029,
            0.018,
            0.012,
            a,
            n=6,
        )
    root = (x, y, base + 0.313)
    joints = [root]
    for i in range(8):
        end = step(joints[-1], 0.112, 2.396 * i, 1.22 + 0.109 * sin(i))
        d.rod("nut", joints[-1], end, 0.023 - 0.00185 * i, 9)
        joints.append(end)
    for i in range(13):
        bearing = 2.39996 * i + 0.914
        a = joints[4 + (i % 5)]
        tilt = 0.281 + 0.029 * i + rng.uniform(0.12, 0.44)
        # The back side grows away from the adjacent east wall.
        drift = 0.735 if cos(bearing) > 0.37 else 1.0
        b = step(a, 0.195 * drift, bearing, tilt)
        c = step(b, (0.25 + 0.089 * sin(i)) * drift, bearing + 0.33, tilt + 0.35)
        d.rod("nut", a, b, 0.009, 7)
        d.rod("nut", b, c, 0.006, 7)
        for j in range(3):
            tx = bearing - 0.958 + j * 1.16
            p = b if not j else c
            length = rng.uniform(0.151, 0.28) * drift
            sprig(d, rng, p, tx, rng.uniform(0.257, 1.2), length, 5, 0.118, "stem")


def flower(d, x, y, z, facing, scale):
    """A thin stoneware lip holds a sprig with cupped petals around a warm anther."""
    color = "ivory"
    for i in range(7):
        a = i * 2 * pi / 7 + facing
        d.oval(
            color,
            x + cos(a) * scale * 0.46,
            y + sin(a) * scale * 0.46,
            z + 0.24 * scale,
            1.13 * scale,
            0.647 * scale,
            0.249 * scale,
            a,
            roll=-0.338 - 0.125 * cos(i),
            n=7,
        )
    d.oval("honey", x, y, z + 0.41 * scale, scale * 0.6, scale * 0.61, scale * 0.48, n=7)
