"""Loopback-only, single-client simulation service. Use adb reverse for the USB hop."""

from __future__ import annotations

import importlib
import json
import logging
import math
import re
import socket
import time
from pathlib import Path

from .model import CATALOG, DT, Target, demo, home, ik

PORT = 49371
DEADLINE = 0.20
IDLE_TIMEOUT = 1.0
MAX_LINE = 1024
PROTOCOL = "PR1"
LOG = logging.getLogger("pico-robot")


def factory(spec):
    """Load only an operator-selected installed module. Never take code paths from the peer."""
    module, sep, attr = spec.partition(":")
    if not sep or not all(word.isidentifier() for word in module.split(".") + [attr]):
        raise ValueError("Use installed.module:factory")
    return getattr(importlib.import_module(module), attr)


def receive(reader):
    raw = reader.readline(MAX_LINE + 1)
    if not raw:
        raise EOFError()
    if len(raw) > MAX_LINE or not raw.endswith(b"\n"):
        raise ValueError("frame length")
    fields = raw.decode("ascii").split()
    if len(fields) < 3 or fields[0] != PROTOCOL:
        raise ValueError("protocol version")
    return fields


def send(stream, *values):
    frame = (" ".join(map(str, (PROTOCOL, *values))) + "\n").encode("ascii")
    if len(frame) > MAX_LINE:
        raise ValueError("snapshot length")
    stream.sendall(frame)


def floats(values):
    if not all(math.isfinite(x) for x in values):
        raise ValueError("invalid state")
    return [format(x, ".9g") for x in values]


def snapshot(stream, epoch, seq, state):
    values = [*state.cube, *state.velocity]
    for q, contacts in zip(state.joints, state.normals, strict=True):
        values.extend((*q, *contacts))
    send(stream, "S", epoch, seq, state.step, int(state.grounded), *floats(values))


def check(pack, targets):
    if len(targets) != len(pack["home_m"]):
        raise ValueError("arm count")
    for i, t in enumerate(targets):
        ik(pack, i, t)


class Session:
    def __init__(self, pack, world, plugin=None, recorder=None):
        self.pack = pack
        self.world = world
        self.plugin = plugin
        self.record = recorder
        self.seq = 0
        self.clock = None
        self.rest = 0.0
        self.step_count = 0
        self.play = False
        self.mode = 0
        self.arm = 0
        self.targets = home(pack)
        self.requested = self.targets
        self.enabled = False
        self.unlock = False

    def advance(self, now):
        if self.clock is None:
            self.clock = now
        dt = now - self.clock
        if not 0 <= dt <= IDLE_TIMEOUT or (dt > DEADLINE and self.enabled):
            raise TimeoutError("command expired")
        if dt > DEADLINE:
            # Nothing may be integrated across a missed lease. Only passive
            # monitoring and the built-in demonstration can survive a short pause.
            if self.mode != 0 and self.play:
                raise TimeoutError("expired interactive session")
            self.rest = 0
            dt = 0
        self.clock = now
        if not self.play:
            return
        # Bound catch-up work after a scheduling stall. Physics keeps a fixed dt,
        # so under sustained load simulation time advances more slowly.
        self.rest += min(dt, 0.024)
        while self.rest + 1e-10 >= DT:
            if self.mode == 0:
                desired = demo(self.pack, self.step_count * DT)
            elif self.mode == 3:
                desired = tuple(self.plugin.sample(self.world.read(), self.requested, self.arm))
                check(self.pack, desired)
            else:
                desired = self.requested
            bounded = []
            for prev, target in zip(self.targets, desired, strict=True):
                delta = (target.x - prev.x, target.y - prev.y, target.z - prev.z)
                scale = min(1, 0.36 * DT / max(math.hypot(*delta), 1e-12))
                grip = prev.close + min(0.01, max(-0.01, target.close - prev.close))
                bounded.append(
                    Target(
                        prev.x + scale * delta[0],
                        prev.y + scale * delta[1],
                        prev.z + scale * delta[2],
                        grip,
                    )
                )
            self.targets = tuple(bounded)
            self.world.step(self.targets)
            self.step_count += 1
            if self.record:
                self.record.step(self)
            self.rest -= DT

    def command(self, fields, epoch, now):
        n = len(self.targets)
        if len(fields) != 8 + 4 * n or fields[1:3] != ["C", epoch]:
            raise ValueError("epoch or count")
        seq, mode, arm, play, enabled = map(int, fields[3:8])
        if seq != self.seq + 1 or seq >= 2**53:
            raise ValueError("sequence")
        if mode not in (0, 1, 2, 3) or (mode == 3 and not self.plugin) or not 0 <= arm < n:
            raise ValueError("mode")
        if play not in (0, 1) or enabled not in (0, 1) or (enabled and not play):
            raise ValueError("flags")
        targets = tuple(Target(*map(float, fields[k : k + 4])) for k in range(8, len(fields), 4))
        check(self.pack, targets)
        # Advance the interval covered by the previous sample, never integrate a missing interval.
        self.advance(now)
        if mode != self.mode or arm != self.arm or not play:
            self.unlock = False
        if not enabled:
            self.unlock = True
        if enabled and not self.unlock:
            raise ValueError("release clutch before enabling")
        self.mode, self.arm, self.seq, self.play, self.enabled = (
            mode,
            arm,
            seq,
            bool(play),
            bool(enabled),
        )
        if enabled and mode in (1, 2):
            self.requested = tuple(
                targets[i] if i == arm else t for i, t in enumerate(self.targets)
            )
        else:
            self.requested = self.targets
        if self.record:
            self.record.command(self, fields, now)
        return self.world.read()


