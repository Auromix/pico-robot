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
        d.rod("nut", (root[0], root[1], -0.115), root, 0.0027, 7)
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


def bouquet(d, x, y, base):
    """Five cut cosmos blooms with asymmetrical stems and narrow foliage."""
    heads = [
        (-0.117, -0.06, 0.117, -2.48, 0.95, 0.037),
        (0.104, -0.027, 0.153, -1.04, 0.62, 0.034),
        (-0.014, 0.044, 0.221, -2.18, 0.52, 0.044),
        (-0.077, 0.114, 0.188, 2.08, 0.41, 0.03),
        (0.002, -0.095, 0.079, -2.2, 1.06, 0.039),
    ]
    for i, (dx, dy, z, heading, tilt, radius) in enumerate(heads):
        phase = i * 2.11

        def point(t, dx=dx, dy=dy, z=z, phase=phase):
            bend = t * t * (2.19 - 1.19 * t)
            return (
                x + dx * (0.133 + 0.867 * bend) + 0.013 * sin(t * pi) * cos(phase),
                y + dy * (0.133 + 0.867 * bend) + 0.011 * sin(t * pi * 2) * sin(phase),
                -0.043 + (z + 0.043) * t,
            )

        # Start inside the flat foot and keep the cut end square.
        x0, y0 = x + dx * 0.083, y + dy * 0.083
        knots = [(x0, y0, base), (x0, y0, base + 0.016)] + [point(j / 7) for j in range(8)]
        d.add(
            Form(
                "cut_stem",
                "stem",
                (x, y, 0),
                (0.25, 0.25, 0.4),
                data=([[a - x, b - y, c] for a, b, c in knots],),
            )
        )
        for k in range(3):
            a = phase + k * 2.4
            p = point((2 + k) / 7)
            tip = step(p, 0.041, a, 0.43 + 0.30 * sin(phase + k))
            d.rod("stem", p, tip, 0.00087, 5)
            for branch in (-1, 0, 1):
                angle = a + 0.56 * branch
                length = 0.047 + 0.011 * cos(i + phase + k + branch)
                d.add(
                    Form(
                        "olive_leaf",
                        ["barkleaf", "sage", "moss"][branch + 1],
                        tip,
                        (length, 0.012 + 0.003 * branch, 0.018),
                        (phase * 0.11 + 0.4 * branch, -0.59 - 0.22 * branch, angle),
                        data=(a * 3,),
                    )
                )
        pos = (x + dx, y + dy, z)
        rotation = (0, tilt, heading)
        size = (radius * 2, radius * 2, radius * 0.5)
        d.add(Form("ray_florets", "petal", pos, size, rotation, data=(phase,)))
        d.add(Form("disc_florets", "pollen", pos, size, rotation, data=(phase,)))
        d.add(
            Form(
                "sphere",
                "honey",
                pos,
                (radius * 0.45, radius * 0.45, radius * 0.31),
                rotation,
                data=(12,),
                smooth=True,
            )
        )


def bloom(mesh):
    """Cup each petal along the midrib and lift the tips off the receptacle."""
    phase = mesh.detail
    radius = mesh.size[0] * 0.5
    if mesh.form["kind"] == "ray_florets":
        for k in range(8):
            a = phase + k * pi * 0.25 + 0.032 * cos(phase + k * 1.6)
            length = radius * (0.91 + 0.045 * sin(k * 1.8 + phase))
            twist = 0.08 * sin(phase * 1.3 + k * 7.33)
            rise = 0.19 + 0.09 * sin(2.8 * k + phase)

            def panel(s, t, a=a, length=length, twist=twist, rise=rise):
                q = t * 2 - 1
                # Scalloped shoulders and a tiny notch in the edge of the ray.
                w = 0.075 + 0.229 * sin(pi * (s * 0.72 + 0.026)) ** 0.87
                r = s + 0.107 - s**5 * (0.062 * q * q + 0.034 * cos(q * 2 * pi))
                y = q * w + 0.033 * s * s * sin(phase + a)
                z = (
                    0.027
                    + s * rise
                    + 0.058 * sin(s * pi * 1.45)
                    + twist * q * s
                    + 0.087 * q * q * s
                )
                z += 0.019 * cos(9 * q + a) * s + 0.011 * sin(17 * q - s) * s
                return (
                    length * (cos(a) * r - sin(a) * y),
                    length * (sin(a) * r + cos(a) * y),
                    length * z,
                ), (length * s, length * y)

            mesh.sheet(5, 6, panel, 0.00034, (0, 0, -1))
    else:
        # Short raised florets break up the silhouette of the centre.
        for k in range(23):
            a = k * 2.39996 + phase
            r = 0.193 * ((k + 0.5) / 23) ** 0.5
            height = 0.119 + 0.085 * (1 - r / 0.2) + 0.012 * sin(k)

            def stamen(s, t, a=a, r=r, height=height):
                w = 0.023 * (1 - 0.81 * t**4)
                return (
                    radius * (cos(a) * r + cos(s * 2 * pi) * w),
                    radius * (sin(a) * r + sin(s * 2 * pi) * w),
                    radius * (0.032 + t * height),
                ), (s, t)

            mesh.rect(5, 2, stamen)
