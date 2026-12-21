"""The wall visibility check must detect even a one-pixel edge."""

import pytest
from PIL import Image

from unreal.Tools.compare_views import compare, inspect, review_names


def test_views(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    name = "pico-salon.png"
    assert {"salon", "welcome", "operation"} <= set(review_names())
    frame = Image.new("RGBA", (40, 20), "gray")
    frame.paste("white", (1, 1, 12, 10))
    frame.save(a / name)
    with pytest.raises(FileNotFoundError):
        compare(a, b, ["salon"])
    with pytest.raises(ValueError, match="same file"):
        compare(a, a, ["salon"])
    frame.putalpha(0)
    frame.save(b / name)
    assert compare(a, b, ["salon"]) == 0
    frame.putpixel((39, 19), (128, 128, 129, 0))
    frame.save(b / name)
    assert compare(a, b, ["salon"]) == 1
    frame.crop((0, 0, 39, 20)).save(b / name)
    with pytest.raises(ValueError, match="dimensions"):
        compare(a, b, ["salon"])
    Image.new("RGB", frame.size).save(b / name)
    with pytest.raises(ValueError, match="blank"):
        compare(a, b, ["salon"])


@pytest.mark.parametrize("backdrop", ["black", "white"])
def test_detect_missing_room_with_visible_window(tmp_path, backdrop):
    image = Image.new("RGBA", (80, 40), backdrop)
    image.paste("#83accb", (4, 6, 53, 29))
    image.putalpha(0)
    image.save(tmp_path / "pico-welcome.png")
    with pytest.raises(ValueError, match="clipped lighting"):
        inspect(tmp_path, ["welcome"])


def test_probing_renderer_eyes(tmp_path, monkeypatch):
    from unreal.Tools import compare_views

    sent = []
    monkeypatch.setattr(
        compare_views.subprocess, "run", lambda cmd, **opts: sent.append((cmd, opts))
    )
    tool = tmp_path / "test_partitions"
    with pytest.raises(ValueError, match="explicit eye"):
        compare_views.check_geometry(tool, ["welcome"])
    assert not sent
    compare_views.check_geometry(tool, ["navigation", "salon", "galbot"])
    ((cmd, opts),) = sent
    assert cmd == [tool.resolve(), "--views"]
    assert opts["check"]
    rows = [line.split() for line in opts["input"].splitlines()]
    assert [n for n, *_ in rows] == ["salon", "galbot"]
    assert len(rows[0]) == 4
    assert float(rows[0][2]) < 0 < float(rows[0][1])
