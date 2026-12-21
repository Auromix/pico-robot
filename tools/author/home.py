"""Cloud Home. Independent geometry in metres. Z=0 is the island worktop."""

import math

import bindery
import botanical
import craft
import finishing
from design import Form, Studio
from household import furnish

A = math.pi / 2
F = -0.80
H = 2.08


def partitions(d):
    d.group = "Shell"
    # Full floor and ceiling, with separate flush finish layers.
    d.box("floor", 7, -1.7, F - 0.09, 20.04, 12.44, 0.18, 0, solid=True)
    d.box("chalk", 7, -1.7, H + 0.05, 20.04, 12.44, 0.1, 0, solid=True)

    def wall(x, y, w, b, finish="plaster", bottom=F, top=H, base=True):
        d.box(finish, x, y, (top + bottom) / 2, w, b, top - bottom, 0.002, solid=True)
        if base:
            d.box("linen", x, y, F + 0.045, w + 0.022, b + 0.022, 0.09, 0.004)
            d.box("shadow", x, y, F + 0.093, w + 0.004, b + 0.004, 0.005, 0.001)

    def header(x, y, w, b, yaw=0):
        wall(x, y, w, b, "plaster", 1.58, H, False)
        d.box("oak", x, y, 1.569, w + 0.04, b + 0.04, 0.025, 0.002)
        for s in (-1, 1):
            d.box(
                "oak",
                x + s * (w * 0.5 + 0.005) * math.cos(yaw),
                y + s * (b * 0.5 + 0.005) * math.sin(yaw),
                0.381,
                0.034,
                b + 0.035 if not yaw else w + 0.035,
                2.37,
                0.002,
                yaw,
            )

    # West wall, entrance, passage. 1.05 m to 1.45 m clear width.
    wall(-3, -1.7, 0.16, 12.4)
    wall(17, -1.7, 0.16, 12.4)
    for x in [1, 4.5, 8.5, 12.9]:
        wall(x, -5.7, 0.136, 4.4)
    for y, openings, end in [
        (
            -3.5,
            [(-0.94, 0.22), (1.79, 3.22), (5.5, 6.82), (9.07, 10.37), (13.12, 14.38)],
            17,
        ),
        (-2.1, [(1.26, 3.64), (9.96, 11.06), (13.08, 14.37)], 17),
    ]:
        start = -3
        for left, right in openings:
            wall((start + left) / 2, y, left - start, 0.16)
            header((left + right) / 2, y, right - left, 0.16)
            start = right
        wall((start + end) / 2, y, end - start, 0.16)
    wall(9.8, 1.2, 0.16, 6.6)
    wall(11.2, 1.3, 2.8, 0.137)
    wall(12.6, -0.1, 0.15, 4.0)
    header(12.6, 2.5, 0.15, 1.2, A)
    wall(12.6, 3.8, 0.15, 1.4)
    # Window openings and solid returns on both facades.
    for y, spans in [
        (4.5, [(-2.3, 2.8), (3.1, 9.47), (10.22, 12.05), (13.14, 16.58)]),
        (-7.9, [(-2.38, 0.32), (4.96, 8.12), (9.07, 12.44), (13.66, 16.55)]),
    ]:
        start = -3
        side = 1 if y > 0 else -1
        for left, right in spans:
            wall((left + start) / 2, y, left - start, 0.168)
            width = right - left
            mid = (left + right) * 0.5
            floor = F + 0.106 if y > 0 and left < 10 else F + 0.58
            wall(mid, y, width, 0.16, "plaster", F, floor)
            wall(mid, y, width, 0.16, "plaster", 1.95, H, False)
            z = (floor + 1.95) / 2
            d.solid.append(
                {
                    "center": (mid, y, z),
                    "size": (width, 0.027, 1.95 - floor),
                    "yaw": 0,
                    "shape": "box",
                }
            )
            d.box("stone", mid, y - 0.05 * side, floor + 0.012, width, 0.26, 0.024, 0.004)
            n = math.ceil(width / 1.59)
            for i in range(n + 1):
                d.box(
                    "bronze",
                    left + width * i / n,
                    y,
                    z,
                    0.047,
                    0.082,
                    1.95 - floor,
                    0.004,
                )
            for level in [1.94, floor + 0.025]:
                d.box("bronze", mid, y, level, width, 0.081, 0.034, 0.003)
            if left > 10 and left < 12.1:
                for j in range(26):
                    d.box(
                        "sand",
                        mid,
                        y - 0.075,
                        1.82 - j * 0.061,
                        width,
                        0.078,
                        0.005,
                        0.001,
                        tilt=-0.31,
                    )
            else:
                # Folded linen drapes with a brass rail and a loose hem.
                d.rod(
                    "bronze",
                    (left - 0.08, y - 0.218 * side, 1.985),
                    (right + 0.08, y - 0.218 * side, 1.985),
                    0.015,
                )
                for k in [-1, 1]:
                    cx = mid + k * (width * 0.5 - 0.14)
                    d.add(
                        Form(
                            "pleats",
                            "canvas",
                            (cx, y - 0.222 * side, 0.621),
                            (0.525, 0.136, 2.718),
                            data=(left * 0.2,),
                        )
                    )
                    d.add(
                        Form(
                            "pleats",
                            "ivory",
                            (cx - k * 0.26, y - 0.117 * side, 0.624),
                            (0.515, 0.071, 2.714),
                            data=(left * 0.5 + 0.3,),
                        )
                    )
            for k in [-1, 1]:
                d.box(
                    "bronze",
                    mid + k * (width / 2 - 0.021),
                    y,
                    0.62,
                    0.05,
                    0.104,
                    2.714,
                    0.003,
                )
            for dz in (floor + 0.019, floor + 0.034):
                d.box("bronze", mid, y - 0.087 * side, dz, width, 0.017, 0.009, 0.001)
            d.box(
                "bronze",
                mid - width * 0.5 + 0.048,
                y - 0.069 * side,
                0.34,
                0.033,
                0.054,
                0.188,
                0.005,
            )
            d.box(
                "bronze",
                mid - width * 0.5 + 0.088,
                y - 0.103 * side,
                0.308,
                0.108,
                0.019,
                0.013,
                0.006,
            )
            start = right
        wall((17 + start) / 2, y, 17 - start, 0.168)
    # Entrance door with handle, peephole and walnut surround.
    d.group = "Foyer"
    d.box("nut", 2.57, -7.77, 0.41, 1.56, 0.113, 2.42, 0.005, solid=True)
    d.box("oak", 2.57, -7.706, 0.384, 1.23, 0.024, 2.368, 0.004)
    d.box("nut", 2.57, -7.682, 0.388, 1.205, 0.029, 2.345, 0.002)
    d.box("ink", 3, -7.66, 0.112, 0.084, 0.033, 0.299, 0.008)
    d.rod("gold", (3, -7.612, 0.124), (2.785, -7.612, 0.124), 0.019)
    d.disk("bronze", 2.56, -7.665, 0.737, 0.018, 0.044, 12, A)
    d.box("nut", 1.362, -6.022, 0.565, 0.5, 2.66, 2.73, 0.007, solid=True)
    for i in range(6):
        d.box("oak", 1.606, -7.125 + 0.44 * i, 0.583, 0.039, 0.437, 2.688, 0.006)
    d.box("linen", 3.983, -5.81, -0.575, 0.673, 1.72, 0.45, 0.095, solid=True)
    d.box("nut", 3.983, -5.81, -0.372, 0.71, 1.81, 0.06, 0.018)
    d.cushion("sand", 3.983, -5.83, -0.312, 0.64, 1.253, 0.088, 0.043)
    d.disk("gold", 4.389, -5.712, 0.484, 0.59, 0.025, 48, roll=A)
    d.disk("mirror", 4.367, -5.712, 0.484, 0.562, 0.031, 48, roll=A)
    d.pendant(2.7, -5.8, 1.61, 0.32)
    d.picture(7, -2.214, 0.559, 1.315, 1.41)
    d.picture(11.78, -2.214, 0.53, 0.826, 1.195)
    # Shallow perimeter soffits casting a shadow line.
    for x, y, w, b in [
        (3.4, -1.877, 12.8, 0.46),
        (3.4, 4.22, 12.8, 0.55),
        (-2.732, 1.2, 0.54, 6.5),
        (9.5, 1.2, 0.59, 6.5),
        (7, -2.38, 19.91, 0.416),
    ]:
        d.box("chalk", x, y, 2.004, w, b, 0.144, 0.002)
        d.box("light", x, y, 2.017, w + 0.018, b + 0.018, 0.009, 0.002)
    for x in [-2.3, 0.3, 2.7, 5.1, 7.5, 9.9, 12.3, 14.7]:
        d.disk("bronze", x, -2.883, 2.063, 0.074, 0.025, 20)
        d.disk("light", x, -2.883, 2.049, 0.054, 0.009, 20)