class Recorder:
    def __init__(self, directory, epoch, pack, backend, policy):
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        self.file = (path / f"host-{time.time_ns()}.jsonl").open("x", encoding="utf-8")
        self.write("bind", epoch=epoch, pack=pack, backend=backend, policy=policy, dt=DT, version=1)

    def write(self, event, **values):
        self.file.write(
            json.dumps(dict(event=event, **values), allow_nan=False, separators=(",", ":")) + "\n"
        )

    def command(self, session, fields, now):
        self.write("command", seq=session.seq, received_ns=round(now * 1e9), fields=fields)

    def step(self, session):
        world = session.world
        state = world.read()
        self.write(
            "step",
            seq=session.seq,
            step=state.step,
            joints=state.joints,
            normals_N=state.normals,
            cube=state.cube,
            velocity=state.velocity,
            grounded=state.grounded,
            targets=[[t.x, t.y, t.z, t.close] for t in session.targets],
            **(world.diagnostics() if hasattr(world, "diagnostics") else {}),
        )

    def close(self):
        self.file.close()


class Service:
    def __init__(self, backend="pico_robot.newton_backend:NewtonBench", policy=None, record=None):
        self.backend = backend
        self.policy = policy
        self.folder = record
        self.worlds = {}
        self.make = factory(backend)
        self.algorithm = factory(policy) if policy else None

    def load(self, key):
        if key not in self.worlds:
            self.worlds[key] = self.make(CATALOG[key])
        self.worlds[key].reset()
        return self.worlds[key]

    def handle(self, stream):
        stream.settimeout(4)
        with stream.makefile("rb") as f:
            fields = receive(f)
            if len(fields) != 5 or fields[1] != "B":
                raise ValueError("bind")
            epoch, key, digest = fields[2:]
            if not re.fullmatch("[1-9][0-9]{0,17}", epoch):
                raise ValueError("epoch")
            if key not in CATALOG or digest != CATALOG[key]["fingerprint"]:
                raise ValueError("robot_packs_differ")
            pack = CATALOG[key]
            LOG.info("Opening %s simulator", key)
            world = self.load(key)
            plugin = self.algorithm(pack) if self.algorithm else None
            recorder = (
                Recorder(self.folder, epoch, pack, self.backend, self.policy)
                if self.folder
                else None
            )
            try:
                session = Session(pack, world, plugin, recorder)
                send(
                    stream,
                    "A",
                    epoch,
                    key,
                    digest,
                    int(bool(plugin)),
                    int(self.backend == "pico_robot.newton_backend:NewtonBench"),
                )
                stream.settimeout(IDLE_TIMEOUT)
                while True:
                    fields = receive(f)
                    start = time.monotonic()
                    state = session.command(fields, epoch, start)
                    cost = time.monotonic() - start
                    if cost > 0.055:
                        LOG.warning("Slow frame %.1f ms", cost * 1000)
                    if cost > DEADLINE and session.mode != 0:
                        raise TimeoutError("expired interactive calculation")
                    snapshot(stream, epoch, session.seq, state)
            finally:
                if recorder:
                    recorder.close()
                LOG.info("Simulator stopped")

    def serve(self, port=PORT):
        with socket.create_server(("127.0.0.1", port), backlog=1) as server:
            LOG.info("Waiting at 127.0.0.1:%d", server.getsockname()[1])
            while True:
                client, _ = server.accept()
                with client:
                    client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    try:
                        self.handle(client)
                    except (EOFError, OSError) as e:
                        LOG.info("Client disconnected %s", e)
                    except Exception as e:
                        LOG.warning("World stopped %s", e)
                        try:
                            send(
                                client,
                                "E",
                                "pack" if str(e) == "robot_packs_differ" else "rejected",
                            )
                        except OSError:
                            pass
