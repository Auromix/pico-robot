"""Export one reusable glTF 2.0 model per asset from a compiled scene.

Uses the on-device mesh and the same colour, relief and roughness inputs as
the Unreal materials. No Blender project, game engine or network is required.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
VERTEX = np.dtype([("p", "<3f"), ("n", "3i1"), ("rough", "u1"), ("uv", "<4f"), ("color", "4u1")])
HEADER = struct.Struct("<4s24sI")
BATCH = struct.Struct("<iIII32s4fI")
IDENT = re.compile(r"[a-z][a-z0-9_]{0,30}")
GLB_MAGIC = b"glTF"


@dataclass
class Section:
    surface: str
    gain: tuple
    vertices: np.ndarray
    faces: np.ndarray


def batches(data, world):
    """Read PRS1 sections in draw order, including the fixed architecture."""
    if len(data) < HEADER.size:
        raise ValueError("Incomplete scene header")
    magic, mark, count = HEADER.unpack_from(data)
    if (magic, mark) != (b"PRS1", world["fingerprint"].encode()) or not 0 < count <= 4096:
        raise ValueError("Scene and geometry do not match")
    pos = HEADER.size
    for _ in range(count):
        if pos + BATCH.size > len(data):
            raise ValueError("Incomplete scene section")
        index, zone, kind, nv, key, *gain, ni = BATCH.unpack_from(data, pos)
        pos += BATCH.size
        name = key.rstrip(b"\0").decode("ascii")
        if (
            not re.fullmatch("[A-Za-z0-9_]{1,31}", name)
            or not -1 <= index < len(world["instances"])
            or zone > 1024
            or kind not in (0, 1, 2)
            or not 0 < nv <= 1500000
            or not 0 < ni <= 6000000
            or ni % 3
            or not all(0 <= v <= 256 for v in gain)
        ):
            raise ValueError("Invalid scene section")
        vertices = np.frombuffer(data, VERTEX, nv, pos)
        pos += nv * VERTEX.itemsize
        faces = np.frombuffer(data, "<u4", ni, pos).reshape(-1, 3)
        pos += ni * 4
        if (
            faces.max() >= nv
            or not np.isfinite(vertices["p"]).all()
            or not np.isfinite(vertices["uv"]).all()
        ):
            raise ValueError("Invalid prop mesh")
        yield index, Section(name, tuple(gain), vertices, faces)
    if pos != len(data):
        raise ValueError("Incomplete prop mesh")


def unpack(data, world):
    pieces = defaultdict(list)
    for index, section in batches(data, world):
        if index >= 0:
            pieces[index].append(section)
    if len(pieces) != len(world["instances"]):
        raise ValueError("Incomplete prop mesh")
    return pieces


def unit(rows):
    lengths = np.linalg.norm(rows, axis=1, keepdims=True)
    if not np.isfinite(lengths).all() or np.any(lengths < 1.0e-10):
        raise ValueError("Missing basis vector")
    return rows / lengths


def y_up(vectors):
    """Right-handed Z up to right-handed Y up, without mirroring or rescaling."""
    return vectors[:, [0, 2, 1]].astype("f") * np.array([1, 1, -1], "f")


def tangents(points, normals, uv, faces):
    # Accumulate a basis for each UV island, including handedness on mirrored islands.
    a, b, c = faces.T
    delta1, delta2 = uv[b] - uv[a], uv[c] - uv[a]
    det = delta1[:, 0] * delta2[:, 1] - delta1[:, 1] * delta2[:, 0]
    inv = np.divide(1.0, det, where=np.abs(det) > 1e-10, out=np.zeros_like(det))[:, None]
    edge1, edge2 = points[b] - points[a], points[c] - points[a]
    u = inv * (delta2[:, 1:] * edge1 - delta1[:, 1:] * edge2)
    v = inv * (delta1[:, :1] * edge2 - delta2[:, :1] * edge1)
    tx, ty = np.zeros_like(points, "d"), np.zeros_like(points, "d")
    for indices in faces.T:
        np.add.at(tx, indices, u)
        np.add.at(ty, indices, v)
    n = unit(normals.astype("d"))
    tx -= n * (n * tx).sum(axis=1, keepdims=True)
    bad = np.linalg.norm(tx, axis=1) < 1e-7
    tx[bad] = np.cross(n[bad], np.eye(3)[np.abs(n[bad]).argmin(axis=1)])
    x = unit(tx)
    sign = np.where((np.cross(n, x) * ty).sum(axis=1) < 0, -1, 1)
    return np.column_stack((x, sign)).astype("<f4")


def map_path(base, group, stem):
    for suffix in (".jpg", ".png"):
        path = base / group / (stem + suffix)
        if path.is_file():
            return path
    return None


def encode(pixels, jpeg=False):
    out = BytesIO()
    image = Image.fromarray(pixels)
    if jpeg:
        image.save(out, format="JPEG", quality=94, subsampling=0)
    else:
        image.save(out, format="PNG", compress_level=5)
    return out.getvalue()


@lru_cache(maxsize=32)
def bake_colour(path, gain, tint):
    # Evaluate the room's diffuse shader into a portable sRGB base-colour map.
    # The gain may exceed glTF's [0,1] factor range. Clamp only at the output.
    with Image.open(path) as source:
        codes = np.asarray(source.convert("RGB"))
    u = np.arange(256)[:, None] / 255.0
    linear = np.where(u <= 0.04045, u / 12.92, ((u + 0.055) / 1.055) ** 2.4)
    value = np.clip((linear * gain[:3] + gain[3]) * tint, 0, 1)
    encoded = np.where(value < 0.0031308, 12.92 * value, 1.055 * value ** (1 / 2.4) - 0.055)
    lut = np.rint(255 * encoded).astype("u1")
    return encode(lut[codes, np.arange(3)], jpeg=path.suffix == ".jpg")


@lru_cache(maxsize=24)
def pack_pbr(path, rough):
    # glTF samples roughness from G and metalness from B. The uniform metal
    # factor belongs to the material, so its texture multiplier stays at one.
    with Image.open(path) as source:
        field = np.asarray(source.convert("L"))
    packed = np.full((*field.shape, 3), 255, "u1")
    packed[:, :, 1] = np.rint(np.clip(rough + (field / 255.0 - 0.5) * 0.27 * 0.34, 0, 1) * 255)
    return encode(packed)


class ObjectFile:
    def __init__(self, folder, key, spec):
        self.folder = folder
        self.payload = bytearray()
        self.images = {}
        self.primitives = []
        self.doc = {
            "asset": {
                "version": "2.0",
                "generator": "Auromix PICO Robot",
                "copyright": "Auromix contributors. See NOTICE.md",
            },
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [
                {
                    "name": key,
                    "mesh": 0,
                    "extras": {
                        "picoRobot": {"metres": True, "physicsFrame": "Z_UP", "asset": spec}
                    },
                }
            ],
            "meshes": [{"name": key, "primitives": self.primitives}],
            "materials": [],
            "bufferViews": [],
            "accessors": [],
        }

    def view(self, data, target=None):
        self.payload.extend(b"\0" * (-len(self.payload) % 4))
        record = {"buffer": 0, "byteOffset": len(self.payload), "byteLength": len(data)}
        self.payload.extend(data)
        if target:
            record["target"] = target
        views = self.doc["bufferViews"]
        views.append(record)
        return len(views) - 1

    def accessor(self, array, *, indices=False, bounds=False):
        array = np.ascontiguousarray(array, "<u4" if indices else "<f4")
        if not np.isfinite(array).all():
            raise ValueError("Non-finite geometry")
        item = {
            "count": len(array),
            "type": "SCALAR" if indices else f"VEC{array.shape[1]}",
            "componentType": 5125 if indices else 5126,
            "bufferView": self.view(array.tobytes(), 34963 if indices else 34962),
        }
        if bounds:
            item.update(min=array.min(0).tolist(), max=array.max(0).tolist())
        self.doc["accessors"].append(item)
        return len(self.doc["accessors"]) - 1

    def sample(self, data):
        key = hashlib.sha256(data).digest()
        if key not in self.images:
            index = len(self.images)
            self.images[key] = index
            mime = "image/png" if data.startswith(b"\x89PNG") else "image/jpeg"
            self.doc.setdefault("images", []).append(
                {"bufferView": self.view(data), "mimeType": mime}
            )
            self.doc.setdefault("textures", []).append({"source": index})
        return {"index": self.images[key]}

    def material(self, part, values):
        name = part.surface
        rgb = tuple((n / 255.0) ** 2.2 for n in values[:3])
        rough = values[4] / 255.0
        pbr = {
            "baseColorFactor": [*rgb, 1],
            "roughnessFactor": rough,
            "metallicFactor": values[3] / 255.0,
        }
        mat = {"name": name + "-" + bytes(values).hex(), "pbrMetallicRoughness": pbr}
        if name == "light":
            mat["emissiveFactor"] = rgb
        if name not in ("light", "plain"):
            diffuse = map_path(self.folder, "textures", name)
            if not diffuse:
                raise ValueError(f"Missing colour map for {name}")
            if part.gain == (1, 1, 1, 0):
                # Preserve every original label texel.
                pbr["baseColorTexture"] = self.sample(diffuse.read_bytes())
            else:
                pbr["baseColorTexture"] = self.sample(bake_colour(diffuse, part.gain, rgb))
                del pbr["baseColorFactor"]
            normal = map_path(self.folder, "pbr", name + "_normal")
            micro = map_path(self.folder, "pbr", name + "_rough")
            if normal and micro:
                mat["normalTexture"] = dict(self.sample(normal.read_bytes()), scale=0.35)
                pbr["metallicRoughnessTexture"] = self.sample(pack_pbr(micro, rough))
                del pbr["roughnessFactor"]
        self.doc["materials"].append(mat)
        return mat

    def append(self, part, *, cavity=True):
        v = part.vertices
        props = np.column_stack((v["color"], v["rough"]))
        ids, subset = np.unique(props, axis=0, return_inverse=True)
        bindings = subset.ravel()[part.faces]
        if not (bindings == bindings[:, :1]).all():
            raise ValueError("Per-face material variation requires a new exporter")
        for i, params in enumerate(ids):
            triangles = part.faces[bindings[:, 0] == i]
            if not len(triangles):
                continue
            used, index = np.unique(triangles.ravel(), return_inverse=True)
            selected = v[used]
            mat = self.material(part, params.tolist())
            xyz = y_up(selected["p"])
            normals = unit(y_up(selected["n"]))
            attrs = {"POSITION": self.accessor(xyz, bounds=True), "NORMAL": self.accessor(normals)}
            if "baseColorTexture" in mat["pbrMetallicRoughness"]:
                coords = selected["uv"][:, :2]
                attrs["TEXCOORD_0"] = self.accessor(coords)
                if "normalTexture" in mat:
                    attrs["TANGENT"] = self.accessor(
                        tangents(xyz, normals, coords, index.reshape(-1, 3))
                    )
            if cavity and part.surface != "light":
                accessibility = 0.16 + 0.84 * selected["uv"][:, 2:] ** 2
                attrs["COLOR_0"] = self.accessor(np.repeat(accessibility[:, :1], 3, axis=1))
            self.primitives.append(
                {
                    "attributes": attrs,
                    "indices": self.accessor(index, indices=True),
                    "material": len(self.doc["materials"]) - 1,
                }
            )

    def serialize(self):
        self.doc["buffers"] = [{"byteLength": len(self.payload)}]
        description = json.dumps(
            self.doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        ).encode()
        description += b" " * (-len(description) % 4)
        self.payload.extend(b"\0" * (-len(self.payload) % 4))
        return (
            struct.pack(
                "<4sIII4s",
                GLB_MAGIC,
                2,
                28 + len(description) + len(self.payload),
                len(description),
                b"JSON",
            )
            + description
            + struct.pack("<I4s", len(self.payload), b"BIN\0")
            + self.payload
        )


def group_instances(world, groups):
    """Only collapse instances with identical local geometry and library data."""
    libraries = {}
    result = {}
    for index, item in enumerate(world["instances"]):
        key = item["asset"]
        namespace, asset = key.split("/")
        if not IDENT.fullmatch(namespace) or not IDENT.fullmatch(asset):
            raise ValueError("Expected library/asset identifier")
        if namespace not in libraries:
            libraries[namespace] = json.loads((ROOT / "assets" / f"{namespace}.json").read_text())
        spec = libraries[namespace]["assets"][asset]
        if any(item.get(k) != value for k, value in spec.items()):
            raise ValueError("Rebuild scene before exporting " + key)
        if key in result:
            _, originals, ids = result[key]
            if len(originals) != len(groups[index]) or not all(
                a.surface == b.surface
                and a.gain == b.gain
                and np.array_equal(a.vertices, b.vertices)
                and np.array_equal(a.faces, b.faces)
                for a, b in zip(originals, groups[index], strict=True)
            ):
                raise ValueError(f"Conflicting meshes for {key} in {ids[0]} and {item['id']}")
            ids.append(item["id"])
        else:
            result[key] = (spec, groups[index], [item["id"]])
    return result


def build(slug, output):
    if not IDENT.fullmatch(slug):
        raise ValueError("Expected scene ID")
    world = json.loads((ROOT / "host/pico_robot/worlds.json").read_text())[slug]
    folder = ROOT / "scenes" / slug
    groups = unpack((folder / "model.prscene").read_bytes(), world)
    assets = group_instances(world, groups)
    output.mkdir(exist_ok=True, parents=True)
    models = {}
    for key, (spec, parts, ids) in assets.items():
        namespace, asset = key.split("/")
        model = ObjectFile(folder, key, spec)
        for part in parts:
            model.append(part)
        raw = model.serialize()
        name = f"{namespace}-{asset}.glb"
        (output / name).write_bytes(raw)
        models[key] = {
            "file": name,
            "instances": ids,
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "triangles": sum(len(x.faces) for x in parts),
            "physics": spec,
        }
        print(key, models[key]["triangles"], len(raw), flush=True)
    manifest = {
        "scene": slug,
        "fingerprint": world["fingerprint"],
        "units": "m",
        "model_axes": "Y up",
        "physics_axes": "Z up",
        "models": models,
    }
    (output / "library.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    # Make equal model packs byte-identical across working directories and
    # file timestamps. Explicit membership keeps local renders out of the ZIP.
    with zipfile.ZipFile(output.with_suffix(".zip"), "w") as bundle:

        def write(folder, name):
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            bundle.writestr(entry, (folder / name).read_bytes(), zipfile.ZIP_DEFLATED)

        for item in models.values():
            write(output, item["file"])
        write(output, "library.json")
        for file in ("LICENSE", "NOTICE.md", "tools/author/maps.lock.json", "docs/objects.md"):
            write(ROOT, file)
    print(f"Exported {len(models)} assets for {len(world['instances'])} instances")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scene", default="cloud_home")
    p.add_argument("--out", type=Path, default=ROOT / "dist" / "Cloud-Home-Objects")
    options = p.parse_args()
    build(options.scene, options.out.resolve())