def seating(d, x, y, yaw, k=1, chair="tan"):
    def p(a, b, z):
        return (
            x + (a * math.cos(yaw) - b * math.sin(yaw)) * k,
            y + (a * math.sin(yaw) + b * math.cos(yaw)) * k,
            F + z * k,
        )

    for i in [-1, 1]:
        for j in [-1, 1]:
            d.rod(
                "nut",
                p(i * 0.216, j * 0.215, 0.014),
                p(i * 0.174, j * 0.166, 0.446),
                0.018 * k,
                10,
            )
            d.disk("bronze", *p(i * 0.216, j * 0.215, 0.011), 0.0189 * k, 0.021 * k, 12)
            d.disk("rubber", *p(i * 0.216, j * 0.215, 0.0024), 0.016 * k, 0.0048 * k, 10)
        d.rod("nut", p(i * 0.174, 0.178, 0.437), p(i * 0.184, 0.201, 0.698), 0.017 * k)
    d.box("nut", *p(0, 0, 0.418), 0.49 * k, 0.476 * k, 0.046 * k, 0.021 * k, yaw)
    d.cushion(
        chair,
        *p(0, 0, 0.462),
        0.514 * k,
        0.49 * k,
        0.084 * k,
        0.039 * k,
        yaw,
        solid=True,
    )
    for shape, shade in [
        ("bend", chair),
        ("chair_seam", "leather_edge" if chair == "tan" else "forest"),
    ]:
        d.add(
            Form(
                shape,
                shade,
                p(0, 0, 0.729),
                (0.596 * k, 0.241 * k, 0.244 * k),
                (0, 0, yaw),
            )
        )
    for i in [-1, 1]:
        d.oval(
            "gold",
            *p(i * 0.183, 0.24, 0.681),
            0.016 * k,
            0.017 * k,
            0.016 * k,
            yaw,
            n=10,
        )
        d.rod("walnut", p(0.19 * i, -0.16, 0.33), p(0.19 * i, 0.165, 0.33), 0.013 * k, 8)
    d.rod("walnut", p(-0.195, 0.167, 0.34), p(0.195, 0.167, 0.34), 0.019 * k, 8)
    d.solid.append(
        {
            "center": p(0, 0.212, 0.702),
            "size": (0.54 * k, 0.085 * k, 0.248 * k),
            "yaw": yaw,
            "shape": "box",
        }
    )


