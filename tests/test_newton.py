"""Headless mechanisms and contact tests. No recording, scoring, simulation shortcuts or hardware."""

import math

import pytest

pytest.importorskip("newton")
from pico_robot.model import CATALOG, WORLDS, Interaction, JointTarget, Target, fk, home, ik
from pico_robot.newton_backend import NewtonWorld

SCENE = WORLDS["cloud_home"]


@pytest.fixture(scope="module", params=CATALOG)
def env(request):
    return NewtonWorld(CATALOG[request.param], SCENE)


def ramp(x):
    x = max(0, min(1, x))
    return x * x * (3 - 2 * x)


def test_resting_assets(env):
    env.reset()
    goals = home(env.pack)
    for _ in range(640):
        env.step(goals)
    snapshot = env.read()
    for item, body in zip(SCENE["instances"], snapshot.objects, strict=True):
        if item["motion"] != "free":
            continue
        drift = math.dist(body.pose[:3], item["position"])
        assert drift < 0.009, (item["id"], drift)
        alignment = sum(q * p for q, p in zip(item["rotation"], body.pose[3:], strict=True))
        assert abs(alignment) > 0.9995, (item["id"], alignment)


def test_reference_grasp(env):
    env.reset()
    targets = list(home(env.pack))
    # A true bilateral contact must sustain the object against gravity.
    for k in range(1950):
        z = 0.228 - 0.2 * ramp(k / 760) + 0.143 * ramp((k - 1210) / 610)
        targets[0] = Target(-0.14, -0.08, z, ramp((k - 775) / 335))
        env.step(tuple(targets))
    s = env.read()
    print(env.pack["id"], "lift", s.body("tea").pose[2] - 0.025, "normals", s.normals)
    assert s.body("tea").pose[2] > 0.15
    assert min(s.normals[0]) > 0
    targets[0] = Target(-0.14, -0.08, 0.171)
    for _ in range(480):
        env.step(tuple(targets))
    assert env.read().body("tea").pose[2] == pytest.approx(0.025, abs=0.004)


def test_vase_neck_grip_and_release(env):
    """Use the same finger pads on the narrow neck, with the wide base below."""
    env.reset(
        {
            "tea": (-0.382, -0.095, 0.025, 0, 0, 0, 1),
            "olive": (-0.14, -0.08, 0.128, 0, 0, 0, 1),
        }
    )
    goals = list(home(env.pack))
    start = env.read().body("olive").pose[:3]
    first = None
    for k in range(2220):
        z = 0.228 + 0.006 * ramp(k / 70)
        z += 0.075 * (ramp((k - 500) / 425) - ramp((k - 1050) / 425))
        z += 0.070 * ramp((k - 1740) / 320)
        closure = 0.44 * (ramp((k - 55) / 330) - ramp((k - 1475) / 190))
        goals[0] = Target(-0.14, -0.08, z, closure)
        env.step(tuple(goals))
        if first is None:
            state = env.read()
            if k < 55:
                assert max(state.normals[0]) < 0.01
            if min(state.normals[0]) > 0:
                # Two pads, 46 mm from centre and 6 mm thick on either side.
                first = 0.080 - sum(state.joints[0][-2:])
                assert first == pytest.approx(0.0682, abs=0.0015)
        if k == 1020:
            held = env.read()
            assert first is not None
            assert min(held.normals[0]) > 1
            assert held.body("olive").pose[2] - start[2] > 0.055
        if k == 1740:
            assert max(env.read().normals[0]) < 0.01
    end = env.read().body("olive").pose
    assert math.dist(end[:3], start) < 0.008
    assert abs(end[6]) > 0.999


def test_every_mechanism(env):
    env.reset()
    goals = home(env.pack)
    for i, item in enumerate(SCENE["instances"]):
        if item["motion"] in ("free", "fixed"):
            continue
        goal = item["limits"][1] * 0.69
        for _ in range(690):
            env.step(goals, Interaction(i, goal))
        s = env.read().objects[i]
        print(env.pack["id"], item["id"], goal, s.value)
        assert 0.62 * goal < s.value <= item["limits"][1] + 0.02
        for _ in range(395):
            env.step(goals, Interaction(i, 0))
        assert abs(env.read().objects[i].value) < max(0.003, 0.15 * item["limits"][1])


def test_joint_and_six_dof(env):
    env.reset()
    goals = home(env.pack)
    for arm, t in enumerate(goals):
        for sign in (-1.0, 1.0):
            r = (0.0, 0.0, math.sin(0.032 * sign), math.cos(0.032 * sign))
            pose = Target(t.x, t.y, t.z, 0.0, r)
            cmd = list(goals)
            cmd[arm] = pose
            for _ in range(520):
                env.step(tuple(cmd))
            actual = fk(env.pack, arm, env.read().joints[arm][:-2])
            assert math.dist(actual[:3], (t.x, t.y, t.z)) < 0.004
            assert abs(sum(a * b for a, b in zip(actual[3:], r))) > 0.99996
        q = list(ik(env.pack, arm, t)[:-2])
        q[0] += 0.094 if q[0] < 0 else -0.094
        cmd[arm] = JointTarget(tuple(q))
        for _ in range(685):
            env.step(tuple(cmd))
        assert env.read().joints[arm][0] == pytest.approx(q[0], abs=0.01)


def test_layout_force_and_reset(env):
    env.reset({"tea": (-0.243, 0.072, 0.025, 0, 0, 0, 1)})
    s = env.read()
    assert len(s.objects) == len(SCENE["instances"])
    assert s.body("tea").pose[0] == pytest.approx(-0.243)
    for _ in range(490):
        env.step(home(env.pack), Interaction(0, 0, (-0.243, 0.072, 0.146)))
    assert env.read().body("tea").pose[2] > 0.135
    env.reset()
    assert env.read().step == 0
    assert env.read().body("tea").pose[0] == pytest.approx(-0.14)
    with pytest.raises(ValueError):
        env.reset({"island_hinge": (0, 0, 0, 0, 0, 0, 1)})
