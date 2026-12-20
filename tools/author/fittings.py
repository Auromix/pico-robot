"""Close-range furniture, joinery and appliances. Dimensions refer to the live bodies."""

from math import cos, pi, sin

from design import Form

Q = pi / 2


def turn(d, shade, profile, n=40, *, front=False, origin=(0, 0, 0)):
    """Turn a closed meridian around the vertical axis or toward the operator."""
    width = 2 * max(k[0] for k in profile)
    z = [k[1] for k in profile]
    d.add(
        Form(
            "lathe",
            shade,
            origin,
            (width, width, max(z) - min(z)),
            (Q if front else 0, 0, 0),
            data=(profile, n),
            smooth=True,
        )
    )


def piping(d, shade, radius, z, gauge, n=48, *, front=False):
    line = [(radius + gauge * cos(i * pi / 3), z + gauge * sin(i * pi / 3)) for i in range(6)]
    turn(d, shade, line + [line[0]], n, front=front)


def stool(d):
    # Pedestal with a rubber boot, timber bell, brushed stem and sliding collar.
    d.disk("rubber", 0, 0, -0.334, 0.250, 0.008, 48)
    turn(
        d,
        "nut",
        [
            (0, -0.331),
            (0.258, -0.331),
            (0.265, -0.326),
            (0.265, -0.302),
            (0.260, -0.294),
            (0.195, -0.284),
            (0.118, -0.264),
            (0.096, -0.251),
            (0.088, -0.246),
            (0, -0.246),
        ],
        48,
    )
    d.disk("bronze", 0, 0, -0.252, 0.096, 0.017, 36)
    d.disk("gold", 0, 0, -0.243, 0.087, 0.0035, 36)
    d.disk("bronze", 0, 0, -0.081, 0.069, 0.323, 36)
    d.disk("steel", 0, 0, 0.144, 0.053, 0.14, 36)
    d.disk("gold", 0, 0, 0.072, 0.071, 0.016, 36)
    d.disk("grip", 0, 0, 0.081, 0.062, 0.0045, 36)
    d.disk("bronze", 0, 0, 0.204, 0.106, 0.026, 36)
    # Welded steel foot rail and three supports, represented in the collision kit too.
    piping(d, "steel", 0.196, -0.106, 0.0105, 40)
    for k in range(3):
        t = 2 * pi * k / 3 + pi / 2
        d.rod(
            "bronze",
            (0.061 * cos(t), 0.061 * sin(t), -0.105),
            (0.195 * cos(t), 0.195 * sin(t), -0.105),
            0.010,
            10,
        )
        d.disk("gold", 0.117 * cos(t), 0.117 * sin(t), 0.208, 0.006, 0.009, 10)
    turn(
        d,
        "nut",
        [
            (0, 0.210),
            (0.203, 0.210),
            (0.241, 0.222),
            (0.254, 0.233),
            (0.255, 0.244),
            (0.232, 0.251),
            (0, 0.251),
        ],
        48,
    )
    # Slight compression at the centre and two rolled edges at the upholstery line.
    turn(
        d,
        "tan",
        [
            (0, 0.24),
            (0.236, 0.24),
            (0.262, 0.248),
            (0.2695, 0.257),
            (0.270, 0.289),
            (0.269, 0.303),
            (0.262, 0.317),
            (0.246, 0.329),
            (0.221, 0.336),
            (0.181, 0.338),
            (0.089, 0.335),
            (0, 0.331),
        ],
        48,
    )
    piping(d, "leather_edge", 0.268, 0.303, 0.0027)
    piping(d, "leather_dark", 0.261, 0.249, 0.002)
    # Small hand lever beneath the seat with a ferrule.
    d.rod("chrome", (0.046, 0, 0.182), (0.162, -0.064, 0.169), 0.005, 8)
    d.box("grip", 0.176, -0.071, 0.168, 0.069, 0.034, 0.012, 0.005, yaw=-0.48)