def kitchen(d):
    d.group = "Kitchen"
    # The island stops short of the two standing robots. A demountable bridge
    # for the tabletop arm is generated from its pack at runtime.
    d.box("stone", 0, -0.111, -0.021, 1.905, 0.607, 0.042, 0.009, solid=True)
    d.box("nut", 0, -0.111, -0.746, 1.73, 0.466, 0.108, 0.008, solid=True)
    d.box("nut", 0, 0.133, -0.373, 1.774, 0.074, 0.66, 0.003, solid=True)
    for x in [-0.909, -0.359, 0.275, 0.919]:
        d.box("nut", x, -0.134, -0.366, 0.041, 0.524, 0.654, 0.006, solid=True)
    for x in [-0.93, 0.93]:
        d.box("stone", x, -0.111, -0.408, 0.044, 0.594, 0.767, 0.007, solid=True)
    for i in range(22):
        d.box("nut", -0.313 + i * 0.0257, -0.383, -0.374, 0.021, 0.034, 0.65, 0.004)
    for z in [-0.666, -0.352]:
        d.box("oak", -0.635, -0.125, z, 0.493, 0.469, 0.025, 0.003)
    d.box("nut", 0.597, -0.38, -0.476, 0.561, 0.029, 0.458, 0.005, solid=True)
    d.box("nut", -0.04, -0.305, -0.378, 0.566, 0.108, 0.64, 0.005, solid=True)
    d.box("light", 0, -0.37, -0.056, 1.808, 0.016, 0.009, 0.002)
    # A low breakfast stool and a ceramic plant, outside the reachable strip.
    d.pot(0.836, -0.074, 0, 0.42, "linen", 12)
    d.pendant(-0.46, -0.061, 1.406, 0.148)
    d.pendant(0.452, -0.061, 1.34, 0.148)
    # Tall larder and integrated refrigerator looking east.
    d.box("walnut", -2.641, 0.764, 0.493, 0.513, 0.728, 2.563, 0.012, solid=True)
    for y in [0.408, 1.124]:
        d.box("nut", -2.613, y, 0.41, 0.592, 0.041, 2.4, 0.004)
    for z in [-0.65, -0.31, 0.03, 0.37, 0.71, 0.98]:
        d.box("ivory", -2.371, 0.764, z, 0.043, 0.641, 0.026, 0.004)
    d.box("nut", -2.559, 0.758, 1.47, 0.523, 0.696, 0.862, 0.005, solid=True)
    d.box("stone", -2.644, -0.754, 0.046, 0.645, 2.197, 0.06, 0.006, solid=True)
    d.box("nut", -2.669, -0.754, -0.385, 0.562, 2.183, 0.79, 0.005, solid=True)
    for j in range(4):
        y = -1.567 + j * 0.539
        for m in range(3):
            d.box("nut", -2.358, y, -0.62 + m * 0.246, 0.052, 0.532, 0.238, 0.004)
            d.box("bronze", -2.329, y, -0.53 + m * 0.246, 0.019, 0.156, 0.011, 0.003)
        d.box("oak", -2.727, y, 1.386, 0.414, 0.53, 1.025, 0.003)
    d.box("stone", -2.89, -0.754, 0.449, 0.047, 2.19, 0.765, 0.003)
    d.box("light", -2.571, -0.754, 0.864, 0.036, 2.097, 0.016, 0.002)
    d.box("ink", -2.63, -1.27, 0.084, 0.429, 0.707, 0.016, 0.006)
    for y in [-1.46, -1.08]:
        d.disk("chrome", -2.613, y, 0.095, 0.147, 0.004, 32)
        d.disk("ink", -2.613, y, 0.097, 0.14, 0.004, 32)
    d.lathe(
        "terra",
        -2.601,
        -1.104,
        0.097,
        [(0, 0), (0.127, 0), (0.148, 0.137), (0.137, 0.15), (0, 0.15)],
    )
    d.disk("bronze", -2.601, -1.104, 0.253, 0.137, 0.015)
    d.disk("nut", -2.601, -1.104, 0.274, 0.037, 0.031)
    for y in [-1.284, -0.929]:
        d.box("nut", -2.60, y, 0.207, 0.07, 0.087, 0.029, 0.01)
    d.box("nut", -2.625, 2.454, -0.421, 0.58, 2.47, 0.737, 0.005, solid=True)
    for x, w in [(-2.871, 0.11), (-2.342, 0.108)]:
        d.box("stone", x, 2.454, 0.052, w, 2.49, 0.046, 0.004, solid=True)
    for y, b in [(1.59, 0.762), (3.1665, 1.065)]:
        d.box("stone", -2.607, y, 0.052, 0.421, b, 0.046, 0.003, solid=True)
    d.solid.append(
        {
            "center": (-2.607, 2.304, -0.036),
            "size": (0.42, 0.665, 0.009),
            "shape": "box",
        }
    )
    for i in range(5):
        d.box("oak", -2.318, 1.471 + 0.4911 * i, -0.365, 0.026, 0.484, 0.764, 0.004)
    d.rod("gold", (-2.827, 2.252, 0.075), (-2.827, 2.252, 0.464), 0.021)
    d.rod("gold", (-2.827, 2.252, 0.457), (-2.582, 2.252, 0.457), 0.02)
    d.rod("gold", (-2.582, 2.252, 0.457), (-2.582, 2.252, 0.39), 0.02)
    d.pot(-2.61, 3.39, 0.075, 0.474, "chalk", 11)
    # Dining, woven seats and turned wood pedestals.
    d.group = "Dining"
    d.mark("dining_set/top")
    d.box("oak", 0, 2.68, -0.081, 2.145, 1.003, 0.072, 0.035, solid=True)
    chair_number = 0
    for x in [-0.617, 0.617]:
        d.mark("dining_set/left_pedestal" if x < 0 else "dining_set/right_pedestal")
        d.lathe(
            "nut",
            x,
            2.68,
            F,
            [
                (0, 0),
                (0.252, 0),
                (0.263, 0.023),
                (0.237, 0.061),
                (0.148, 0.47),
                (0.17, 0.604),
                (0.299, 0.687),
                (0, 0.687),
            ],
        )
        d.solid.append(
            {
                "center": (x, 2.68, -0.46),
                "size": (0.447, 0.447, 0.678),
                "yaw": 0,
                "shape": "cylinder",
            }
        )
        for y, t in [(3.424, 0), (1.962, math.pi)]:
            chair_number += 1
            d.mark(f"dining_set/dining_chair_{chair_number}")
            seating(d, x, y, t, 0.952)
    for i in [-1, 1]:
        chair_number += 1
        d.mark(f"dining_set/dining_chair_{chair_number}")
        seating(d, 1.307 * i, 2.68, -A * i)
    d.mark()
    d.pendant(0.083, 2.68, 1.294, 0.447)
    d.lathe(
        "jade",
        0.585,
        2.699,
        -0.045,
        [
            (0, 0),
            (0.076, 0),
            (0.101, 0.037),
            (0.122, 0.135),
            (0.104, 0.192),
            (0.043, 0.245),
            (0.04, 0.337),
            (0.034, 0.34),
            (0.031, 0.33),
            (0, 0.21),
        ],
        24,
    )
    for i in range(9):
        t = d.rng.random() * 6.28
        h = d.rng.uniform(0.408, 0.712)
        x, y = 0.585 + 0.194 * math.cos(t), 2.699 + 0.194 * math.sin(t)
        d.rod("stem", (0.585, 2.699, 0.22), (x, y, h), 0.003)
        d.add(
            Form(
                "leaf",
                "ivy",
                (x, y, h),
                (0.139, 0.073, 0.046),
                (0.28, -0.372, t),
                data=(h,),
            )
        )
        for frac, j in [(0.43, -1), (0.67, 1)]:
            d.add(
                Form(
                    "leaf",
                    "moss",
                    (
                        0.585 + (x - 0.585) * frac,
                        2.699 + (y - 2.699) * frac,
                        0.22 + (h - 0.22) * frac,
                    ),
                    (0.12, 0.05, 0.036),
                    (0.19, -0.35, t + 0.9 * j),
                    data=(h + frac,),
                )
            )


