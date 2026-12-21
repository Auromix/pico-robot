from __future__ import annotations

import io
import math
import socket
import threading
from types import SimpleNamespace

import pytest
from pico_robot import server
from pico_robot.model import (
    CATALOG,
    IDENTITY,
    WORLDS,
    Body,
    JointTarget,
    Snapshot,
    Target,
    fk,
    home,
    ik,
    placed,
)
from pico_robot.server import Service, Session, parse_bind, receive

SCENE = WORLDS["cloud_home"]
ROBOT = CATALOG["franka"]


class Spy:
    """Count solver calls without integrating time. Real solver tests run separately."""

    def __init__(self, pack, scene):
        self.pack = pack
        self.scene = scene
        self.reset()

    def reset(self, layout=None):
        self.goals = home(self.pack)
        self.steps = 0
        self.layout = layout or {}

    def step(self, targets, action):
        self.steps += 1
        self.goals, self.action = targets, action

    def read(self):
        return Snapshot(
            self.steps,
            tuple(ik(self.pack, i, t) for i, t in enumerate(self.goals)),
            tuple((0.0, 0.0) for _ in self.goals),
            tuple(
                Body(o["id"], self.layout.get(o["id"], (*o["position"], *o["rotation"])))
                for o in self.scene["instances"]
            ),
        )


def bind(n=0):
    return f"B 17 franka {ROBOT['fingerprint']} cloud_home {SCENE['fingerprint']} {n}".split()


def command(seq=1, steps=0, policy=0, mask=0, action="0 0 0 0 0", kind="T"):
    targets = home(ROBOT)
    head = f"C 17 {seq} {steps} 0 {policy} {mask} ".split()
    for _ in range(mask.bit_count()):
        head.extend(["0", ".06", ".5", "0", "0", "0", "1"])
    head += [kind, "0"]
    head += (
        ["-0.14", "-0.08", ".228", "0", "0", "0", "1"]
        if kind == "T"
        else list(map(str, ik(ROBOT, 0, targets[0])[:-2]))
    )
    return head + action.split()


def test_epoch_rebind_and_single_step():
    backend = Spy(ROBOT, SCENE)
    s = Session(17, ROBOT, SCENE, backend)
    for i in range(1, 5):
        assert s.command(command(i, 0)).step == 0
    assert s.command(command(5, 1)).step == 1
    assert s.command(command(6, 11, kind="J")).step == 12
    assert isinstance(backend.goals[0], JointTarget)
    with pytest.raises(ValueError):
        s.command(command(6, 5))
    assert backend.steps == 12
    assert s.command(command(7, 3, action="12 1.7 0 0 0")).step == 15
    assert backend.action.item == 11
    with pytest.raises(ValueError):
        s.command(command(8, 4, action="12 14 0 0 0"))
    assert backend.steps == 15


@pytest.mark.parametrize(
    "line",
    [
        b"PR1 B 1\n",
        b"PR3  B\n",
        b"PR3 A",
        b"PR3 A \r\n",
        b"PR3 \xff\n",
        b"PR3 C " + b"x" * 16384 + b"\n",
        b"",
        b"pr3 A\n",
        b"PR3\x00 \n",
    ],
)
def test_bad_frames(line):
    with pytest.raises((ValueError, EOFError)):
        receive(io.BytesIO(line))


@pytest.mark.parametrize(
    "place,value",
    [
        (1, "3"),
        (2, "3"),
        (3, "26"),
        (3, "-1"),
        (4, "1"),
        (5, "1"),
        (6, "8"),
        (7, "D"),
        (8, "1.1"),
        (9, "NaN"),
        (9, "inf"),
        (12, "0.9"),
        (16, "42"),
        (19, "1e999"),
    ],
)
def test_bad_command_is_atomic(place, value):
    s = Session(17, ROBOT, SCENE, Spy(ROBOT, SCENE))
    row = command(1, 5)
    row[place] = value
    with pytest.raises(ValueError):
        s.command(row)
    assert s.backend.steps == 0 and s.seq == 0


def test_body_is_optional_and_policy_only_advances_on_steps():
    class Policy:
        def __init__(self):
            self.seen = []

        def sample(self, state, request):
            self.seen.append(request.body)
            return request.requested

    policy = Policy()
    s = Session(17, ROBOT, SCENE, Spy(ROBOT, SCENE), policy)
    s.command(command(1, 0, 1, 7))
    assert not policy.seen
    s.command(command(2, 6, 1, 5))
    assert policy.seen[0].waist == policy.seen[0].right_leg == (0.0, 0.06, 0.5, 0, 0, 0, 1)
    assert policy.seen[0].left_leg is None
    s.command(command(3, 6, 1, 0))
    assert policy.seen[1].waist is None
    assert s.backend.steps == 12


def test_invalid_policy_cannot_step():
    class Policy:
        def sample(self, state, request):
            return (Target(10, 10, 10),)

    s = Session(17, ROBOT, SCENE, Spy(ROBOT, SCENE), Policy())
    with pytest.raises(ValueError):
        s.command(command(steps=4, policy=1))
    assert s.backend.steps == 0


