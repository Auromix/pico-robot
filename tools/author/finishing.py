"""Joinery, fittings, linen, appliances and the small imprints of domestic use."""

from math import cos, pi, sin

from design import Form

A = pi / 2


def power(d, x, y, z, yaw=0, rocker=False):
    def at(a, b, h):
        return (x + a * cos(yaw) - b * sin(yaw), y + a * sin(yaw) + b * cos(yaw), z + h)

    d.box("ivory", *at(0, 0, 0), 0.087, 0.009, 0.087, 0.004, yaw)
    if rocker:
        for i in [-1, 1]:
            d.box(
                "chalk", *at(i * 0.0185, -0.006, 0), 0.035, 0.006, 0.071, 0.002, yaw, tilt=i * 0.037
            )
            d.box("gold", *at(i * 0.0185, -0.011, 0.023), 0.009, 0.001, 0.0018, 0, yaw)
    else:
        d.box("ink", *at(0, -0.0049, -0.007), 0.0043, 0.0013, 0.011, 0, yaw)
        for i in [-1, 1]:
            d.box("ink", *at(0.011 * i, -0.0052, 0.018), 0.003, 0.0013, 0.01, 0, yaw)
            d.box(
                "ink", *at(0.011 * i, -0.0052, -0.021), 0.004, 0.0013, 0.011, 0, yaw, roll=0.5 * i
            )