def lounge(d):
    from salon import living

    living(d)
    # Wall-mounted television, linear backlight and recessed sideboard.
    d.box("nut", 6.71, -1.982, 0.538, 5.029, 0.102, 2.672, 0.004, solid=True)
    for j in range(42):
        d.box("oak", 4.247 + j * 0.117, -1.931, 0.543, 0.109, 0.018, 2.65, 0.005)
    d.box("stone", 6.212, -1.889, 0.704, 3.261, 0.076, 1.959, 0.012)
    d.box("light", 6.212, -1.893, 0.704, 3.28, 0.045, 1.979, 0.004)
    d.box("ink", 6.214, -1.796, 0.535, 2.054, 0.088, 1.179, 0.021, solid=True)
    d.box("screen", 6.214, -1.747, 0.535, 2.013, 0.018, 1.133, 0.004)
    d.box("nut", 6.787, -1.764, -0.754, 4.808, 0.282, 0.073, 0.002)
    d.box("walnut", 6.179, -1.789, -0.385, 3.68, 0.291, 0.631, 0.005, solid=True)
    d.box("walnut", 8.896, -1.789, -0.385, 0.678, 0.291, 0.631, 0.005, solid=True)
    d.box("walnut", 8.288, -1.914, -0.385, 0.54, 0.036, 0.631, 0.005, solid=True)
    d.box("travertine", 6.787, -1.76, -0.054, 4.946, 0.374, 0.036, 0.008, solid=True)
    for i in range(10):
        x = 4.483 + i * 0.484
        if abs(x - 8.288) > 0.386:
            d.box("nut", x, -1.624, -0.398, 0.474, 0.039, 0.642, 0.007)
    d.pot(8.699, -1.749, -0.035, 0.633, "clay", 12)
    d.books(4.594, -1.724, -0.035, 7)
    d.picture(-0.321, -1.983, 0.537, 2.362, 1.504, sign=-1)
    # Reading niche and pendant in the connector.
    d.box("nut", 2.97, 3.863, -0.554, 0.585, 1.112, 0.454, 0.018, solid=True)
    d.box("tan", 2.97, 3.853, -0.284, 0.576, 1.067, 0.085, 0.04)
    d.pendant(3, 3.6, 1.245, 0.165)


