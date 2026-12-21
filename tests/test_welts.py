"""Ensure fine stitching shares the right light chart at cushion boundaries."""

import pytest

np = pytest.importorskip("numpy")
from tools.author.welts import inherit_uv


def example():
    # The first edge belongs to two UV islands. The top face is horizontal.
    cloth = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, -1], [0, 0, 0.003]], dtype="f")
    faces = np.array([[0, 1, 2], [1, 0, 3]])
    charts = np.array(
        [[[0.23, 0.21], [0.32, 0.4], [0.2, 0.41]], [[0.95, 0.7], [0.96, 0.8], [0.97, 0.86]]],
        dtype="f",
    )
    r = 0.00245
    # The separate vertex at z=.003 is closer to the first point than
    # the centreline. Nearest-neighbour assignment would break the seam.
    cord = np.array([[0, 0, r], [1, 0, r], [1, -r, 0], [0, -r, 0]], dtype="f")
    trim = np.array([[0, 1, 2], [3, 0, 2]])
    return cloth, faces, charts, cord, trim


def test_welt_uses_one_continuous_surface_chart():
    cloth, faces, charts, cord, trim = example()
    result = inherit_uv(cloth, faces, charts, cord, trim)
    expected = charts[0, np.array([[0, 1, 1], [0, 0, 1]])]
    assert np.array_equal(result, expected)
    assert np.array_equal(inherit_uv(cloth, faces[::-1], charts[::-1], cord, trim), expected)


def test_welt_refuses_broken_stitching():
    cloth, faces, charts, cord, trim = example()
    with pytest.raises(ValueError, match="chart"):
        inherit_uv(cloth, faces, charts[:1], cord, trim)
    detached = cord.copy()
    detached[0, 0] += 0.04
    with pytest.raises(ValueError, match="vertex|Detached"):
        inherit_uv(cloth, faces, charts, detached, trim)
    # Opposite corners of the two panels have no common edge.
    detached[:2] += cloth[2]
    detached[2:] += cloth[3]
    detached[:4, 0] = 0
    with pytest.raises(ValueError, match="unconnected"):
        inherit_uv(cloth, faces, charts, detached, np.array([[0, 2, 3]]))