def tabletop(d):
    d.group = "Dining"
    # A breakfast setting to the west of the tea service. Baked pieces also block placement.
    for x, y, yaw in [(-0.745, 2.521, -0.136), (-0.348, 2.942, 0.072)]:
        d.box("weave", x, y, -0.043, 0.426, 0.337, 0.004, 0.002, yaw, solid=True)
        d.lathe(
            "chalk",
            x,
            y,
            -0.041,
            [
                (0, 0),
                (0.071, 0),
                (0.074, 0.005),
                (0.11, 0.011),
                (0.126, 0.022),
                (0.126, 0.026),
                (0.12, 0.027),
                (0.093, 0.015),
                (0.072, 0.01),
                (0, 0.01),
            ],
            36,
        )
        d.disk("chalk", x, y, -0.028, 0.072, 0.023, 18, solid=True)
        d.lathe(
            "jade",
            x,
            y,
            -0.031,
            [
                (0, 0),
                (0.053, 0),
                (0.061, 0.008),
                (0.079, 0.031),
                (0.081, 0.046),
                (0.078, 0.047),
                (0.073, 0.036),
                (0.056, 0.016),
                (0.05, 0.012),
                (0, 0.012),
            ],
            32,
        )
        d.solid.append(
            {"center": (x, y, -0.004), "size": (0.164, 0.164, 0.049), "shape": "cylinder"}
        )
        d.box("bone", x - 0.153, y, -0.036, 0.064, 0.217, 0.012, 0.005, yaw + 0.039)
        for j in range(2):
            yy = y - 0.014 + j * 0.018
            d.rod(
                "nut",
                (x + 0.146 + j * 0.012, yy - 0.103, -0.036),
                (x + 0.154 + j * 0.012, yy + 0.121, -0.036),
                0.0037,
                8,
            )
            d.rod(
                "gold",
                (x + 0.153 + j * 0.012, yy + 0.089, -0.036),
                (x + 0.1533 + j * 0.012, yy + 0.097, -0.036),
                0.004,
                8,
            )
        d.box("oak", x + 0.155, y - 0.041, -0.04, 0.049, 0.013, 0.009, 0.003)
    d.solid.append(
        {"center": (0.585, 2.699, 0.117), "size": (0.244, 0.244, 0.324), "shape": "cylinder"}
    )
    d.group = "Kitchen"
    # Recessed sink with brushed edging, waste trap and a stainless rack.
    d.box("steel", -2.607, 2.304, -0.035, 0.415, 0.667, 0.011, 0.005)
    for i in [-1, 1]:
        d.box("steel", -2.607 + i * 0.208, 2.304, 0.019, 0.007, 0.666, 0.123, 0.002)
        d.box("steel", -2.607, 2.304 + i * 0.331, 0.019, 0.416, 0.009, 0.123, 0.003)
        d.box("chrome", -2.607 + i * 0.218, 2.304, 0.075, 0.021, 0.708, 0.006, 0.002)
        d.box("chrome", -2.607, 2.304 + i * 0.341, 0.075, 0.416, 0.023, 0.006, 0.002)
    d.disk("chrome", -2.623, 2.271, -0.027, 0.046, 0.007, 24)
    d.disk("ink", -2.623, 2.271, -0.023, 0.036, 0.002, 24)
    d.disk("silver", -2.623, 2.271, -0.021, 0.03, 0.002, 24)
    for j in range(9):
        a = j * pi * 2 / 9
        d.disk("bronze", -2.623 + 0.022 * cos(a), 2.271 + 0.022 * sin(a), -0.019, 0.004, 0.002, 8)
    for j in range(6):
        d.rod(
            "steel", (-2.79, 2.711 + 0.031 * j, 0.081), (-2.382, 2.711 + 0.031 * j, 0.081), 0.004, 8
        )
    for x in [-2.788, -2.383]:
        d.box("rubber", x, 2.793, 0.081, 0.024, 0.215, 0.013, 0.005)
    d.disk("gold", -2.827, 2.252, 0.08, 0.038, 0.012, 26)
    d.disk("gold", -2.827, 2.252, 0.157, 0.027, 0.059, 18)
    d.rod("gold", (-2.827, 2.252, 0.153), (-2.827, 2.346, 0.187), 0.007)
    d.disk("bronze", -2.582, 2.252, 0.392, 0.018, 0.012)
    for i in range(5):
        d.box("nut", -2.309, 1.471 + 0.4911 * i, -0.714, 0.027, 0.482, 0.029, 0.001)
    for y in [1.495, 1.599]:
        power(d, -2.914, y, 0.284, A)
    # Serving boards with rounded handles and drilled hanging holes.
    for i, s in enumerate([0.155, 0.22, 0.241]):
        y = 1.59 + i * 0.116
        x = -2.82 + i * 0.035
        h = 0.25 + 0.072 * (i == 1)
        d.box(
            "nut" if i == 0 else "oak",
            x,
            y,
            0.076 + h / 2,
            0.027,
            s,
            h,
            0.013,
            roll=0.16 - i * 0.09,
        )
        d.box("oak", x + 0.016 - 0.014 * i, y, 0.108 + h, 0.024, 0.048, 0.106, 0.012, roll=0.03)
        d.disk("bronze", x + 0.028 - 0.014 * i, y, 0.138 + h, 0.008, 0.002, 12, roll=A)
    # Small bottle, kettle and tea caddy near the stove.
    d.disk("steel", -2.602, -0.745, 0.081, 0.094, 0.012, 24)
    d.lathe(
        "forest",
        -2.602,
        -0.745,
        0.086,
        [
            (0, 0),
            (0.086, 0),
            (0.094, 0.018),
            (0.079, 0.146),
            (0.06, 0.165),
            (0.05, 0.171),
            (0, 0.171),
        ],
        26,
    )
    d.disk("nut", -2.602, -0.745, 0.263, 0.056, 0.014, 24)
    d.disk("gold", -2.602, -0.745, 0.274, 0.014, 0.015, 18)
    for i in range(10):

        def pt(j):
            return (
                -2.602,
                -0.745 - 0.075 - 0.052 * sin(j * pi / 10),
                0.168 + 0.058 * cos(j * pi / 10),
            )

        d.rod("nut", pt(i), pt(i + 1), 0.009, 8)
    d.rod("gold", (-2.602, -0.677, 0.148), (-2.59, -0.587, 0.244), 0.013, 10)
    # Coffee machine set back from the movable pepper mill.
    d.box("steel", -2.714, -0.061, 0.238, 0.211, 0.282, 0.316, 0.024, solid=True)
    d.box("ink", -2.553, -0.061, 0.088, 0.26, 0.277, 0.024, 0.009, solid=True)
    d.box("steel", -2.574, -0.06, 0.359, 0.196, 0.281, 0.091, 0.012, solid=True)
    d.box("ink", -2.519, -0.061, 0.317, 0.071, 0.125, 0.017, 0.007)
    d.disk("chrome", -2.52, -0.061, 0.302, 0.041, 0.023)
    d.rod("nut", (-2.517, -0.061, 0.309), (-2.406, -0.043, 0.309), 0.012)
    for y in [-0.163, -0.103, -0.026, 0.033]:
        d.disk("bronze", -2.475, y, 0.365, 0.015, 0.007, 16, roll=A)
        d.disk("ivory", -2.47, y, 0.365, 0.009, 0.002, 16, roll=A)
    for j in range(10):
        d.box("steel", -2.521, -0.174 + j * 0.025, 0.102, 0.153, 0.009, 0.006, 0.002)
    for i in [-1, 1]:
        y = -0.061 + i * 0.045
        d.lathe(
            "porcelain",
            -2.525,
            y,
            0.105,
            [
                (0, 0),
                (0.022, 0),
                (0.035, 0.055),
                (0.033, 0.064),
                (0.03, 0.064),
                (0.029, 0.055),
                (0.019, 0.008),
                (0, 0.008),
            ],
            20,
        )
    for y in [-0.715, -0.608]:
        power(d, -2.862, y, 0.293, A)
    # Contents of the fridge, revealed by its hinge.
    for z in [-0.65, -0.31, 0.03, 0.37, 0.71]:
        d.box("steel", -2.373, 0.764, z + 0.021, 0.013, 0.639, 0.014, 0.004)
        for j in range(4):
            y = 0.526 + 0.134 * j
            x = -2.468 - 0.031 * (j % 2)
            if z > 0:
                d.lathe(
                    ["amber", "jade", "ivory", "glass"][j],
                    x,
                    y,
                    z + 0.014,
                    [
                        (0, 0),
                        (0.04, 0),
                        (0.041, 0.115),
                        (0.024, 0.146),
                        (0.018, 0.155),
                        (0.018, 0.189),
                        (0, 0.189),
                    ],
                    16,
                )
                d.disk("gold", x, y, z + 0.206, 0.02, 0.018, 16)
                d.disk("chalk", x, y, z + 0.086, 0.0413, 0.057, 16)
            else:
                d.box("smoke", x, y, z + 0.05, 0.142, 0.117, 0.069, 0.009)
                d.box("bone", x, y, z + 0.09, 0.146, 0.12, 0.013, 0.005)
    for j in range(4):
        y = 2.864 + 0.121 * j
        d.rod("bronze", (-2.886, y, 0.851), (-2.848, y, 0.841), 0.004, 6)
    d.box("nut", -2.869, 2.457, 0.86, 0.091, 0.045, 0.023, 0.002)


