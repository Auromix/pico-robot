"""A detached sleeping pillow retains a fabric underside and both stitched edges."""

import math

import pytest

from tools.author.jackets import VOLUMES, artwork
from tools.author.percale import CUFF, cut, panel


@pytest.mark.parametrize("width", [1.987, 1.59, 1.14])
@pytest.mark.parametrize("left", (True, False))
def test_pillow_skins(width, left):
    size = (width * 0.43, 0.518, 0.194)
    xs, rows = cut(size[0], left)
    assert xs == sorted(set(xs)) and xs[0] == -1 and xs[-1] == 1
    assert [size[0] / 2 * (1 - abs(xs[i])) for i in rows] == pytest.approx(CUFF)
    for phase in (0, 0.23, 0.49, 0.82):
        supported = 0
        crest = -1
        for u in xs:
            for j in range(23):
                v = -math.cos(math.pi * j / 22)
                top, uv = panel(size, phase, u, v, 1)
                back, other = panel(size, phase, u, v, -1)
                assert top[:2] == back[:2] and uv == other
                bottom = -size[2] / 2
                assert back[2] >= bottom
                supported += int(back[2] == bottom)
                crest = max(crest, top[2])
                if abs(u) == 1 or abs(v) == 1:
                    assert top == back
                else:
                    assert top[2] - back[2] > 0.009
        assert 50 < supported < len(xs) * 15
        assert 0.080 < crest < 0.116


def test_jackets_clear_spines_and_keys():
    # The top left of the texture is the rug and keyboard. The right half
    # contains the spines. Leave enough gutter to keep page edges distinct.
    rects = [(314, 1937, 996, 2036)]
    for number in VOLUMES:
        rects.extend(artwork(number))
    for i, (x, y, r, b) in enumerate(rects):
        assert 8 <= x < r <= 1016 and 1439 <= y < b <= 2040
        for x2, y2, r2, b2 in rects[:i]:
            assert max(x - r2, x2 - r, y - b2, y2 - b) >= 12