def bedroom(d, x, y, face, style, width):
    # Headboard along X. face +1 points south (towards decreasing Y).
    f = face
    k = 0 if f > 0 else math.pi
    d.box("weave", x, y - f * 0.442, -0.79, width + 0.917, 2.192, 0.019, 0.008)
    model = {"Suite": "primary_bed", "Guest": "guest_bed", "Playroom": "single_bed"}[d.group]
    d.mark(model + "/bedstead")
    # Foot-end glides sit on the rug. At the head they reach the timber floor.
    for s in [-1, 1]:
        for dy, floor in [(-0.832, -0.7805), (0.861, F)]:
            top = -0.763
            d.disk(
                "rubber",
                x + 0.383 * width * s,
                y + f * dy,
                (top + floor) * 0.5,
                0.043,
                top - floor,
                16,
            )
    d.box("nut", x, y, -0.595, width + 0.082, 2.15, 0.348, 0.059, solid=True)
    d.mark(model + "/mattress")
    d.box("chalk", x, y, -0.388, width + 0.018, 2.071, 0.255, 0.106, solid=True)
    d.box("linen", x, y - f * 0.346, -0.283, width - 0.036, 1.355, 0.288, 0.121)
    craft.throw(d, x, y, width, face, style, model)
    for i, s in enumerate([-1, 1], 1):
        d.mark(f"{model}/sleep_pillow_{i}")
        # The case lies directly on the mattress. The embroidered end
        # points outwards, clear of the other pillow in the pair.
        detail = (d.rng.random(), s < 0)
        for kind, surface in (("case", "percale"), ("casework", "linen")):
            d.add(
                Form(
                    kind,
                    surface,
                    (x + s * 0.232 * width, y + f * 0.698, -0.1635),
                    (0.43 * width, 0.518, 0.194),
                    (0, 0, s * 0.051),
                    data=detail,
                )
            )
        d.mark(f"{model}/linen_sham_{i}")
        d.pillow("linen", x + s * 0.236 * width, y + f * 0.751, 0.114, k + s * 0.105, 0.861)
        d.mark(f"{model}/accent_{i}")
        d.pillow(style, x + s * 0.245 * width, y + f * 0.479, 0.061, k - s * 0.092, 0.722)
    d.mark(model + "/headboard")
    d.box("oak", x, y + f * 1.154, -0.205, width + 0.397, 0.156, 1.127, 0.045, solid=True)
    for j in range(6):
        d.box(
            "sand",
            x + (j - 2.5) * width / 6,
            y + f * 1.071,
            -0.127,
            width / 6 - 0.006,
            0.087,
            0.832,
            0.038,
        )
    d.mark()
    d.box("nut", x, y + f * 1.277, 0.55, width + 0.48, 0.108, 2.692, 0.007, solid=True)
    d.box("pale", x, y + f * 1.204, 0.55, width + 0.447, 0.058, 2.688, 0.007)
    d.picture(x, y + f * 1.176, 0.954, 1.478, 0.853, sign=f)
    for s in [-1, 1]:
        d.pendant(x + s * (width / 2 + 0.446), y + f * 0.778, 0.842, 0.141)


