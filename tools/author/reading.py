"""Small details in the reading corner, in metres relative to the worktop."""

from math import cos, pi, sin

import botanical
from bindery import spine_rect
from ceramics import ridges, wheel
from design import Form
from jackets import artwork


def obstacle(d, center, size, kind="cylinder", yaw=0):
    d.solid.append({"center": center, "size": size, "shape": kind, "yaw": yaw})


def side_table(d):
    x, y, base = 8.797, 2.047, -0.784
    d.mark("side_table/pedestal")
    # The broad turned foot bears on the rug. A recessed brass lip meets
    # the underside of the honed stone top.
    d.lathe(
        "nut",
        x,
        y,
        base,
        [
            (0, 0),
            (0.266, 0),
            (0.277, 0.004),
            (0.28, 0.011),
            (0.28, 0.02),
            (0.277, 0.029),
            (0.224, 0.101),
            (0.174, 0.177),
            (0.144, 0.231),
            (0.13, 0.264),
            (0.12, 0.294),
            (0.117, 0.310),
            (0.119, 0.323),
            (0.124, 0.339),
            (0.136, 0.363),
            (0.156, 0.393),
            (0.179, 0.419),
            (0.204, 0.431),
            (0.204, 0.434),
            (0, 0.434),
        ],
        48,
    )
    d.disk("bronze", x, y, base + 0.434, 0.203, 0.003, 48)
    obstacle(d, (x, y, base + 0.2175), (0.441, 0.441, 0.435))
    d.mark("side_table/top")
    d.lathe(
        "stone",
        x,
        y,
        -0.349,
        [
            (0, 0),
            (0.308, 0),
            (0.314, 0.001),
            (0.317, 0.004),
            (0.318, 0.008),
            (0.318, 0.033),
            (0.317, 0.037),
            (0.313, 0.040),
            (0, 0.040),
        ],
        64,
    )
    obstacle(d, (x, y, -0.329), (0.636, 0.636, 0.04))
    top = -0.309
    # Hardcover volumes are laid flat. The spine artwork faces out into
    # the room, and each volume's upper board supports the following one.
    level = top
    for i, (cover, length, depth, thickness, angle) in enumerate(
        [
            (0, 0.248, 0.167, 0.037, 0.101),
            (11, 0.237, 0.161, 0.027, -0.045),
            (1, 0.226, 0.149, 0.031, 0.065),
        ]
    ):
        d.mark(f"side_table/book_{i + 1}")
        d.add(
            Form(
                "codex",
                "bindery",
                (8.686 + 0.004 * i, 2.006 - 0.003 * i, level + thickness / 2),
                (depth, thickness, length),
                (-pi * 0.5, 0, pi * 0.5 + angle),
                data=(spine_rect(cover), 0.0022, artwork(cover)),
            )
        )
        level += thickness
    obstacle(d, (8.689, 2.003, (top + level) / 2), (0.248, 0.163, level - top), "box", 0.065)
    # Shallow foil sun and horizon on the top board.
    d.disk("gold", 8.6833, 2.0064, level + 0.0003, 0.0192, 0.00065, 48)
    for j in range(3):
        d.box(
            "gold",
            8.724 + j * 0.004,
            2.001 + j * 0.00026,
            level + 0.0003,
            0.064 - j * 0.014,
            0.0013,
            0.00065,
            0,
            pi / 2 + 0.065,
        )
    d.mark("side_table/vessel")
    x, y = 8.92, 2.119
    d.lathe(
        "terra",
        x,
        y,
        top,
        wheel(
            [
                (0, 0.004),
                (0.044, 0.004),
                (0.046, 0),
                (0.053, 0),
                (0.055, 0.004),
                (0.063, 0.01),
                (0.068, 0.019),
                (0.082, 0.071),
                (0.09, 0.116),
                (0.091, 0.135),
                (0.089, 0.152),
                (0.084, 0.166),
                (0.073, 0.18),
                (0.056, 0.193),
                (0.051, 0.201),
                (0.049, 0.219),
                *ridges(0.049, (0.227, 0.235, 0.243), 0.0011, 0.00275),
                (0.049, 0.256),
                (0.051, 0.261),
                (0.05, 0.264),
                (0.047, 0.265),
                (0.041, 0.265),
                (0.039, 0.262),
                (0.039, 0.216),
                (0.042, 0.20),
                (0.057, 0.184),
                (0.072, 0.171),
                (0.081, 0.15),
                (0.082, 0.132),
                (0.075, 0.08),
                (0.056, 0.021),
                (0.027, 0.017),
                (0, 0.017),
            ]
        ),
        64,
    )
    obstacle(d, (x, y, top + 0.128), (0.153, 0.153, 0.256))
    d.mark("side_table/flowers")
    botanical.bouquet(d, x, y, top + 0.01704)