def lounge(d):
    d.group = "Living"
    power(d, 9.714, 0.563, -0.474, -A)
    power(d, 9.714, 0.674, -0.474, -A)
    power(d, 9.714, -1.235, 0.37, -A, True)
    # Cabinet opening, shelves and a receiver instead of a solid block behind the door.
    for level in [-0.701, -0.49, -0.242]:
        d.box("nut", 8.288, -1.784, level, 0.488, 0.252, 0.014, 0.002)
    for level in [-0.676, -0.652, -0.628, -0.604, -0.58]:
        d.box("ink" if level < -0.62 else "oak", 8.288, -1.778, level, 0.339, 0.199, 0.021, 0.003)
    d.box("bronze", 8.288, -1.774, -0.411, 0.393, 0.203, 0.138, 0.01)
    d.box("screen", 8.239, -1.671, -0.404, 0.189, 0.004, 0.062, 0.003)
    d.disk("gold", 8.421, -1.667, -0.402, 0.04, 0.027, 20, A)
    d.box("ink", 6.214, -1.758, 0.253 - 0.228, 1.416, 0.156, 0.112, 0.028)
    d.box("slate", 6.214, -1.672, 0.025, 1.394, 0.024, 0.087, 0.011)
    d.box("bronze", 6.214, -1.658, 0.027, 0.073, 0.003, 0.021, 0)
    d.disk("light", 6.214, -1.656, 0.025, 0.002, 0.001, 10, A)
    d.disk("clay", 7.164, -1.742, -0.024, 0.0037, 0.004, 10, A)
    # Shadow gap under the credenza and original art on a few stacked page blocks.
    for i in range(4):
        d.box("nut", 4.725 + i * 0.066, -1.61, -0.42, 0.012, 0.014, 0.534, 0.002)
    for z, w, j, col in [
        (-0.013, 0.292, 0.10, "forest"),
        (0.026, 0.278, -0.16, "rust"),
        (0.059, 0.236, 0.05, "ink"),
    ]:
        d.box(col, 7.419, -1.716, z, w, 0.21, 0.035, 0.004, j)
        d.box("paper", 7.419, -1.711, z, w - 0.012, 0.214, 0.027, 0.001, j)
    d.disk("bronze", 7.419, -1.716, 0.086, 0.059, 0.02, 22)
    d.oval("ivory", 7.419, -1.716, 0.163, 0.179, 0.071, 0.169, tilt=0.14, n=20)
    d.group = "Reading"
    # Socket and brass floor-switch at the end of the flex.
    d.box("bronze", 4.29, 4.394, -0.593, 0.086, 0.027, 0.084, 0.007)
    d.rod("ink", (4.289, 4.455, -0.789), (4.289, 4.361, -0.59), 0.005, 8)
    d.disk("bronze", 4.422, 3.687, -0.785, 0.043, 0.028, 20)
    d.disk("nut", 4.422, 3.687, -0.768, 0.031, 0.012, 16)
    # A low row of book spines with a bookmark on the reading ledge.
    for i in range(3):
        z = -0.224 + 0.027 * i
        d.box(
            ["forest", "sand", "nut"][i], 2.917, 3.708, z, 0.205, 0.286, 0.025, 0.002, yaw=i * 0.103
        )
        d.box("paper", 2.917, 3.707, z, 0.201, 0.289, 0.022, 0.001, yaw=i * 0.103)