def test_strict_scene_binding():
    row = bind(1) + ["0", "-.205", "0", ".025", "0", "0", "0", "1"]
    epoch, pack, scene, layout = parse_bind(row)
    assert epoch == 17 and pack is ROBOT and scene is SCENE and layout["tea"][0] == -0.205
    with pytest.raises(ValueError):
        parse_bind(row + ["unexpected"])
    for index in [1, 2, 3, 4, 5, 6, 7]:
        new = list(row)
        new[index] = "unknown"
        with pytest.raises(ValueError):
            parse_bind(new)
    with pytest.raises(ValueError):
        parse_bind(bind(2) + row[7:] + row[7:])


def test_layout_exclusions():
    initial = placed(SCENE, {})
    assert len(initial) == sum(x["motion"] == "free" for x in SCENE["instances"])
    for key, pose in [
        ("island_hinge", initial["tea"]),
        ("?", initial["tea"]),
        ("tea", (1, 2, 3, *IDENTITY)),
        ("tea", (0, 0, 0.025, 0, 0, 0, 2)),
        ("tea", (float("nan"), 0, 0.025, *IDENTITY)),
        ("tea", (0.115, -0.138, 0.025, *IDENTITY)),
        ("tea", (0, 0, 0.025, 1, 0, 0, 0)),
    ]:
        with pytest.raises(ValueError):
            placed(SCENE, {key: pose})


@pytest.mark.parametrize("pack", CATALOG.values(), ids=CATALOG.keys())
def test_all_chains(pack):
    for i, t in enumerate(home(pack)):
        q = ik(pack, i, t)
        assert len(q) == len(pack["chains"][i]["joints"]) + 2
        assert math.dist(fk(pack, i, q[:-2])[:3], (t.x, t.y, t.z)) < 0.0004
        assert ik(pack, i, JointTarget(q[:-2])) == pytest.approx(q)
        for bad in (
            Target(20, 0, 0.2),
            Target(0.1, 0, 0.2, rotation=(0, 0, 0, 0)),
            JointTarget((0,)),
            JointTarget((float("nan"),) * len(q[:-2])),
            JointTarget(q[:-2], 2),
        ):
            with pytest.raises(ValueError):
                ik(pack, i, bad)


def test_live_transport_framing():
    service = Service(Spy)
    left, right = socket.socketpair()

    def listen():
        with left, pytest.raises(EOFError):
            service.handle(left)

    thread = threading.Thread(target=listen)
    thread.start()
    with right, right.makefile("rb") as f:
        for fields in (bind(), command(1, 1), command(2, 0)):
            message = ("PR3 " + " ".join(fields) + "\n").encode()
            right.sendall(message[:2])
            right.sendall(message[2:])
            response = receive(f)
            if fields[0] == "B":
                assert response == ["A", "17", ROBOT["fingerprint"], SCENE["fingerprint"], "0", "0"]
            else:
                assert response[:4] == ["S", "17", fields[2], "1"]
                assert len(response) == 4 + 11 + 8 * len(SCENE["instances"])
    thread.join(3)
    assert not thread.is_alive()


def test_late_step_never_sends_a_snapshot(monkeypatch):
    # Simulate one slow solver call without making the test depend on machine load.
    assert server.LEASE == 0.25
    clock = iter((10.0, 10.251))
    monkeypatch.setattr(server, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    service = Service(Spy)
    left, right = socket.socketpair()
    with left, right, right.makefile("rb") as f:
        right.settimeout(2)
        for fields in (bind(), command(1, 1)):
            right.sendall(("PR3 " + " ".join(fields) + "\n").encode())
        with pytest.raises(TimeoutError, match="advance exceeded"):
            service.handle(left)
        left.shutdown(socket.SHUT_WR)
        assert receive(f)[0] == "A"
        assert f.read() == b""
    # The next bind resets the advanced backend before exposing state.
    assert next(iter(service.worlds.values())).steps == 1
    assert service.load(ROBOT["id"]).read().step == 0


@pytest.mark.parametrize("angles", [(0.0, 0.0, 0.0), (0.2, 0.5, 1.27)])
def test_layout_static_and_mounted_obstacles(angles):
    point = (-0.49, -0.183, 0.025)
    pose = (*point, *IDENTITY)
    assert placed(SCENE, {"tea": pose})["tea"] == pose
    geom = {
        "center": point,
        "size": (0.081, 0.065, 0.1),
        "pitch": angles[0],
        "roll": angles[1],
        "yaw": angles[2],
    }
    with pytest.raises(ValueError, match="static geometry"):
        placed({**SCENE, "static": [*SCENE["static"], geom]}, {"tea": pose})
    fixed = {
        "id": "mounted",
        "motion": "fixed",
        "yaw": angles[2],
        "position": point,
        "size": (0.05, 0.04, 0.07),
    }
    with pytest.raises(ValueError, match="overlap"):
        placed({**SCENE, "instances": [*SCENE["instances"], fixed]}, {"tea": pose})