def rooms(d):
    d.group = "Suite"
    bedroom(d, 15.186, 2.55, 1, "forest", 1.987)
    for x in [13.67, 16.503]:
        d.box("nut", x, 3.31, -0.542, 0.59, 0.54, 0.515, 0.044, solid=True)
        d.box("travertine", x, 3.31, -0.27, 0.606, 0.552, 0.03, 0.012, solid=True)
        d.box("oak", x, 3.036, -0.461, 0.518, 0.052, 0.224, 0.005)
        craft.dresser_drawer(d, x, 3.012, -0.441)
    d.pot(16.567, 3.34, -0.255, 0.327, "terra", 10)
    d.box("nut", 15.718, -1.738, 0.884, 2.362, 0.63, 1.732, 0.005, solid=True)
    d.box("nut", 14.664, -1.738, -0.389, 0.254, 0.629, 0.812, 0.005, solid=True)
    d.box("nut", 16.128, -1.738, -0.389, 1.542, 0.629, 0.812, 0.005, solid=True)
    d.box("nut", 15.069, -1.973, -0.389, 0.559, 0.13, 0.812, 0.005, solid=True)
    for i in range(5):
        x = 14.581 + 0.512 * i
        d.box("oak", x, -1.41, 0.986, 0.503, 0.034, 1.68, 0.004)
        if i != 1:
            d.box("oak", x, -1.406, -0.336, 0.503, 0.041, 0.956, 0.003)
    d.box("stone", 15.725, -1.38, 0.078, 2.376, 0.126, 0.025, 0.005)
    d.box("linen", 15.23, 0.722, -0.59, 1.621, 0.552, 0.424, 0.128, solid=True)
    d.cushion("sand", 15.23, 0.722, -0.357, 1.633, 0.578, 0.149, 0.073)
    d.pot(16.538, -0.602, F, 0.989, "linen", 20)
    d.group = "Dressing"
    for x, b in [(10.185, 2.794), (12.229, 1.146)]:
        d.box("nut", x, 4.295 - b / 2, 0.543, 0.548, b, 2.677, 0.008, solid=True)
        for i in range(5):
            d.box(
                "oak",
                x + (0.268 if x < 11 else -0.268),
                4.288 - (i + 0.5) * b / 5,
                0.543,
                0.053,
                b / 5 - 0.01,
                2.62,
                0.004,
            )
    d.pendant(11.314, 2.811, 1.389, 0.239)
    d.group = "Guest"
    bedroom(d, 15.215, -6.094, -1, "indigo", 1.59)
    for x in [14.02, 16.511]:
        d.box("nut", x, -6.8, -0.576, 0.523, 0.457, 0.446, 0.021, solid=True)
        d.box("travertine", x, -6.8, -0.325, 0.529, 0.46, 0.054, 0.008, solid=True)
        d.box("oak", x, -6.564, -0.485, 0.459, 0.042, 0.181, 0.004)
        craft.dresser_drawer(d, x, -6.548, -0.442, -1)
    d.pot(13.492, -7.24, F, 0.986, "linen", 21)
    d.box("oak", 15.738, -3.913, 0.458, 2.263, 0.608, 2.503, 0.005, solid=True)
    for i in range(4):
        d.box("linen", 14.91 + i * 0.555, -4.219, 0.443, 0.549, 0.036, 2.47, 0.005)
        d.box("gold", 15.121 + i * 0.555, -4.247, 0.268, 0.009, 0.039, 0.547, 0.003)
    d.group = "Playroom"
    # A single, continuously woven field. A separate collision slab carries the toys.
    d.solid.append(
        {
            "center": (10, -6.19, -0.791),
            "size": (2.344, 2.205, 0.018),
            "yaw": 0,
            "pitch": 0,
            "roll": 0,
            "shape": "box",
        }
    )
    d.box("weave", 10, -6.19, -0.793, 2.344, 2.205, 0.014, 0.004)
    bindery.textured(
        d, (10, -6.19, -0.782), (2.337, 2.198), (6, 6, 1018, 1018), tilt=0, yaw=math.pi
    )
    bedroom(d, 11.953, -6.212, -1, "ochre", 1.14)
    d.box("oak", 11.57, -3.808, -0.352, 2.316, 0.421, 0.899, 0.013, solid=True)
    for i, m in enumerate(["clay", "linen", "honey", "forest"]):
        d.box(m, 10.734 + 0.562 * i, -4.03, -0.36, 0.546, 0.045, 0.779, 0.008)
    d.books(10.854, -3.81, 0.097, 14)
    for j in range(3):
        for i in range(3 - j):
            d.box(
                ["forest", "honey", "clay"][(j + i) % 3],
                11.87 + 0.111 * i + 0.056 * j,
                -3.81,
                0.152 + j * 0.11,
                0.109,
                0.109,
                0.11,
                0.013,
            )
    d.pendant(10.14, -5.418, 1.431, 0.393)
    d.group = "Library"
    d.box("oak", 6.56, -6.33, -0.088, 1.897, 0.749, 0.066, 0.009, solid=True)
    for x in [5.69, 7.44]:
        d.box("nut", x, -6.33, -0.452, 0.081, 0.626, 0.682, 0.015, solid=True)
    d.box("ink", 6.56, -6.632, 0.321, 0.678, 0.061, 0.398, 0.011, solid=True)
    d.box("screen", 6.56, -6.602, 0.321, 0.652, 0.013, 0.371, 0.003)
    d.box("bronze", 6.56, -6.619, 0.053, 0.083, 0.063, 0.228, 0.006)
    d.box("bronze", 6.56, -6.593, -0.042, 0.266, 0.166, 0.026, 0.011)
    d.disk("ink", 7.063, -6.519, -0.036, 0.109, 0.038)
    d.rod("bronze", (7.063, -6.519, -0.023), (7.063, -6.519, 0.483), 0.011)
    d.rod("bronze", (7.063, -6.519, 0.483), (7.238, -6.52, 0.477), 0.011)
    # Offset the chair from the walk-up point.
    seating(d, 7.063, -5.687, -0.277, 1.04, "forest")
    d.box("nut", 8.156, -5.258, 0.528, 0.436, 3.176, 2.636, 0.003, solid=True)
    for j in range(6):
        z = -0.638 + 0.421 * j
        d.box("oak", 7.921, -5.252, z, 0.413, 3.103, 0.034, 0.005)
        for i in range(3):
            y = -6.294 + 1.037 * i
            d.box("oak", 7.918, y - 0.511, z + 0.201, 0.402, 0.039, 0.415, 0.003)
            bindery.shelf(d, j, i, y, z + 0.017)
    d.picture(7.354, -3.625, 0.633, 0.786, 0.975)
    d.pot(5.329, -7.061, F, 1.093, "clay", 17)
    d.pendant(6.308, -5.903, 1.406, 0.24)


