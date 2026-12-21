"""The reading corner and the sectional. Local SI elevations use the kitchen worktop datum."""

import math

import reading
from design import Form

F = -0.8
A = math.pi / 2


def lounge_chair(d, x, y, yaw):
    def p(a, b, z):
        return (
            x + a * math.cos(yaw) - b * math.sin(yaw),
            y + a * math.sin(yaw) + b * math.cos(yaw),
            F + z,
        )

    for s in (-1, 1):
        d.mark("lounge_chair/frame")
        # Join the leg ends to level glides. The crossed frame carries the
        # seat through two rails and the side braces below the arm pads.
        for start, end, z1, radius in [
            (-0.319, 0.296, 0.461, 0.032),
            (0.316, -0.241, 0.503, 0.031),
        ]:
            a, b = p(0.346 * s, start, 0.036), p(0.346 * s, end, z1)
            d.rod("walnut", a, b, radius, 18)
            d.oval("walnut", *a, 0.065, 0.065, 0.062, n=14)
            d.oval("walnut", *b, 0.064, 0.064, 0.064, n=14)
            d.disk("bronze", *p(0.346 * s, start, 0.009), 0.029, 0.010, 18)
            d.disk("rubber", *p(0.346 * s, start, 0.0025), 0.027, 0.005, 18)
            d.solid.append(
                {
                    "shape": "capsule",
                    "center": tuple((v + w) * 0.5 for v, w in zip(a, b)),
                    "size": (2 * radius, 2 * radius, math.dist(a, b) + radius * 2),
                    "yaw": yaw,
                    "pitch": math.atan2(start - end, z1 - 0.036),
                }
            )
        d.rod("nut", p(0.346 * s, -0.156, 0.244), p(0.346 * s, -0.238, 0.58), 0.024, 14)
        d.rod("nut", p(0.346 * s, 0.124, 0.227), p(0.346 * s, 0.363, 0.642), 0.027, 14)
        # Recessed pins at each mortise and a slotted screw at the pivot.
        for yy, zz in [(-0.236, 0.57), (0.342, 0.624), (-0.018, 0.245)]:
            width = 0.026 if zz > 0.5 else 0.043
            d.rod("bronze", p(0.355 * s, yy, zz), p(0.38 * s, yy, zz), width * 0.5, 16)
            d.rod("gold", p(0.378 * s, yy, zz), p(0.381 * s, yy, zz), width * 0.39, 16)
            d.box(
                "shadow",
                *p(0.381 * s, yy, zz),
                0.001,
                0.65 * width,
                0.0022,
                0,
                yaw,
                tilt=0.38,
            )
        d.mark("lounge_chair/left_arm" if s < 0 else "lounge_chair/right_arm")
        d.box(
            "nut",
            *p(0.346 * s, 0.023, 0.612),
            0.076,
            0.746,
            0.067,
            0.027,
            yaw,
            tilt=0.087,
            solid=True,
        )
        d.box(
            "leather_dark",
            *p(0.346 * s, -0.006, 0.631),
            0.076,
            0.458,
            0.065,
            0.03,
            yaw,
            tilt=0.087,
        )
    d.mark("lounge_chair/frame")
    for b, z in [(-0.25, 0.358), (0.242, 0.317)]:
        d.rod("nut", p(-0.345, b, z), p(0.345, b, z), 0.022, 16)
        for s in (-1, 1):
            d.rod(
                "bronze",
                p(s * 0.345, b, z),
                p(s * 0.345, b * 0.88, z + 0.089),
                0.018,
                12,
            )
            d.rod("gold", p(s * 0.335, b, z), p(s * 0.37, b, z), 0.012, 16)
    d.mark("lounge_chair/seat")
    d.cushion(
        "leather",
        *p(0, -0.013, 0.408),
        0.634,
        0.68,
        0.173,
        r=0.078,
        yaw=yaw,
        tilt=-0.135,
        solid=True,
    )
    d.mark("lounge_chair/backrest")
    d.cushion(
        "leather",
        *p(0, 0.302, 0.661),
        0.669,
        0.179,
        0.578,
        r=0.078,
        yaw=yaw,
        tilt=-0.373,
        solid=True,
        welt=False,
    )
    # Build the frame in the inclined coordinates of the leather back. Each
    # strap laps both rails and returns around a pair of recessed fasteners.
    tilt = -0.373

    def back(a, b, z):
        return p(
            a,
            0.302 + b * math.cos(tilt) - z * math.sin(tilt),
            0.661 + b * math.sin(tilt) + z * math.cos(tilt),
        )

    d.mark("lounge_chair/back")
    for side in (-1, 1):
        d.box(
            "walnut",
            *back(side * 0.287, 0.115, -0.045),
            0.047,
            0.054,
            0.56,
            0.019,
            yaw,
            tilt=tilt,
        )
        foot = back(0.287 * side, 0.115, -0.293)
        d.rod("walnut", foot, p(0.346 * side, 0.284, 0.444), 0.022, 18)
        d.rod(
            "bronze",
            p(0.337 * side, 0.32, 0.441),
            back(side * 0.287, 0.13, -0.198),
            0.012,
            12,
        )
    for z in (-0.214, 0.203):
        d.box("nut", *back(0, 0.115, z), 0.571, 0.041, 0.04, 0.011, yaw, tilt=tilt)
    for k in range(6):
        d.mark(f"lounge_chair/sling_{k + 1}")
        u = (k - 2.5) * 0.088
        d.box(
            "leather_dark",
            *back(u, 0.140, -0.0055),
            0.061,
            0.012,
            0.46,
            0.005,
            yaw,
            tilt=tilt,
        )
        for z in (-0.214, 0.203):
            d.box(
                "leather_dark",
                *back(u, 0.12, z + math.copysign(0.019, z)),
                0.061,
                0.048,
                0.009,
                0.004,
                yaw,
                tilt=tilt,
            )
            d.rod("bronze", back(u, 0.145, z), back(u, 0.147, z), 0.009, 14)
            d.oval("gold", *back(u, 0.146, z), 0.012, 0.006, 0.012, yaw, n=10)
            for sign in [-1, 1]:
                d.box(
                    "nut",
                    *back(u + sign * 0.025, 0.146, z),
                    0.0008,
                    0.001,
                    0.02,
                    0.0003,
                    yaw,
                    tilt=tilt,
                )


