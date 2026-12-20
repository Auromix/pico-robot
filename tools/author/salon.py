"""The reading corner and the sectional. Local SI elevations use the kitchen worktop datum."""

import math

import botanical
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
        d.rod("walnut", p(0.346 * s, -0.319, 0.026), p(0.346 * s, 0.296, 0.461), 0.032, 14)
        d.rod("walnut", p(0.346 * s, 0.316, 0.028), p(0.346 * s, -0.241, 0.503), 0.031, 14)
        d.rod("nut", p(0.346 * s, -0.156, 0.244), p(0.346 * s, -0.238, 0.565), 0.024, 12)
        d.rod("nut", p(0.346 * s, 0.124, 0.227), p(0.346 * s, 0.363, 0.642), 0.027, 12)
        for yy in [-0.317, 0.314]:
            d.disk("walnut", *p(0.346 * s, yy, 0.017), 0.035, 0.032)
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
            "leather_dark", *p(0.346 * s, -0.006, 0.631), 0.076, 0.458, 0.065, 0.03, yaw, tilt=0.087
        )
        d.oval("gold", *p(0.377 * s, -0.014, 0.248), 0.017, 0.039, 0.039, yaw, n=10)
        d.rod("nut", p(0.311 * s, 0.114, 0.275), p(0.311 * s, 0.464, 0.871), 0.021, 12)
    for b, z in [(-0.25, 0.358), (0.242, 0.317), (0.43, 0.797)]:
        d.rod("nut", p(-0.345, b, z), p(0.345, b, z), 0.022, 12)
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
    for k in range(6):
        d.box(
            "leather_dark",
            *p(-0.258 + k * 0.103, 0.395, 0.613),
            0.062,
            0.032,
            0.509,
            0.013,
            yaw,
            tilt=-0.38,
        )


