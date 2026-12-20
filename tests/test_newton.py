"""A contact test, with an open-jaw control, on every shipped mechanism."""

import math

import pytest
from pico_robot.model import CATALOG, DT, GOAL, START, demo

pytest.importorskip("newton")
from pico_robot.newton_backend import NewtonBench


@pytest.mark.parametrize("key", CATALOG)
def test_transfer(key):
    pack = CATALOG[key]
    sim = NewtonBench(pack)
    for grasp in [True, False]:
        sim.reset()
        hold = []
        settled = []
        for k in range(6250):
            sim.step(demo(pack, k * DT, grasp))
            if k % 10 != 9:
                continue
            s = sim.read()
            assert all(math.isfinite(v) for arr in (*s.joints, s.cube, s.velocity) for v in arr)
            assert len(s.joints) == len(pack["home_m"])
            if 1800 <= s.step <= 3300:
                hold.append(s)
            if s.step >= 5650:
                settled.append(s)
        if grasp:
            assert all(
                min(s.normals[0]) > 0.1 and s.cube[2] > 0.125 and not s.grounded for s in hold
            )
            assert max(s.cube[2] for s in hold) - min(s.cube[2] for s in hold) < 0.002
            assert all(
                math.dist(s.cube[:3], GOAL) < 0.01 and s.grounded and max(s.normals[0]) < 0.01
                for s in settled
            )
        else:
            assert all(s.grounded and math.dist(s.cube[:3], START) < 0.002 for s in hold + settled)
        assert len(hold) == 151 and len(settled) > 50
