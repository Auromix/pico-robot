"""Check the optional dynamic lighting boundary before cooking any content."""

import struct

import pytest

from unreal.Tools.stage import check_field

KEY = "1234567890abcdef12345678"


def grid(counts=(2, 3, 4), step=(0.2, 0.3, 0.25), origin=(0, -1, 0)):
    header = struct.pack("<4s24s3I6f", b"PRL2", KEY.encode(), *counts, *origin, *step)
    return header + bytes(24 * 30)


def test_light_grid_matches_current_scene(tmp_path):
    path = tmp_path / "field.prlight"
    path.write_bytes(grid())
    check_field(path, KEY)
    with pytest.raises(ValueError, match="fingerprint"):
        check_field(path, KEY[::-1])


@pytest.mark.parametrize(
    "invalid",
    [
        grid()[:52],
        grid()[:-1],
        grid() + b"\0",
        b"PRL1" + grid()[4:],
        grid(counts=(1, 3, 8)),
        grid(counts=(1024, 1024, 256)),
        grid(origin=(0, 0, float("inf"))),
        grid(step=(float("nan"), 0.25, 0.2)),
        grid(step=(0.2, 0.25, -0.2)),
    ],
    ids=["header", "short", "long", "version", "flat", "oversized", "origin", "nan", "step"],
)
def test_reject_invalid_grid(tmp_path, invalid):
    path = tmp_path / "field.prlight"
    path.write_bytes(invalid)
    with pytest.raises(ValueError, match="field.prlight"):
        check_field(path, KEY)