def living(d):
    d.group = "Living"
    # Woven field with a narrow bound edge, overlaid interrupted warp stripes.
    d.box("weave", 6.702, 2.135, -0.792, 4.908, 3.456, 0.016, 0.005)
    for j in [-1, 1]:
        for k in range(3):
            d.box(
                "weft", 6.702 + j * (2.208 + 0.045 * k), 2.135, -0.783, 0.012, 3.444, 0.002, 0.001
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
        d.box("walnut", x, y, -0.708, 0.91, length - 0.144, 0.151, 0.034)
        d.box("twine", x, y, -0.569, 1.083, length, 0.222, 0.057, solid=True)
        d.box("piping", x, y, -0.508, 1.083, length, 0.007, 0.003)
        d.cushion("boucle", x, y - 0.105, -0.384, 1.064, length - 0.206, 0.211, 0.083, solid=True)
        d.box("twine", x, 3.69, -0.327, 1.083, 0.248, 0.79, 0.076, solid=True)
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
        d.cushion("twine", x, 3.29, -0.358, 0.244, 1.064, 0.586, 0.104, solid=True, welt=False)
        d.box("piping", x, 3.29, -0.583, 0.249, 1.073, 0.008, 0.003)
    d.pillow("olive", 5.105, 3.102, -0.034, 0.26, 1.146, -0.428, 0.078)
    d.pillow("check", 5.446, 2.901, -0.094, -0.162, 0.976, -0.566, 0.173)
    d.pillow("rust", 6.83, 3.037, -0.084, 0.032, 0.943, -0.386, -0.169)
    d.pillow("linen", 8.651, 3.01, -0.031, -0.489, 1.156, -0.37, 0.075)
    d.pillow("slate", 8.125, 2.926, -0.087, -0.084, 0.914, -0.409, 0.124)
    for cloth, col in [("blanket", "rust"), ("border", "copper"), ("fringe", "copper")]:
        d.add(Form(cloth, col, (5.288, 2.307, -0.264), (0.643, 1.34, 0.382)))
    # A subtle, asymmetric fold in the wool where the throw turns over the rail.
    d.add(Form("selvedge_stripe", "bone", (5.288, 2.307, -0.264), (0.643, 1.34, 0.382)))
    # Recessed edge reveal and travertine top over paired fluted pedestals.
    d.group = "Coffee"
    d.box("travertine", 6.96, 1.98, -0.457, 1.482, 0.851, 0.054, 0.022, solid=True)
    d.box("walnut", 6.96, 1.98, -0.492, 1.416, 0.803, 0.018, 0.008)
    for x in [6.514, 7.406]:
        d.disk("walnut", x, 1.98, -0.64, 0.203, 0.281, 36, solid=True)
        for j in range(36):
            a = j * math.pi / 18
            d.disk(
                "nut", x + 0.203 * math.cos(a), 1.98 + 0.203 * math.sin(a), -0.642, 0.0159, 0.28, 8
            )
        for z in (-0.766, -0.512):
            d.disk("bronze", x, 1.98, z, 0.215, 0.019, 36)
    d.group = "Reading"
    d.lathe(
        "nut",
        8.797,
        2.047,
        -0.782,
        [
            (0, 0),
            (0.271, 0),
            (0.28, 0.008),
            (0.28, 0.024),
            (0.149, 0.222),
            (0.116, 0.317),
            (0.179, 0.425),
            (0.204, 0.439),
            (0, 0.439),
        ],
        32,
    )
    d.solid.append(
        {
            "center": (8.797, 2.047, -0.57),
            "size": (0.441, 0.441, 0.418),
            "yaw": 0,
            "shape": "cylinder",
        }
    )
    d.disk("stone", 8.797, 2.047, -0.329, 0.318, 0.04, 48, solid=True)
    for i, (m, z, w, h) in enumerate(
        [
            ("forest", -0.284, 0.248, 0.027),
            ("pages", -0.253, 0.237, 0.024),
            ("rust", -0.225, 0.226, 0.031),
        ]
    ):
        d.box(m, 8.733, 2.023, z, w, 0.16, h, 0.003, 0.23 - i * 0.12)
    d.lathe(
        "terra",
        8.886,
        2.118,
        -0.307,
        [
            (0, 0),
            (0.059, 0),
            (0.091, 0.135),
            (0.084, 0.169),
            (0.051, 0.197),
            (0.049, 0.262),
            (0.037, 0.265),
            (0.033, 0.24),
            (0, 0.22),
        ],
        28,
    )
    for j in range(9):
        t = j * 2.2
        h = 0.158 - 0.057 * math.sin(j * 8)
        dst = (8.886 + 0.111 * math.cos(t), 2.118 + 0.111 * math.sin(t), h)
        d.rod("stem", (8.886, 2.118, -0.074), dst, 0.0035, 6)
        if j in (0, 1, 2, 6, 8):
            botanical.flower(d, *dst, t, 0.039 + 0.004 * math.cos(j * 2))
        d.add(Form("leaf", "moss", dst, (0.11, 0.088, 0.032), (0.28, -0.556, t), data=(j * 0.73,)))
    d.pot(3.48, 3.521, F, 1.637, "walnut", 29)
    lounge_chair(d, 3.876, 1.529, 2.078)
    # Adjustable brass floor light with a tapered textile shade, a real cable and a switch.
    d.disk("bronze", 4.263, 3.057, -0.78, 0.197, 0.038, 38)
    d.disk("gold", 4.263, 3.057, -0.753, 0.058, 0.016)
    d.rod("bronze", (4.263, 3.057, -0.742), (4.263, 3.057, 1.022), 0.014)
    d.disk("gold", 4.263, 3.057, 0.662, 0.033, 0.083)
    d.oval("light", 4.263, 3.057, 0.786, 0.105, 0.105, 0.183, n=18)
    d.lathe(
        "canvas",
        4.263,
        3.057,
        0.681,
        [(0.307, 0), (0.231, 0.343), (0.227, 0.343), (0.303, 0), (0.307, 0)],
        56,
    )
    for i in range(32):
        a = i * math.pi / 16
        d.rod(
            "ivory",
            (4.263 + 0.309 * math.cos(a), 3.057 + 0.309 * math.sin(a), 0.686),
            (4.263 + 0.231 * math.cos(a), 3.057 + 0.231 * math.sin(a), 1.025),
            0.003,
            5,
        )
    d.rod("gold", (4.404, 3.012, 0.744), (4.404, 3.012, 0.546), 0.002, 6)
    d.oval("nut", 4.404, 3.012, 0.539, 0.019, 0.019, 0.03, n=8)
    for j in range(13):

        def a(t):
            return (4.27 + 0.249 * math.sin(t * 0.47), 3.068 + t * 0.11, -0.796)

        d.rod("ink", a(j), a(j + 1), 0.004, 5)