def details(d):
    tabletop(d)
    lounge(d)
    sleeping(d)
    wet_rooms(d)
    hall(d)


def sleeping(d):
    for area, x, y, f, width in [
        ("Suite", 15.186, 2.55, 1, 1.987),
        ("Guest", 15.215, -6.094, -1, 1.59),
        ("Playroom", 11.953, -6.212, -1, 1.14),
    ]:
        d.group = area
        for i in [-1, 1]:
            side = x + i * (width / 2 + 0.329)
            power(d, side, y + f * 1.174, 0.123, 0 if f > 0 else pi, True)
            power(d, side + i * 0.104, y + f * 1.174, 0.123, 0 if f > 0 else pi)
        if area != "Playroom":
            # Subtle welt and paired upholstered headboard flutes.
            for i in range(6):
                for s in [-1, 1]:
                    dx = x + (i - 2.5) * width / 6 + s * 0.056
                    d.oval("nut", dx, y + f * 1.019, 0.085, 0.014, 0.008, 0.014, n=8)
        if area == "Suite":
            d.box("linen", 16.767, 1.584, 0.98, 0.019, 1.371, 1.249, 0.006)
            d.box("nut", 16.784, 1.584, 0.98, 0.034, 1.429, 1.316, 0.005)
            d.add(
                Form(
                    "print",
                    "art",
                    (16.748, 1.584, 0.98),
                    (1.203, 1.067, 0.0001),
                    (A, 0, -A),
                    data=((12, 1324, 1012, 2034), 0),
                )
            )
            # Narrow gallery rails mount the frame to the wall.
            for j in [-1, 1]:
                d.box("bronze", 16.858, 1.584 + j * 0.536, 0.981, 0.135, 0.032, 0.431, 0.003)
            for z in [-0.684, -0.382, -0.094]:
                d.box("oak", 15.07, -1.626, z, 0.497, 0.41, 0.022, 0.003)
                for i in range(3):
                    d.box(
                        ["slate", "bone", "forest"][i],
                        15.07,
                        -1.605,
                        z + 0.034 + i * 0.051,
                        0.344,
                        0.269,
                        0.05,
                        0.022,
                    )
        if area == "Guest":
            for i, c in enumerate(["sand", "forest", "nut"]):
                d.box(
                    c, 16.501, -6.837, -0.284 + 0.033 * i, 0.268, 0.179, 0.03, 0.004, yaw=0.078 * i
                )
                d.box(
                    "pages",
                    16.501,
                    -6.836,
                    -0.284 + 0.033 * i,
                    0.254,
                    0.182,
                    0.024,
                    0.002,
                    yaw=0.078 * i,
                )
        if area == "Playroom":
            for i, (x0, r, c) in enumerate(
                [(8.638, 0.119, "clay"), (8.617, 0.112, "jade"), (8.627, 0.092, "honey")]
            ):
                d.disk(c, x0, -5.646 + 0.307 * i, 0.354 + 0.215 * i, r, 0.048, 28, roll=A)
                d.rod(
                    "nut",
                    (x0, -5.646 + 0.307 * i, 0.354 + 0.215 * i),
                    (x0 + 0.092, -5.646 + 0.307 * i, 0.354 + 0.215 * i),
                    0.023,
                )
    import bindery

    # Workstation. Key groupings can be read at arm's length.
    d.group = "Library"
    d.box("silver", 6.864, -6.201, -0.047, 0.417, 0.157, 0.016, 0.006, -0.013, solid=True)
    # From the chair (+Y), the typist sees -X as right.
    for j, line in enumerate(bindery.KEYS):
        offset = 7.5
        for i, (key, units) in enumerate(zip(line, bindery.WIDTHS[j])):
            x, y = 6.864 + (offset - units * 0.5) * 0.024, -6.147 - 0.026 * j
            offset -= units
            d.box("ink", x, y, -0.036, units * 0.024 - 0.003, 0.022, 0.007, 0.003)
            if key:
                bindery.textured(
                    d, (x, y, -0.03228), (0.018, 0.018), bindery.key_rect(i, j), tilt=0, yaw=pi
                )
    d.oval("chalk", 7.153, -6.222, -0.036, 0.061, 0.104, 0.041, yaw=-0.08, n=14)
    d.box("smoke", 7.152, -6.238, -0.018, 0.007, 0.021, 0.006, 0.002)
    d.solid.append(
        {"center": (7.153, -6.222, -0.035), "size": (0.063, 0.105, 0.039), "shape": "box"}
    )
    d.lathe(
        "forest",
        5.961,
        -6.521,
        -0.055,
        [(0, 0), (0.05, 0), (0.049, 0.098), (0.041, 0.098), (0.041, 0.009), (0, 0.009)],
    )
    for i in range(7):
        a = 2.4 * i
        d.rod(
            ["nut", "clay", "gold"][i % 3],
            (5.961, -6.521, -0.049),
            (5.961 + 0.057 * sin(a), -6.521 + 0.052 * cos(a), 0.11 + 0.032 * cos(i * 6)),
            0.004,
            6,
        )
    d.solid.append(
        {"center": (5.961, -6.521, -0.005), "size": (0.1, 0.1, 0.1), "shape": "cylinder"}
    )