def living(d):
    d.mark("rug/carpet")
    d.group = "Living"
    # Woven field with a narrow bound edge, overlaid interrupted warp stripes.
    d.box("weave", 6.702, 2.135, -0.792, 4.908, 3.456, 0.016, 0.005)
    for j in [-1, 1]:
        for k in range(3):
            d.box(
                "weft",
                6.702 + j * (2.208 + 0.045 * k),
                2.135,
                -0.783,
                0.012,
                3.444,
                0.002,
                0.001,
            )
        d.box("weft", 6.702, 2.135 + j * 1.715, -0.784, 4.908, 0.019, 0.011, 0.005)
        for i in range(114):
            d.box(
                "weft" if i % 11 < 3 else "canvas",
                6.702 + j * 2.469,
                0.427 + i * 0.03,
                -0.789,
                0.059 + 0.008 * math.sin(i),
                0.023,
                0.005,
                0.002,
                yaw=0.072 * math.sin(i * 0.7),
            )
    d.group = "Sectional"
    # Deep walnut plinth, individual shallow foam boxes and flanged base seams.
    for i, x in enumerate([5.344, 6.427, 7.51, 8.593]):
        y = 3.233 if i else 2.527
        length = 1.04 if i else 2.454
        d.mark(f"sectional/base_{i + 1}")
        d.box("walnut", x, y, -0.708, 0.91, length - 0.144, 0.152, 0.034)
        d.cushion(
            "twine",
            x,
            y,
            -0.569,
            1.083,
            length,
            0.222,
            0.057,
            solid=True,
            detail=0.14 + i * 0.16,
        )
        d.mark(f"sectional/seat_{i + 1}")
        seat = d.cushion(
            "boucle",
            x,
            y - 0.105,
            -0.384,
            1.064,
            length - 0.206,
            0.211,
            0.083,
            solid=True,
        )
        if i == 0:
            chaise = seat
        d.mark(f"sectional/back_{i + 1}")
        d.box("twine", x, 3.69, -0.327, 1.083, 0.248, 0.79, 0.076, solid=True)
        d.mark(f"sectional/backrest_{i + 1}")
        d.cushion(
            "boucle",
            x,
            3.425 + 0.025 * math.cos(i * 3),
            -0.028,
            1.076,
            0.283,
            0.629,
            0.129,
            yaw=0.022 * math.sin(i * 2),
            tilt=-0.196 + 0.021 * i,
            solid=True,
            welt=False,
        )
    for x in [4.688, 9.245]:
        d.mark("sectional/left_arm" if x < 7 else "sectional/right_arm")
        d.cushion("twine", x, 3.29, -0.358, 0.244, 1.064, 0.586, 0.104, solid=True)
    d.mark("sectional/pillow_olive")
    d.pillow("olive", 5.105, 3.102, -0.034, 0.26, 1.146, -0.428, 0.078)
    d.mark("sectional/pillow_check")
    d.pillow("check", 5.446, 2.901, -0.094, -0.162, 0.976, -0.566, 0.173)
    d.mark("sectional/pillow_rust")
    d.pillow("rust", 6.83, 3.037, -0.084, 0.032, 0.943, -0.386, -0.169)
    d.mark("sectional/pillow_linen")
    d.pillow("linen", 8.651, 3.01, -0.031, -0.489, 1.156, -0.37, 0.075)
    d.mark("sectional/pillow_slate")
    d.pillow("slate", 8.125, 2.926, -0.087, -0.084, 0.914, -0.409, 0.124)
    d.mark("sectional/throw")
    # The drape, hems and tassels all follow the same deformed seat.
    for cloth, col in [
        ("blanket", "rust"),
        ("border", "rust_welt"),
        ("fringe", "copper"),
        ("selvedge_stripe", "bone"),
    ]:
        d.add(
            Form(
                cloth,
                col,
                (5.288, 2.307, -0.264),
                (0.643, 1.34, 0.382),
                data=(chaise.data[0], chaise.center, chaise.size, chaise.edge),
            )
        )
    # Recessed edge reveal and travertine top over paired fluted pedestals.
    d.mark("coffee_table/slab")
    d.group = "Coffee"
    d.box("travertine", 6.96, 1.98, -0.457, 1.482, 0.851, 0.054, 0.022, solid=True)
    d.box("walnut", 6.96, 1.98, -0.492, 1.416, 0.803, 0.018, 0.008)
    for x in [6.514, 7.406]:
        d.mark("coffee_table/left_pedestal" if x < 7 else "coffee_table/right_pedestal")
        d.disk("walnut", x, 1.98, -0.64, 0.203, 0.281, 36, solid=True)
        d.disk("rubber", x, 1.98, -0.782, 0.198, 0.004, 36)
        for j in range(36):
            a = j * math.pi / 18
            d.disk(
                "nut",
                x + 0.203 * math.cos(a),
                1.98 + 0.203 * math.sin(a),
                -0.642,
                0.0159,
                0.28,
                8,
            )
        for z in (-0.766, -0.512):
            d.disk("bronze", x, 1.98, z, 0.215, 0.019, 36)
    d.group = "Reading"
    reading.side_table(d)
    d.mark("tree/plant")
    d.pot(3.627, 3.492, F, 1.637, "walnut", 29)
    reading.obstacle(d, (3.627, 3.492, F + 0.27), (0.56, 0.56, 0.54))
    lounge_chair(d, 3.716, 1.529, 2.078)
    d.mark()
    reading.floor_lamp(d)
