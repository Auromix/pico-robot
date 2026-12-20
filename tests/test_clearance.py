"""Sweep every mounted asset with each robot at the reference posture."""

import math

import pytest
from pico_robot.mjcf import local_xml
from pico_robot.model import CATALOG, WORLDS, home, ik

mj = pytest.importorskip("mujoco")
np = pytest.importorskip("numpy")


@pytest.mark.parametrize("robot", CATALOG.values(), ids=CATALOG.keys())
def test_mechanism_clearance(robot):
    for scene in WORLDS.values():
        model = mj.MjModel.from_xml_string(local_xml(robot, scene))
        data = mj.MjData(model)
        q = [v for i, t in enumerate(home(robot)) for v in ik(robot, i, t)]
        data.qpos[: len(q)] = q
        initial = data.qpos.copy()
        for item in scene["instances"]:
            if item["motion"] in ("free", "fixed"):
                continue
            for q0 in np.linspace(*item["limits"], 61):
                data.qpos[:] = initial
                value = data.joint("dof_" + item["id"]).qpos
                if item["motion"] == "ball":
                    value[:] = [math.cos(q0 / 2), *(math.sin(q0 / 2) * np.array(item["axis"]))]
                else:
                    value[0] = q0
                mj.mj_forward(model, data)
                for contact in data.contact:
                    assert contact.dist >= -0.0001, (
                        robot["id"],
                        item["id"],
                        q0,
                        contact.dist,
                        contact.geom,
                    )
