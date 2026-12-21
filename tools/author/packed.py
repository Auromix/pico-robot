"""Read the specific tightly packed GLB layout produced by library.ObjectFile."""

import json
import struct

import numpy as np


def read(raw):
    magic, version, total, size, kind = struct.unpack_from("<4sIII4s", raw)
    if (magic, version, total, kind) != (b"glTF", 2, len(raw), b"JSON"):
        raise ValueError("Invalid GLB header")
    doc = json.loads(raw[20 : 20 + size])
    start = 28 + size
    n = len(raw) - start
    if (
        struct.unpack_from("<I4s", raw, start - 8) != (n, b"BIN\0")
        or doc["buffers"] != [{"byteLength": n}]
        or any("uri" in image for image in doc.get("images", ()))
    ):
        raise ValueError("Expected one self-contained buffer")

    def array(index, kind):
        record = doc["accessors"][index]
        view = doc["bufferViews"][record["bufferView"]]
        dtype = 5125 if kind == "SCALAR" else 5126
        if (record["type"], record["componentType"]) != (kind, dtype):
            raise ValueError("Unexpected GLB attribute")
        if "byteStride" in view or record.get("byteOffset", 0) or "sparse" in record:
            raise ValueError("Expected tightly packed attributes")
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[kind]
        count = record["count"] * width
        offset = view["byteOffset"]
        if (
            view["buffer"] != 0
            or count <= 0
            or count * 4 != view["byteLength"]
            or not 0 <= offset <= n - count * 4
            or offset % 4
        ):
            raise ValueError("Invalid attribute range")
        values = np.frombuffer(raw, "<u4" if width == 1 else "<f4", count, start + offset)
        if not np.isfinite(values).all():
            raise ValueError("Non-finite model data")
        return values.reshape(-1, 3 if width == 1 else width)

    return doc, array