def service(d):
    d.group = "Bath"
    d.box("travertine", 11.216, -0.395, -0.792, 2.622, 3.201, 0.016, 0, solid=True)
    d.box("stone", 11.188, 1.189, 0.553, 2.586, 0.071, 2.696, 0.002, solid=True)
    d.box("nut", 11.078, 1.039, -0.314, 1.669, 0.179, 0.633, 0.006, solid=True)
    d.box("stone", 11.081, 0.788, 0.024, 1.754, 0.696, 0.048, 0.009, solid=True)
    d.disk("bronze", 11.132, 1.124, 0.773, 0.708, 0.064, 56, A)
    d.disk("mirror", 11.132, 1.077, 0.773, 0.681, 0.032, 56, A)
    d.lathe(
        "chalk",
        11.46,
        0.729,
        0.048,
        [
            (0, 0),
            (0.141, 0),
            (0.193, 0.039),
            (0.207, 0.109),
            (0.197, 0.118),
            (0.179, 0.091),
            (0.131, 0.018),
            (0, 0.018),
        ],
        36,
    )
    d.rod("gold", (11.454, 1, 0.048), (11.454, 1, 0.361), 0.015)
    d.rod("gold", (11.454, 1, 0.361), (11.454, 0.796, 0.361), 0.015)
    d.box("stone", 12.387, -1.407, 0.551, 0.109, 1.169, 2.673, 0.002)
    d.rod("bronze", (12.287, -1.485, 0.168), (12.287, -1.485, 1.56), 0.018)
    d.rod("bronze", (12.287, -1.485, 1.56), (11.902, -1.485, 1.56), 0.019)
    d.disk("chrome", 11.902, -1.485, 1.54, 0.144, 0.023, 28)
    d.box("chalk", 10.225, -0.499, -0.318, 0.347, 0.421, 0.921, 0.067, solid=True)
    d.oval("chalk", 10.473, -0.5, -0.514, 0.673, 0.436, 0.426)
    d.oval("ivory", 10.488, -0.5, -0.338, 0.675, 0.453, 0.078)
    d.pendant(10.21, 0.665, 1.254, 0.116)
    d.group = "Laundry"
    d.box("stone", -1.188, -6.855, 0.096, 2.643, 0.764, 0.042, 0.009, solid=True)
    for x in [-1.598, -0.789]:
        d.box("linen", x, -6.861, -0.368, 0.767, 0.731, 0.858, 0.026, solid=True)
        d.disk("ink", x, -6.491, -0.371, 0.242, 0.014, 40, A)
        d.box("silver", x, -6.487, -0.019, 0.728, 0.016, 0.12, 0.004)
        d.disk("bronze", x - 0.237, -6.467, -0.012, 0.039, 0.027, 20, A)
    d.box("nut", -2.413, -5.17, 0.51, 0.762, 1.791, 2.619, 0.005, solid=True)
    for k in range(4):
        d.box("linen", -2.044, -5.807 + k * 0.438, 0.51, 0.042, 0.431, 2.57, 0.004)
    d.box("linen", 0.321, -6.927, 0.485, 0.579, 1.319, 2.562, 0.008, solid=True)
    d.pot(-2.175, -6.935, 0.117, 0.577, "forest", 13)
    d.pendant(-0.99, -5.483, 1.608, 0.247)