def floor_lamp(d):
    x, y, base = 4.480, 2.841, -0.784
    d.mark("floor_lamp/stand")
    d.lathe(
        "bronze",
        x,
        y,
        base,
        [
            (0, 0),
            (0.184, 0),
            (0.194, 0.003),
            (0.197, 0.009),
            (0.197, 0.021),
            (0.193, 0.027),
            (0.18, 0.031),
            (0.118, 0.035),
            (0.064, 0.038),
            (0, 0.038),
        ],
        48,
    )
    d.disk("gold", x, y, base + 0.036, 0.058, 0.009, 32)
    d.disk("bronze", x, y, base + 0.048, 0.032, 0.02, 32)
    d.disk("bronze", x, y, -0.035, 0.014, 1.426, 24)
    d.disk("gold", x, y, 0.662, 0.033, 0.083, 24)
    d.disk("bronze", x, y, 0.695, 0.029, 0.019, 24)
    obstacle(d, (x, y, base + 0.017), (0.394, 0.394, 0.034))
    obstacle(d, (x, y, -0.035), (0.028, 0.028, 1.426))
    d.mark("floor_lamp/bulb")
    d.oval("light", x, y, 0.786, 0.105, 0.105, 0.183, n=20)
    d.mark("floor_lamp/shade")
    d.lathe(
        "canvas",
        x,
        y,
        0.681,
        [(0.307, 0), (0.231, 0.343), (0.227, 0.343), (0.303, 0), (0.307, 0)],
        64,
    )
    for z, r in [(0.681, 0.307), (1.024, 0.231)]:
        d.lathe(
            "linen",
            x,
            y,
            z,
            [
                (r - 0.005, -0.005),
                (r + 0.003, -0.005),
                (r + 0.004, 0.004),
                (r - 0.005, 0.004),
                (r - 0.005, -0.005),
            ],
            64,
        )
    for i in range(32):
        a = i * pi / 16
        d.rod(
            "ivory",
            (x + 0.309 * cos(a), y + 0.309 * sin(a), 0.684),
            (x + 0.231 * cos(a), y + 0.231 * sin(a), 1.024),
            0.0028,
            6,
        )
    # Real three-arm spider under the shade. Leave the centre of the bulb clear.
    d.disk("gold", x, y, 0.667, 0.044, 0.009, 32)
    for i in range(3):
        a = i * 2 * pi / 3 + 0.21
        d.rod(
            "gold",
            (x + 0.04 * cos(a), y + 0.04 * sin(a), 0.668),
            (x + 0.305 * cos(a), y + 0.305 * sin(a), 0.685),
            0.003,
            8,
        )
    obstacle(d, (x, y, 0.8525), (0.542, 0.542, 0.343))
    d.mark("floor_lamp/switch")
    d.rod("gold", (x + 0.027, y, 0.651), (x + 0.077, y, 0.64), 0.005, 8)
    d.rod("gold", (x + 0.077, y, 0.64), (x + 0.077, y, 0.484), 0.0013, 6)
    for i in range(22):
        d.oval("gold", x + 0.077, y, 0.635 - 0.0068 * i, 0.0042, 0.0042, 0.0042, n=6)
    d.oval("nut", x + 0.077, y, 0.477, 0.019, 0.019, 0.03, n=10)
    d.mark("floor_lamp/cable")
    # Centreline lies one cable radius above the rug and drops to the
    # wood floor at the bound edge. A short rise leads to a skirting outlet.
    knots = [
        (4.48, 3.031, -0.771),
        (4.483, 3.061, -0.776),
        (4.481, 3.097, -0.78),
        (4.458, 3.20, -0.78),
        (4.419, 3.31, -0.78),
        (4.401, 3.365, -0.78),
        (4.399, 3.412, -0.78),
        (4.407, 3.484, -0.78),
        (4.422, 3.599, -0.78),
        (4.422, 3.687, -0.775),
        (4.422, 3.761, -0.78),
        (4.409, 3.797, -0.78),
        (4.389, 3.836, -0.775),
        (4.378, 3.859, -0.774),
        (4.366, 3.882, -0.785),
        (4.351, 3.91, -0.796),
        (4.284, 4.008, -0.796),
        (4.234, 4.109, -0.796),
        (4.222, 4.167, -0.796),
        (4.223, 4.223, -0.796),
        (4.231, 4.265, -0.796),
        (4.251, 4.305, -0.793),
        (4.272, 4.332, -0.786),
        (4.286, 4.349, -0.772),
        (4.29, 4.354, -0.754),
    ]
    d.add(Form("flex", "rubber", (0, 0, 0), (0.28, 1.35, 0.06), data=(knots,)))
    d.disk("bronze", 4.422, 3.687, -0.77, 0.043, 0.028, 28)
    d.disk("nut", 4.422, 3.687, -0.753, 0.031, 0.012, 24)
    d.disk("gold", 4.422, 3.687, -0.746, 0.009, 0.002, 20)
    d.box("rubber", 4.29, 4.367, -0.744, 0.033, 0.034, 0.036, 0.007)
    for s in (-1, 1):
        d.box("gold", 4.29 + s * 0.007, 4.391, -0.744, 0.002, 0.02, 0.006, 0.0006)
    d.mark()
    d.box("bronze", 4.29, 4.397, -0.744, 0.086, 0.027, 0.07, 0.006)
    d.box("ink", 4.29, 4.383, -0.744, 0.042, 0.005, 0.041, 0.002)