def hamper(d):
    # Woven shell wraps a recessed canvas lining. Only the built-in feet touch the floor.
    turn(
        d,
        "weft",
        [
            (0, -0.264),
            (0.172, -0.264),
            (0.177, -0.257),
            (0.18, -0.239),
            (0.211, 0.174),
            (0.212, 0.195),
            (0, 0.195),
        ],
        48,
    )
    for k, name in [("stakes", "oak"), ("weavers", "sand")]:
        d.add(Form(k, name, (0, 0, 0), (0.431, 0.431, 0.435)))
    piping(d, "nut", 0.182, -0.242, 0.0056)
    piping(d, "oak", 0.184, -0.233, 0.004)
    # Overturned cotton cuff and line of saddle stitching below the lid.
    turn(
        d,
        "canvas",
        [
            (0.201, 0.142),
            (0.214, 0.142),
            (0.218, 0.149),
            (0.216, 0.155),
            (0.22, 0.165),
            (0.219, 0.172),
            (0.221, 0.184),
            (0.219, 0.193),
            (0.214, 0.202),
            (0.203, 0.202),
            (0.201, 0.142),
        ],
        48,
    )
    piping(d, "weft", 0.218, 0.152, 0.0015)
    d.disk("leather_dark", 0, 0, 0.201, 0.215, 0.015, 48)
    turn(
        d,
        "oak",
        [
            (0, 0.206),
            (0.213, 0.206),
            (0.221, 0.209),
            (0.223, 0.214),
            (0.223, 0.221),
            (0.218, 0.225),
            (0.210, 0.225),
            (0.203, 0.218),
            (0, 0.218),
        ],
        48,
    )
    turn(d, "weave", [(0, 0.217), (0.203, 0.217), (0.197, 0.222), (0.062, 0.225), (0, 0.224)], 48)
    piping(d, "nut", 0.202, 0.221, 0.002)
    # A folded leather hand pull held by two rivets. The arch has actual clearance.
    d.add(Form("strap", "leather", (0, 0, 0.2225), (0.158, 0.034, 0.0415)))
    for side in (-1, 1):
        d.disk("gold", side * 0.068, 0, 0.2263, 0.0055, 0.0034, 16)
        d.disk("bronze", side * 0.068, 0, 0.228, 0.0024, 0.0005, 12)
        for y in (-0.012, 0.012):
            d.box("biscuit", side * 0.067, y, 0.2263, 0.012, 0.0007, 0.0005, 0.00018)


def braid(surface):
    # At crossings, a stake passes outside then inside successive willow strips.
    # Positions and UVs are evaluated in metres, including along the hidden return.
    if surface.form["kind"] == "strap":

        def end(u, v):
            x = (u - 0.5) * 0.158
            rise = 0.0375 * max(0, cos(pi * min(abs(x), 0.061) / 0.122)) ** 1.55
            return (x, (v - 0.5) * 0.034, rise + 0.0037), (0.1 + u * 0.158, v * 0.034)

        surface.sheet(24, 2, end, 0.0037, (0, 0, -1))
        return
    stakes = 36
    rings = 21
    low, high = -0.235, 0.157

    def pt(q, t, s):
        a = q * 2 * pi / stakes + 0.043 * t + 0.004 * sin(1.2 * q + t * 3)
        z = low + t * (high - low) + 0.001 * sin(3 * a + t * 14)
        r = 0.182 + 0.031 * t + 0.0013 * sin(a * 4 + 0.44) + 0.0023 * s
        return (r * cos(a), r * sin(a), z)

    if surface.form["kind"] == "stakes":
        for i in range(stakes):

            def stake(u, v, i=i):
                q = i + (u - 0.5) * 0.64
                s = cos(pi * (i + v * rings - 0.5))
                return pt(q, v, s), (u * 0.024, v * (high - low))

            surface.rect(1, 2 * rings, stake)
    else:
        for j in range(rings):

            def row(u, v, j=j):
                q = u * stakes
                t = (j + 0.5 + (v - 0.5) * 0.895) / rings
                s = -cos(pi * (q + j))
                return pt(q, t, s), (u * 1.26, j * 0.019 + v * 0.016)

            surface.rect(2 * stakes, 1, row)


