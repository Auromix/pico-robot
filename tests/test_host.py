import io
import json
import socket
from types import SimpleNamespace

import pytest
from pico_robot.model import CATALOG, DT, Snapshot, Target, demo, home, ik
from pico_robot.server import Recorder, Service, Session, factory, receive, snapshot


class Tiny:
    """No solver, used only to inspect session admission and time."""

    def __init__(self, pack):
        self.pack = pack
        self.reset()

    def reset(self):
        self.ticks = 0
        self.applied = home(self.pack)

    def step(self, targets):
        self.applied = targets
        self.ticks += 1

    def read(self):
        return Snapshot(
            self.ticks,
            tuple(ik(self.pack, i, t) for i, t in enumerate(self.applied)),
            tuple((0.0, 0.0) for _ in self.applied),
            (0.0, 0.0, 0.025, 0.0, 0.0, 0.0, 1.0),
            (0.0, 0.0, 0.0),
            True,
        )


def row(seq, mode=1, arm=0, play=1, enable=0, epoch=19, x="-.14"):
    return f"PR1 C {epoch} {seq} {mode} {arm} {play} {enable} {x} -.08 .18 0".split()


@pytest.fixture
def session():
    p = CATALOG["arc"]
    return Session(p, Tiny(p))


def test_clock_and_clutch(session):
    session.command(row(1), "19", 10.0)
    session.command(row(2, enable=1, x=".14"), "19", 10.01)
    assert session.world.ticks == 5
    assert session.world.applied[0].x == -0.14
    session.command(row(3, enable=0), "19", 10.02)
    last = session.world.applied[0].x
    assert -0.14 < last < -0.136
    session.command(row(4, enable=0), "19", 10.03)
    assert session.world.applied[0].x == last
    session.command(row(5, play=0), "19", 10.04)
    session.command(row(6, play=0), "19", 10.14)
    assert session.world.ticks == 20


def test_revoke_lease(session):
    session.command(row(1), "19", 0.0)
    session.command(row(2, enable=1), "19", 0.01)
    with pytest.raises(TimeoutError):
        session.command(row(3, enable=1), "19", 0.25)
    assert session.world.ticks == 5


def test_never_leap_after_demo_stall(session):
    session.command(row(1, mode=0), "19", 0.0)
    session.command(row(2, mode=0), "19", 0.071)
    assert session.world.ticks == 12
    session.command(row(3, mode=0), "19", 0.5)
    assert session.world.ticks == 12
    with pytest.raises(TimeoutError):
        session.command(row(4, mode=0), "19", 1.51)


@pytest.mark.parametrize(
    "bad",
    [
        row(1, epoch=18),
        row(1, mode=4),
        row(1, mode=3),
        row(2),
        row(1, x="nan"),
        row(1, x="0.35"),
        row(1, x="-inf"),
        row(1, arm=2),
        row(1, enable=1),
        row(1, play=0, enable=1),
    ],
)
def test_refuse_invalid_frame(session, bad):
    with pytest.raises(ValueError):
        session.command(bad, "19", 1.0)
    assert session.world.ticks == 0 and session.seq == 0


def test_duplicate(session):
    session.command(row(1), "19", 0.0)
    with pytest.raises(ValueError):
        session.command(row(1), "19", 0.10)
    assert session.world.ticks == 0


def test_recording(session, tmp_path):
    f = Recorder(tmp_path, "19", session.pack, "tiny", None)
    session.record = f
    session.command(row(1), "19", 1.0)
    session.command(row(2), "19", 1.01)
    f.close()
    data = [json.loads(line) for line in next(tmp_path.glob("*.jsonl")).read_text().splitlines()]
    assert [x["event"] for x in data] == ["bind", "command"] + ["step"] * 5 + ["command"]
    assert data[-2]["seq"] == 1 and data[-2]["step"] == 5


def test_pack_mismatch_before_engine_load():
    left, right = socket.socketpair()
    with left, right:
        left.sendall(b"PR1 B 19 arc bad-hash\n")
        with pytest.raises(ValueError, match="robot_packs_differ"):
            Service("pico_robot.model:home").handle(right)


def test_frame_bounds():
    for bad in [b"PR2 B 19\n", b"PR1 B 19", b"a" * 1024 + b"\n", b"PR1 B \xff\n"]:
        with pytest.raises(ValueError):
            receive(io.BytesIO(bad))


def test_only_operator_can_choose_plugins(session):
    assert factory("pico_robot.model:home") is home
    for bad in ["os", "../tmp:hook", "name:foo()", "package;unlink:attr"]:
        with pytest.raises(ValueError):
            factory(bad)
    session.plugin = SimpleNamespace(sample=lambda *args: (Target(20.0, 0.0, 0.1),))
    session.command(row(1, mode=3), "19", 0.0)
    with pytest.raises(ValueError):
        session.command(row(2, mode=3), "19", 0.01)
    assert session.world.ticks == 0


@pytest.mark.parametrize("key", CATALOG)
def test_limits_and_snapshot(key):
    pack = CATALOG[key]
    for t in range(651):
        for i, target in enumerate(demo(pack, t * 0.02)):
            assert len(ik(pack, i, target)) == len(pack["joint_limits"]) + 2
    state = Tiny(pack).read()
    buffer = io.BytesIO()
    snapshot(SimpleNamespace(sendall=buffer.write), "42", 1, state)
    assert buffer.getvalue().startswith(b"PR1 S 42 1 0 1 ")
    assert len(buffer.getvalue()) < 1024


def test_finite_target():
    with pytest.raises(ValueError):
        ik(CATALOG["arc"], 0, Target(0, -0.1, float("nan")))
    assert DT == 0.002
