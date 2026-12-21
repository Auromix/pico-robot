"""Plan Unreal texture imports using only the installed scene catalog."""

import json
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Source:
    path: Path
    normal: bool
    mask: bool
    clamp_x: bool
    clamp_y: bool
    resize: tuple = ()


def plan(root, scenes):
    """Return package-specific import settings and compatible sampler defaults.

    The graph only needs a default of the correct sampler type. A scene binds
    its own maps at run time. No furniture, material or panorama name is shared
    between scenes except for the two required lighting inputs.
    """
    sources = {}
    defaults = {}
    for name in sorted(scenes):
        folder = root / name
        settings = folder / "materials.json"
        rules = json.loads(settings.read_text()) if settings.exists() else {}
        if not isinstance(rules, dict) or rules.keys() - {"clamp", "resize"}:
            raise ValueError(f"Unknown sampler settings in {name}")
        clamp, resize = rules.get("clamp", []), rules.get("resize", {})
        if not isinstance(clamp, list) or not isinstance(resize, dict):
            raise TypeError(f"Invalid sampler settings in {name}")
        paths = {}
        seen = set()
        for group in ("textures", "pbr"):
            for path in sorted((folder / group).glob("*")):
                if path.suffix not in (".jpg", ".png"):
                    continue
                key = path.stem
                if key.lower() in seen or not re.fullmatch("[A-Za-z0-9_]+", key):
                    raise ValueError(f"Duplicate or invalid texture name in {name}: {key}")
                if (group == "pbr") != key.endswith(("_normal", "_rough")):
                    raise ValueError(f"Unexpected map in {group}: {key}")
                paths[key] = path
                seen.add(key.lower())
        for required in ("interior", "irradiance"):
            if required not in paths:
                raise ValueError(f"{name} needs a {required} map")
        for key in [*clamp, *resize]:
            if key not in paths or paths[key].parent.name != "textures":
                raise ValueError(f"Unknown base map in {name}: {key}")
        for key, path in paths.items():
            normal, rough = key.endswith("_normal"), key.endswith("_rough")
            base = key.removesuffix("_normal").removesuffix("_rough")
            if (normal or rough) and not {base, base + "_normal", base + "_rough"} <= paths.keys():
                raise ValueError(f"Incomplete PBR set for {name}/{base}")
            size = resize.get(base, [])
            if base in resize and (
                not isinstance(size, list)
                or len(size) != 2
                or any(type(x) is not int or not 4 <= x <= 8192 or x & (x - 1) for x in size)
            ):
                raise ValueError(f"Expected a power-of-two resize for {name}/{base}")
            edge = base in clamp or base in {"irradiance", "supports"}
            dest = f"/Game/EnvironmentTextures/{name}/{key}"
            sources[dest] = Source(
                path,
                normal,
                rough or key == "supports",
                edge,
                edge or base == "interior",
                tuple(size),
            )
            if normal:
                defaults.setdefault("normal", dest)
            elif rough:
                defaults.setdefault("rough", dest)
            elif key in ("interior", "irradiance", "supports"):
                defaults.setdefault(key, dest)
            else:
                defaults.setdefault("colour", dest)
    if not sources:
        raise ValueError("The material generator needs at least one scene")
    defaults.setdefault("colour", defaults["irradiance"])
    return sources, defaults