def dial(d):
    # Aluminium encoder with a dark insulating shoulder and a raised zero mark.
    d.disk("grip", 0, 0.013, 0, 0.026, 0.014, 32, Q)
    turn(
        d,
        "gold",
        [
            (0, -0.007),
            (0.026, -0.007),
            (0.0278, -0.005),
            (0.0278, 0.015),
            (0.026, 0.018),
            (0.024, 0.0186),
            (0.022, 0.017),
            (0, 0.017),
        ],
        48,
        front=True,
    )
    for i in range(48):
        t = 2 * pi * i / 48
        d.box(
            "bronze",
            0.02784 * sin(t),
            -0.004,
            0.02784 * cos(t),
            0.00053,
            0.015,
            0.00044,
            0.00015,
            roll=t,
        )
    d.disk("steel", 0, -0.0178, 0, 0.0218, 0.0028, 40, Q)
    d.box("ink", 0, -0.01944, 0.015, 0.0021, 0.00051, 0.009, 0.0002)
    d.disk("chalk", 0, -0.01952, 0.0105, 0.00113, 0.0007, 12, Q)


def switch(d):
    d.disk("ink", 0, 0.004, 0, 0.0205, 0.020, 36, Q)
    turn(
        d,
        "steel",
        [
            (0.018, 0.003),
            (0.0205, 0.004),
            (0.0205, 0.009),
            (0.020, 0.011),
            (0.018, 0.011),
            (0.0176, 0.008),
            (0.018, 0.003),
        ],
        36,
        front=True,
    )
    d.disk("jade", 0, -0.01, 0, 0.0165, 0.0076, 36, Q)
    d.add(Form("power_ring", "chalk", (0, -0.01384, 0), (0.016, 0.0002, 0.016)))
    d.box("chalk", 0, -0.01386, 0.0062, 0.0015, 0.0002, 0.0087, 0.00004)


def spotlight(d):
    turn(
        d,
        "ink",
        [
            (0, -0.051),
            (0.016, -0.0484),
            (0.027, -0.043),
            (0.036, -0.036),
            (0.044, -0.026),
            (0.049, -0.014),
            (0.0505, -0.007),
            (0.051, 0),
            (0.0503, 0.008),
            (0.048, 0.016),
            (0.045, 0.024),
            (0.042, 0.029),
            (0.035, 0.037),
            (0.033, 0.038),
            (0.031, 0.037),
            (0.029, 0.027),
            (0, 0.026),
        ],
        56,
        front=True,
    )
    piping(d, "gold", 0.0335, 0.0374, 0.0013, 52, front=True)
    turn(
        d,
        "steel",
        [
            (0.019, 0.024),
            (0.034, 0.036),
            (0.030, 0.0375),
            (0.025, 0.034),
            (0.018, 0.027),
            (0.019, 0.024),
        ],
        56,
        front=True,
    )
    d.disk("light", 0, -0.027, 0, 0.021, 0.0045, 48, Q)
    for side in (-1, 1):
        d.disk("gold", 0.049 * side, 0, 0, 0.009, 0.004, 20, roll=Q)
        d.disk("grip", 0.051 * side, 0, 0, 0.005, 0.001, 12, roll=Q)
    for i in range(12):
        t = i * pi / 6
        d.box("grip", 0.037 * sin(t), 0.0351, 0.037 * cos(t), 0.0037, 0.002, 0.005, 0.0004, roll=t)