def outlook(d):
    d.group = "Skyline"

    d.add(Form("arc", "sky", (7, -1.7, 0.58), (168, 168, 150)))
    for s, y in [(1, 4.5), (-1, -7.9)]:
        d.box("stone", 7, y + s * 0.778, -0.931, 20.17, 1.75, 0.166, 0.011)
        d.box("travertine", 7, y + s * 1.697, -0.645, 20.05, 0.24, 0.475, 0.007)
        d.box("nut", 7, y + s * 1.697, -0.397, 20.075, 0.25, 0.031, 0.004)
        d.box("bronze", 7, y + s * 1.697, 0.305, 20.115, 0.047, 0.041, 0.005)
        for x in range(-3, 18, 2):
            d.box("bronze", x, y + s * 1.687, -0.037, 0.027, 0.043, 0.713, 0.003)
        for i, x in enumerate([-1.93, 2.685, 4.238, 8.779, 14.627, 16.819]):
            d.pot(
                x,
                y + s * 1.283,
                -0.837,
                0.84 + 0.238 * math.cos(i + 1.3),
                ["clay", "bronze", "sand"][i % 3],
                11,
            )
    # Folded panels and relief sculpture on the salon's east wall.
    d.group = "Living"
    for i in range(7):
        d.box("oak", 9.693, -1.712 + i * 0.162, 0.539, 0.039, 0.155, 2.676, 0.003)
    d.box("nut", 9.677, 1.407, 0.576, 0.063, 2.11, 1.266, 0.005)
    d.box("linen", 9.637, 1.407, 0.576, 0.023, 2.045, 1.198, 0.003)
    d.disk("clay", 9.619, 1.724, 0.7, 0.327, 0.013, 52, roll=A)
    d.box("forest", 9.588, 1.129, 0.513, 0.034, 0.378, 0.744, 0.016, tilt=0.18)
    d.box("gold", 9.552, 1.466, 0.345, 0.029, 1.048, 0.074, 0.006, tilt=-0.11)
    for i in range(6):
        d.box("bronze", 9.53, 0.768 + i * 0.044, 0.675, 0.016, 0.008, 0.534, 0.002)
    botanical.tree(d, 9.208, 0.149, F)
    # Subtle decorative details visible from the island and kitchen.
    d.group = "Kitchen"
    for i in range(5):
        d.box("bronze", -2.289, 1.461 + i * 0.491, -0.042, 0.037, 0.118, 0.01, 0.002)
    for x in [-2.788, -2.69]:
        d.rod("gold", (x, 1.302, 0.073), (x, 1.302, 0.192), 0.03)
    d.box("nut", -2.872, 2.452, 1.142, 0.141, 2.27, 0.051, 0.006)
    d.box("light", -2.812, 2.452, 1.114, 0.013, 2.222, 0.01, 0.004)
    for i in range(5):
        d.disk(
            "terra" if i % 2 else "jade",
            -2.839,
            1.484 + 0.146 * i,
            1.242,
            0.061,
            0.151,
            18,
        )
        d.disk("nut", -2.839, 1.484 + 0.146 * i, 1.329, 0.062, 0.023, 18)
    d.box("bronze", -2.886, 2.454, 0.854, 0.031, 1.787, 0.018, 0.006)
    for j in range(4):
        d.rod(
            "nut",
            (-2.848, 2.864 + 0.121 * j, 0.846),
            (-2.848, 2.864 + 0.121 * j, 0.606),
            0.013,
        )
        d.oval("oak", -2.848, 2.864 + 0.121 * j, 0.548, 0.041, 0.083, 0.161)


def build(instances):
    d = Studio()
    partitions(d)
    kitchen(d)
    lounge(d)
    rooms(d)
    service(d)
    outlook(d)
    finishing.details(d)
    d.group = "Objects"
    for i, ref in enumerate(instances):
        d.index = i
        furnish(d, ref)
    return d
