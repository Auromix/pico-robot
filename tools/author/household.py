"""Display assets in each body's local frame. Physics comes from assets/household.json."""

import math

import objects
from collection import MODELS
from design import Studio


def furnish(d: Studio, ref):
    t = ref["asset"].split("/")[-1]
    w, b, h = ref["size"]
    a = math.pi / 2
    if t in MODELS:
        MODELS[t](d)
    elif t == "cup":
        objects.coffee(d)
    elif t == "tea":
        objects.tea(d, w, b, h)
    elif t == "can":
        objects.drink(d)
    elif t == "book":
        objects.publication(d, w, b, h)
    elif t == "folio":
        objects.publication(d, w, b, h, True)
    elif t == "bottle":
        objects.bottle(d)
    elif t == "parcel":
        objects.package(d, w, b, h)
    elif t == "bowl":
        objects.bowl(d)
    elif t == "remote":
        objects.remote(d)
    elif t == "vessel":
        objects.vessel(d)
    elif t == "orange":
        d.add(objects.Form("citrus", "peel", (0, 0, -0.0009), (w, b, h)))
        d.add(
            objects.Form(
                "leaf",
                "ivy",
                (0.0001, 0, h / 2 - 0.0027),
                (0.019, 0.010, 0.004),
                (0.24, -0.22, 0.63),
                data=(0.03,),
            )
        )
        d.disk("stem", 0, 0, h / 2 - 0.00435, 0.00176, 0.0069, 12)
        for j in range(5):
            a = j * math.pi * 0.4
            d.oval(
                "leaf",
                0.00172 * math.sin(a),
                0.00172 * math.cos(a),
                0.0262,
                0.0023,
                0.007,
                0.0023,
                -a,
                tilt=0.35,
                n=8,
            )
    elif t in ("fridge", "door"):
        d.box("steel" if t == "fridge" else "nut", 0, 0, 0, w, b, h, 0.01)
        length = h * 0.48
        for z in (-length / 2, length / 2):
            d.rod("bronze", (w * 0.35, -b * 0.5, z), (w * 0.35, -b * 0.5 - 0.031, z), 0.009)
        d.rod(
            "ink" if t == "fridge" else "gold",
            (w * 0.35, -b * 0.5 - 0.031, -length / 2 - 0.008),
            (w * 0.35, -b * 0.5 - 0.031, length / 2 + 0.008),
            0.011,
            16,
        )
        if t == "fridge":
            d.box("ink", 0, -b / 2, -0.365, w, 0.005, 0.007, 0.001)
            d.box("ink", -0.15, -b / 2, 0.23, 0.106, 0.009, 0.186, 0.003)
            d.box("light", -0.15, -b / 2 - 0.005, 0.26, 0.053, 0.003, 0.005, 0)
            d.box("ivory", 0, b * 0.5, 0, w - 0.048, 0.008, h - 0.045, 0.004)
            for z in [-0.69, -0.34, 0.13, 0.58]:
                d.box("steel", 0, 0.063, z, 0.529, 0.064, 0.015, 0.006)
                d.box("glass", 0, 0.089, z + 0.044, 0.528, 0.007, 0.087, 0.003)
                for side in (-1, 1):
                    d.box("ivory", side * 0.257, 0.062, z + 0.038, 0.015, 0.068, 0.077, 0.004)
            for i in range(4):
                d.disk("jade", -0.179 + i * 0.021, -0.038, 0.177, 0.004, 0.002, 10, a)
        else:
            d.box("oak", 0, b * 0.5, 0, w - 0.033, 0.004, h - 0.048, 0.0019)
            for z in (-0.258, 0.244):
                d.disk("steel", -0.193, b * 0.5, z, 0.024, 0.009, 16, a)
                d.box("chrome", -0.216, 0.03, z, 0.042, 0.026, 0.023, 0.003)
    elif t == "drawer":
        d.box("nut", 0, -b / 2 + 0.012, 0, w, 0.024, h, 0.005)
        d.box("oak", 0, 0.007, -h / 2 + 0.012, w - 0.023, b - 0.032, 0.018, 0.003)
        d.box("oak", 0, b / 2 - 0.01, 0, w - 0.023, 0.018, h - 0.017, 0.003)
        for side in (-1, 1):
            d.box("oak", (w / 2 - 0.018) * side, 0, 0, 0.014, b - 0.02, h - 0.016, 0.002)
        d.box("gold", 0, -b / 2 - 0.019, 0.038, w * 0.41, 0.043, 0.013, 0.004)
        for side in [-1, 1]:
            d.box(
                "steel",
                side * (w / 2 - 0.008),
                0.004,
                -h / 2 + 0.039,
                0.013,
                b - 0.055,
                0.027,
                0.004,
            )
            d.box(
                "bronze",
                side * (w / 2 - 0.003),
                0.004,
                -h / 2 + 0.039,
                0.004,
                b - 0.069,
                0.009,
                0.001,
            )
        d.box("weave", 0, 0.004, -h / 2 + 0.023, w - 0.051, b - 0.063, 0.004, 0.001)
    elif t == "washer":
        for i, (m, rad) in enumerate(
            [("chrome", 0.233), ("ink", 0.219), ("smoke", 0.188), ("glass", 0.153)]
        ):
            d.disk(m, 0, -0.009 * i, 0, rad, 0.038, 40, a)
        d.box("silver", 0.21, -0.044, 0, 0.025, 0.036, 0.144, 0.01)
    elif t in ("switch", "knob"):
        d.disk("gold" if t == "knob" else "jade", 0, 0, 0, w / 2, b, 24, a)
        d.box("chalk", 0, -b / 2, 0.006, 0.003, 0.002, h * 0.32, 0.001)
    elif t == "ball":
        d.oval("ink", 0, 0, 0, w, b, h, 0, 0, 0, 24)
        d.disk("light", 0, -0.045, 0, 0.027, 0.01, 24, a)
    elif t == "stool":
        d.disk("nut", 0, 0, -0.292, 0.265, 0.092, 32)
        d.disk("bronze", 0, 0, -0.021, 0.069, 0.483, 28)
        d.lathe(
            "tan",
            0,
            0,
            0.274,
            [
                (0, -0.064),
                (0.215, -0.064),
                (0.245, -0.059),
                (0.265, -0.041),
                (0.27, 0),
                (0.266, 0.04),
                (0.24, 0.053),
                (0.187, 0.062),
                (0, 0.064),
            ],
            40,
        )
    elif t == "plant":
        d.pot(0, 0, -0.165, 1, "linen", 19)
    elif t == "hamper":
        d.lathe(
            "oak",
            0,
            0,
            0,
            [
                (0, -0.264),
                (0.175, -0.264),
                (0.222, 0.253),
                (0.21, 0.262),
                (0.167, -0.216),
                (0, -0.216),
            ],
            28,
        )
        for i in range(20):
            d.disk("sand", 0, 0, i * 0.024 - 0.241, 0.18 + i * 0.0022, 0.009, 24)
        d.disk("linen", 0, 0, 0.246, 0.223, 0.032, 28)
        d.disk("nut", 0, 0, 0.26, 0.086, 0.008)
    elif t == "ottoman":
        d.box("nut", 0, 0, -h * 0.5 + 0.055, 0.563, 0.58, 0.11, 0.035)
        d.box("leather_dark", 0, 0, -0.021, w - 0.01, b - 0.01, 0.253, 0.076)
        d.cushion("leather", 0, 0, 0.108, w, b, 0.194, 0.075)
    else:
        d.box("oak", 0, 0, 0, w, b, h, 0.006)
        d.disk("clay", 0, -b * 0.5, 0, 0.011, 0.002, 20, a)