def wet_rooms(d):
    d.group = "Bath"
    d.box("oak", 11.509, 0.769, -0.321, 0.691, 0.511, 0.603, 0.007, solid=True)
    for j in range(2):
        d.box("nut", 11.46, 0.508, -0.157 - 0.306 * j, 0.739, 0.038, 0.297, 0.005)
        d.box("gold", 11.46, 0.48, -0.059 - 0.306 * j, 0.316, 0.037, 0.012, 0.004)
    for x0 in (10.333, 11.041, 11.868):
        d.box("nut", x0, 0.762, -0.314, 0.032, 0.581, 0.626, 0.005)
    for x0 in (10.368, 11.005):
        d.box("oak", x0, 0.448, -0.084, 0.056, 0.037, 0.166, 0.002)
    d.box("nut", 10.68, 0.752, -0.422, 0.738, 0.495, 0.436, 0.005, solid=True)
    d.box("nut", 10.68, 0.461, -0.417, 0.69, 0.069, 0.414, 0.005)
    d.box("gold", 10.68, 0.41, -0.255, 0.23, 0.042, 0.012, 0.004)
    d.rod("gold", (11.454, 0.797, 0.361), (11.454, 0.797, 0.313), 0.015)
    d.disk("chrome", 11.46, 0.729, 0.069, 0.032, 0.005)
    d.disk("gold", 11.454, 1, 0.058, 0.032, 0.022)
    d.rod("gold", (11.449, 1, 0.147), (11.399, 1, 0.205), 0.009)
    d.disk("bronze", 10.487, -0.405, 0.145, 0.028, 0.012)
    for x in [11.765, 11.841]:
        d.lathe(
            "bone",
            x,
            0.888,
            0.048,
            [(0, 0), (0.033, 0), (0.036, 0.104), (0.031, 0.104), (0.026, 0.014), (0, 0.014)],
            20,
        )
        d.rod("oak", (x, 0.888, 0.056), (x + 0.015, 0.86, 0.22), 0.004)
        d.box("ivory", x + 0.016, 0.857, 0.231, 0.01, 0.014, 0.03, 0.003, tilt=0.17)
    for z, mat in [(0.093, "sand"), (0.162, "bone"), (0.231, "slate")]:
        d.box(mat, 10.856, 0.851, z, 0.166, 0.207, 0.074, 0.03)
        d.box("linen", 10.856, 0.775, z + 0.038, 0.158, 0.013, 0.002, 0.001)
    d.solid.append({"center": (10.856, 0.851, 0.158), "size": (0.166, 0.207, 0.22), "shape": "box"})
    # Towel rail and folded bath sheet on the shower wall.
    for y in [-0.746, 0.054]:
        d.rod("gold", (12.51, y, 0.434), (12.405, y, 0.434), 0.013)
    d.rod("gold", (12.405, -0.746, 0.434), (12.405, 0.054, 0.434), 0.011)
    for x, z in [(12.39, 0.106), (12.421, 0.163)]:
        d.box("bone", x, -0.341, z, 0.031, 0.511, 2 * (0.45 - z), 0.014)
        for i in range(3):
            d.box("weft", x - 0.016, -0.341, 2 * z - 0.405 + i * 0.016, 0.002, 0.508, 0.006, 0)
    d.disk("steel", 12.18, -1.378, -0.783, 0.084, 0.005, 28)
    for i in range(6):
        d.box("bronze", 12.18, -1.321 - i * 0.021, -0.78, 0.09, 0.005, 0.002, 0)
    d.group = "Laundry"
    # Washer and dryer have individual fascia, LED digits and rubber door seals.
    for x in [-1.598, -0.789]:
        d.box("chalk", x, -6.861, -0.762, 0.665, 0.644, 0.067, 0.012)
        d.box("ink", x + 0.124, -6.476, -0.014, 0.319, 0.008, 0.069, 0.004)
        for i in range(4):
            col = "jade" if i == 2 else "chalk"
            d.disk(col, x + 0.216 + i * 0.018, -6.471, -0.011, 0.005, 0.003, 10, A)
        # Both displays face +Y, so screen-right is room -X. Clear the push button.
        for z in (-0.007, 0.007):
            d.box("light", x + 0.167, -6.471, z - 0.013, 0.003, 0.002, 0.003, 0)
        for i, n in enumerate([1, 0, 3]):
            px = x + 0.183 - 0.032 * i
            for segment in (
                ["b", "c"]
                if n == 1
                else ["a", "b", "c", "d", "e", "f"]
                if n == 0
                else ["a", "b", "c", "d", "g"]
            ):
                if segment in ["a", "d", "g"]:
                    z = 0.02 if segment == "a" else -0.02 if segment == "d" else 0
                    d.box("light", px, -6.471, z - 0.013, 0.017, 0.002, 0.002, 0)
                else:
                    dx = 0.009 if segment in ["b", "c"] else -0.009
                    z = 0.01 if segment in ["b", "f"] else -0.01
                    d.box("light", px - dx, -6.471, z - 0.013, 0.002, 0.002, 0.019, 0)
        for i in range(14):
            a = i * pi / 11 + 1.53
            d.disk(
                "ink",
                x - 0.237 + 0.049 * cos(a),
                -6.477,
                -0.012 + 0.049 * sin(a),
                0.0017,
                0.003,
                6,
                A,
            )
        d.box("bronze", x - 0.241, -6.451, -0.011, 0.003, 0.004, 0.023, 0.001)
        d.box("ivory", x, -6.49, -0.702, 0.739, 0.017, 0.076, 0.003)
        d.box("shadow", x, -6.48, -0.658, 0.739, 0.005, 0.004, 0.001)
        d.box("ink", x - 0.24, -6.481, -0.693, 0.14, 0.004, 0.011, 0.003)
        if x > -1:
            for i, (m, r) in enumerate(
                [("steel", 0.256), ("ink", 0.238), ("rubber", 0.221), ("glass", 0.192)]
            ):
                d.disk(m, x, -6.48 + i * 0.011, -0.38, r, 0.03, 48, A)
            d.box("silver", x - 0.22, -6.435, -0.38, 0.037, 0.051, 0.136, 0.011)
        else:
            d.disk("steel", x, -6.481, -0.383, 0.205, 0.003, 40, A)
            d.disk("ink", x, -6.478, -0.383, 0.174, 0.004, 40, A)
    for i in range(3):
        d.box(
            ["slate", "rust", "bone"][i],
            -0.517,
            -6.931,
            0.152 + i * 0.068,
            0.317,
            0.285,
            0.069,
            0.033,
        )
        for j in [-1, 1]:
            d.box("sand", -0.517 + 0.109 * j, -6.931, 0.186 + i * 0.068, 0.006, 0.26, 0.001, 0)
    d.box("linen", -1.233, -6.864, -0.789, 1.684, 0.656, 0.021, 0.006)