def drum(d):
    # Rubber bellows, turned stainless lip, recess and curved smoked porthole.
    turn(
        d,
        "rubber",
        [
            (0.142, -0.024),
            (0.224, -0.024),
            (0.230, -0.018),
            (0.23, 0.010),
            (0.19, 0.014),
            (0.158, 0.005),
            (0.142, -0.024),
        ],
        56,
        front=True,
    )
    turn(
        d,
        "steel",
        [
            (0.181, -0.009),
            (0.227, -0.011),
            (0.233, -0.004),
            (0.233, 0.014),
            (0.230, 0.022),
            (0.221, 0.026),
            (0.189, 0.026),
            (0.184, 0.023),
            (0.181, -0.009),
        ],
        64,
        front=True,
    )
    turn(
        d,
        "ink",
        [
            (0.150, -0.009),
            (0.192, -0.009),
            (0.194, 0.026),
            (0.19, 0.03),
            (0.171, 0.03),
            (0.162, 0.026),
            (0.154, 0.019),
            (0.150, -0.009),
        ],
        56,
        front=True,
    )
    turn(
        d,
        "smoke",
        [
            (0, 0.005),
            (0.091, 0.009),
            (0.139, 0.011),
            (0.159, 0.017),
            (0.165, 0.020),
            (0.158, 0.028),
            (0.139, 0.026),
            (0.127, 0.024),
            (0.110, 0.020),
            (0.094, 0.0175),
            (0.074, 0.015),
            (0.052, 0.013),
            (0.030, 0.0121),
            (0.015, 0.0119),
            (0, 0.0119),
        ],
        56,
        front=True,
    )
    piping(d, "chrome", 0.222, 0.026, 0.0018, 56, front=True)
    piping(d, "rubber", 0.158, 0.024, 0.003, 48, front=True)
    # Brushed recessed latch, hinge knuckle behind bezel, screws in backing ring.
    d.box("grip", 0.204, -0.024, 0, 0.032, 0.010, 0.107, 0.005)
    d.box("steel", 0.222, -0.033, 0, 0.021, 0.026, 0.124, 0.009)
    d.box("chrome", 0.223, -0.046, 0, 0.014, 0.0018, 0.102, 0.0007)
    d.disk("bronze", -0.224, 0.004, 0, 0.009, 0.103, 16)
    for i in range(8):
        t = pi * i / 4
        x, z = 0.194 * sin(t), 0.194 * cos(t)
        d.disk("steel", x, 0.024, z, 0.004, 0.0026, 12, Q)
        d.box("ink", x, 0.02556, z, 0.0048, 0.0003, 0.0008, 0, roll=t + 0.4)


def block(d):
    # Rounded wooden counting die. Opposite faces total seven.
    d.fillet("oak", 0, 0, 0, 0.049, 0.049, 0.049, 0.0051, repeat=4.4, segments=5)
    corners = [(-1, 1), (1, -1), (-1, -1), (1, 1)]
    marks = {
        1: [(0, 0)],
        2: corners[:2],
        3: [*corners[:2], (0, 0)],
        4: corners,
        5: [*corners, (0, 0)],
        6: [*corners, (-1, 0), (1, 0)],
    }
    for n, centers in marks.items():
        for j, k in centers:
            a, b = 0.0105 * j, 0.0105 * k
            h = 0.02449 if n in (1, 3, 5) else -0.02449
            if n in (1, 6):
                d.disk(
                    "clay" if n == 1 else "ink",
                    a,
                    b,
                    h,
                    0.0072 if n == 1 else 0.00334,
                    0.000081,
                    28,
                )
            elif n in (2, 5):
                d.disk("jade", a, h, b, 0.00388, 0.000081, 22, Q)
            else:
                d.disk("porcelain", h, a, b, 0.0039, 0.000081, 22, roll=Q)


FITTINGS = {
    "stool": stool,
    "hamper": hamper,
    "washer": drum,
    "knob": dial,
    "switch": switch,
    "ball": spotlight,
    "block": block,
}
