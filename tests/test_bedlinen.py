"""Regression tests for the contact grid shared by the duvet, runner and woven bands."""

import math

import pytest

from tools.author.bedlinen import Pattern


@pytest.mark.parametrize("width,x", [(1.987, 15.186), (1.59, 15.215), (1.14, 11.953)])
def test_linen_cut(width, x):
    pattern = Pattern(width, x * 0.87)
    assert set(pattern.run_x) < set(pattern.x)
    assert set(pattern.run_y) < set(pattern.y)
    assert pattern.x == sorted(set(pattern.x)) and pattern.y == sorted(set(pattern.y))
    assert max(b - a for a, b in zip(pattern.x, pattern.x[1:])) <= 0.043
    assert max(b - a for a, b in zip(pattern.y, pattern.y[1:])) <= 0.043
    for u in pattern.x:
        for v in pattern.y:
            top, axis = pattern.surface(u, v)
            bottom, uv = pattern.point(u, v, back=True)
            assert math.isclose(math.hypot(*axis), 1)
            assert uv == (u, v)
            assert 0.0089 < math.dist(top, bottom) < 0.0471
            assert top[2] > -0.69
            if abs(u) < 0.1 and v == pattern.foot:
                assert top[2] < -0.26
    for u in pattern.run_x:
        for v in pattern.run_y:
            face, uv = pattern.point(u, v)
            back, uv2 = pattern.point(u, v, runner=True, back=True)
            cloth, uv3 = pattern.point(u, v, runner=True)
            stripe, uv4 = pattern.point(u, v, runner=True, seam=True)
            assert uv == uv2 == uv3 == uv4
            assert math.isclose(math.dist(face, back), 0.0011)
            assert 0.006 < math.dist(back, cloth) < 0.018
            assert math.isclose(math.dist(cloth, stripe), 0.001)
            assert math.isclose(math.dist(face, stripe), math.dist(back, cloth) + 0.0021)