def hall(d):
    d.group = "Foyer"
    power(d, 4.427, -4.083, 0.363, -A, True)
    d.box("bone", 4.414, -4.51, 0.481, 0.024, 0.189, 0.275, 0.009)
    d.box("smoke", 4.398, -4.51, 0.506, 0.014, 0.167, 0.191, 0.006)
    d.disk("gold", 4.397, -4.51, 0.378, 0.012, 0.014, 18, roll=A)
    # Door strikes and floor registration.
    for z in [-0.504, 0.354, 1.307]:
        d.disk("gold", 1.962, -7.664, z, 0.012, 0.106, 12)
        d.disk("bronze", 1.962, -7.664, z + 0.022, 0.0128, 0.011, 12)
    d.box("bronze", 2.56, -7.658, -0.793, 1.26, 0.168, 0.013, 0.004)
    d.box("weave", 2.57, -7.126, -0.791, 1.156, 0.663, 0.018, 0.006)
    for i in range(4):
        d.box("weft", 2.047 + i * 0.045, -7.126, -0.781, 0.015, 0.649, 0.003, 0.001)
    for i in range(3):
        d.box("gold", 1.645, -7.336 + 0.88 * i, 0.279, 0.038, 0.012, 0.827, 0.004)
    # A pair of felt house slippers with soles and stitched toe covers.
    for i in [-1, 1]:
        d.box(
            "nut", 3.451 + i * 0.065, -5.79, -0.783, 0.116, 0.256, 0.021, 0.01, yaw=0.21 + i * 0.043
        )
        d.oval("slate", 3.451 + i * 0.065, -5.79, -0.77, 0.124, 0.266, 0.041, 0.208, n=14)
        d.oval("weave", 3.464 + i * 0.065, -5.837, -0.746, 0.125, 0.148, 0.089, 0.208, n=14)
    for i, h in enumerate([0.49, 0.627, 0.541, 0.424]):
        d.disk("gold", 4.36, -6.634 - i * 0.158, h, 0.034, 0.107, 18, roll=A)
        d.disk("nut", 4.309, -6.634 - i * 0.158, h, 0.043, 0.029, 20, roll=A)
    for j, m in enumerate(["nut", "slate"]):
        d.box(m, 3.998, -5.619, -0.256 + 0.029 * j, 0.201, 0.256, 0.028, 0.004, yaw=0.12 * j)
        d.box("paper", 3.998, -5.619, -0.256 + 0.029 * j, 0.202, 0.251, 0.022, 0.004, yaw=0.12 * j)
