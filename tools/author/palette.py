"""Desired sRGB reflectance, roughness and texture in physical metres."""

TEXTURES = {
    "kraft": (0.151, "ababab", 0.93),
    "polymer": (0.108, "c0c0c0", 0.88),
    "rind": (0.089, "b49f8a", 0.91),
    "glaze": (0.149, "b6b6b6", 0.74),
    "brushed": (0.521, "a9a9a9", 0.905),
    "wood_floor": (3.15, "806042", 0.78),
    "american_walnut_veneer": (1.61, "726e69", 0.81),
    "plastered_wall": (2.03, "b0a89c", 0.61),
    "Marble001": (1.37, "e0ddd7", 0.98),
    "Travertine006": (1.95, "85612e", 0.38),
    "poly_wool_herringbone": (0.574, "797571", 0.92),
    "hessian_380": (0.67, "b0906a", 0.91),
    "wool_boucle": (0.542, "766d61", 0.68),
    "brown_leather": (0.585, "512d10", 0.69),
    "leaves": (1.0, "576438", 0.93),
    "rough_linen": (0.48, "91abcd", 0.69),
}
COLOURS = {
    "grip": "343639",
    "soft_black": "252629",
    "warm_white": "e9e4d9",
    "mint": "789b93",
    "kraft": "b88a60",
    "dressing": "ffffff",
    "optic": "10202c",
    "boucle": "e2d6bf",
    "twine": "cfc5b2",
    "piping": "baa990",
    "boucle_welt": "c5b59d",
    "leather": "9f633f",
    "leather_edge": "6d4630",
    "leather_welt": "714937",
    "twine_welt": "bbae97",
    "leather_dark": "533528",
    "slate": "5c6062",
    "bone": "ddd0b1",
    "check": "a29682",
    "rust": "964d30",
    "olive": "565b42",
    "canvas": "dcd5c6",
    "weft": "96775d",
    "sage": "71805b",
    "fern": "7b8848",
    "barkleaf": "4d5c3b",
    "latte": "887665",
    "moss": "5d7339",
    "ivy": "42592d",
    "kelp": "2d4724",
    "speckle": "66584a",
    "coffee": "3f2519",
    "rubber": "202223",
    "biscuit": "cfb786",
    "art": "ffffff",
    "bindery": "ffffff",
    "print": "ffffff",
    "sky": "ffffff",
    "porcelain": "e7dfca",
    "lacquer": "92452e",
    "steel": "989691",
    "amber": "a45b2a",
    "box": "bb9265",
    "bronze": "45342c",
    "chalk": "eeeae1",
    "chrome": "9ca2a8",
    "city": "b2c4d1",
    "cityview": "8da4b3",
    "clay": "ad5136",
    "cloud": "d7e0e6",
    "cocoa": "421d0c",
    "copper": "b65d3e",
    "rust_welt": "b65d3e",
    "floor": "a88160",
    "forest": "35574e",
    "glass": "5e7d81",
    "gold": "bb925b",
    "honey": "d39850",
    "ochre": "d29853",
    "petal": "f5f2e8",
    "pollen": "e4a629",
    "indigo": "263d5a",
    "ink": "222528",
    "ivory": "eae1cf",
    "percale": "e9e4d9",
    "jade": "6c978d",
    "leaf": "345736",
    "leaf2": "557337",
    "leaf3": "77915c",
    "light": "ffdfa6",
    "linen": "cbbda9",
    "lipstick": "8f3327",
    "mirror": "adc3c6",
    "mist": "c2cfd7",
    "nut": "73503a",
    "oak": "966f4e",
    "pages": "e1d6ba",
    "pale": "d8c9b1",
    "paper": "cbb696",
    "park": "849775",
    "peel": "ec8b20",
    "plaster": "e3dbcc",
    "sand": "b29c80",
    "screen": "1a2329",
    "shadow": "493729",
    "silver": "aba79e",
    "smoke": "364246",
    "soil": "291b11",
    "stem": "676237",
    "stone": "ded6c9",
    "tan": "b2744e",
    "tape": "9d774c",
    "terra": "a65f45",
    "travertine": "c3b39e",
    "walnut": "593928",
    "weave": "bfad93",
}


def texture(name):
    if name in ("soft_black", "warm_white", "mint"):
        return "polymer"
    if name == "kraft":
        return "kraft"
    if name == "steel":
        return "brushed"
    if name == "peel":
        return "rind"
    if name in ("porcelain", "terra", "jade", "lacquer"):
        return "glaze"
    if name == "floor":
        return "wood_floor"
    if name in ("oak", "nut", "walnut"):
        return "american_walnut_veneer"
    if name == "stone":
        return "Marble001"
    if name in ("moss", "ivy", "kelp", "barkleaf", "fern", "sage"):
        return "leaves"
    if name == "travertine":
        return "Travertine006"
    if name in (
        "boucle",
        "boucle_welt",
        "twine",
        "twine_welt",
        "slate",
        "bone",
        "olive",
        "rust",
    ):
        return "poly_wool_herringbone"
    if name in ("weave", "weft"):
        return "hessian_380"
    if name == "check":
        return "wool_boucle"
    if name in ("leather", "leather_dark", "leather_welt", "tan"):
        return "brown_leather"
    if name in ("plaster", "pale"):
        return "plastered_wall"
    if name in (
        "linen",
        "ivory",
        "percale",
        "sand",
        "canvas",
        "copper",
        "rust_welt",
        "forest",
        "indigo",
        "ochre",
    ):
        return "rough_linen"
    return ""


def physical(name):
    if name in ("soft_black", "warm_white", "mint"):
        return (0.398, 0.012)
    if name == "dressing":
        return (0.522, 0.006)
    if name == "optic":
        return (0.066, 0.43)
    if name == "steel":
        return (0.394, 0.659)
    if name == "porcelain":
        return (0.243, 0.012)
    if name == "peel":
        return (0.443, 0.0)
    if name == "lacquer":
        return (0.328, 0.127)
    if name in ("bronze", "gold", "chrome", "silver"):
        return (0.25, 0.78)
    if name in ("glass", "smoke", "mirror", "screen"):
        return (0.105, 0.72)
    if name in ("jade", "amber", "cocoa", "stone"):
        return (0.185, 0.05)
    if name in ("nut", "oak", "walnut", "floor", "travertine"):
        return (0.391, 0.017)
    if name in ("leather", "leather_dark", "leather_welt", "tan"):
        return (0.418, 0.01)
    return (0.715, 0.0)


def linear(s):
    def c(x):
        return ((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92

    return tuple(c(int(s[i : i + 2], 16) / 255.0) for i in (0, 2, 4))
