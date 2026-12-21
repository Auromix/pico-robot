"""Version 3 loopback transport. One scene owner, no wall clock integration."""

from __future__ import annotations

import importlib
import logging
import math
import socket
import time

from .model import (
    CATALOG,
    WORLDS,
    BodyInput,
    Input,
    Interaction,
    JointTarget,
    Target,
    ik,
    normal,
    placed,
)

PORT = 49371
VERSION = "PR3"
LIMIT = 16384
MAX_STEPS = 25
LEASE = 0.25
BACKEND = "pico_robot.newton_backend:NewtonWorld"
LOG = logging.getLogger("pico-robot")


def factory(spec):
    module, name = spec.split(":", 1)
    return getattr(importlib.import_module(module), name)


def receive(reader):
    line = reader.readline(LIMIT + 1)
    if not line:
        raise EOFError
    if len(line) > LIMIT or not line.endswith(b"\n") or not line[:-1].decode("ascii").isprintable():
        raise ValueError("framing")
    fields = line[:-1].decode("ascii").split(" ")
    if fields[0] != VERSION or len(fields) < 2 or "" in fields:
        raise ValueError("version")
    return fields[1:]


def send(stream, *values):
    out = (VERSION + " " + " ".join(map(str, values)) + "\n").encode("ascii")
    if len(out) > LIMIT:
        raise ValueError("message too long")
    stream.sendall(out)


def snapshot(stream, epoch, seq, state):
    row = []
    for arm, pads in zip(state.joints, state.normals, strict=True):
        row.extend((*arm, *pads))
    for obj in state.objects:
        row.extend((*obj.pose, obj.value))
    if not all(math.isfinite(v) for v in row):
        raise ValueError("non-finite state")
    send(stream, "S", epoch, seq, state.step, *(format(v, ".9g") for v in row))


class Tokens:
    def __init__(self, fields):
        self.fields = fields
        self.i = 0

    def word(self):
        if self.i >= len(self.fields):
            raise ValueError("missing field")
        self.i += 1
        return self.fields[self.i - 1]

    def number(self, limit):
        t = self.word()
        if not 1 <= len(t) <= 18 or not t.isdecimal() or int(t) > limit:
            raise ValueError("integer range")
        return int(t)

    def real(self):
        t = self.word()
        if len(t) > 32 or not all(c in "0123456789.eE+-" for c in t):
            raise ValueError("invalid number")
        x = float(t)
        if not math.isfinite(x) or abs(x) > 10000:
            raise ValueError("invalid number")
        return x

    def pose(self):
        p = tuple(self.real() for _ in range(7))
        if not normal(p[3:]):
            raise ValueError("invalid pose")
        return p

    def end(self):
        if self.i != len(self.fields):
            raise ValueError("trailing data")


def parse_bind(fields):
    row = Tokens(fields)
    if row.word() != "B":
        raise ValueError("bind")
    epoch = row.number(10**18 - 1)
    pack = CATALOG.get(row.word())
    fingerprint = row.word()
    scene = WORLDS.get(row.word())
    world_hash = row.word()
    if (
        not epoch
        or not pack
        or pack["fingerprint"] != fingerprint
        or not scene
        or scene["fingerprint"] != world_hash
    ):
        raise ValueError("mismatch")
    changes = {}
    for _ in range(row.number(len(scene["instances"]))):
        obj = scene["instances"][row.number(len(scene["instances"]) - 1)]
        if obj["id"] in changes:
            raise ValueError("duplicate instance")
        changes[obj["id"]] = row.pose()
    row.end()
    return epoch, pack, scene, placed(scene, changes)


class Session:
    def __init__(self, epoch, pack, scene, backend, policy=None):
        self.epoch, self.pack, self.scene, self.backend, self.policy = (
            epoch,
            pack,
            scene,
            backend,
            policy,
        )
        self.seq = 0
        self.step = 0

    def checked(self, goals):
        if not isinstance(goals, tuple) or len(goals) != len(self.pack["chains"]):
            raise ValueError("arm count")
        for i, goal in enumerate(goals):
            ik(self.pack, i, goal)
        return goals

    def command(self, fields):
        row = Tokens(fields)
        if (
            row.word() != "C"
            or row.number(10**18 - 1) != self.epoch
            or row.number(10**18 - 1) != self.seq + 1
        ):
            raise ValueError("sequence")
        steps = row.number(MAX_STEPS)
        arm = row.number(len(self.pack["chains"]) - 1)
        policy = row.number(1)
        if policy and self.policy is None:
            raise ValueError("policy not installed")
        mask = row.number(7)
        body = BodyInput(*(row.pose() if mask & (1 << i) else None for i in range(3)))
        targets = []
        for chain in self.pack["chains"]:
            tag = row.word()
            close = row.real()
            if tag == "J":
                targets.append(JointTarget(tuple(row.real() for _ in chain["joints"]), close))
            elif tag == "T":
                pose = row.pose()
                targets.append(Target(*pose[:3], close, pose[3:]))
            else:
                raise ValueError("target kind")
        action = Interaction(
            row.number(len(self.scene["instances"])) - 1,
            row.real(),
            tuple(row.real() for _ in range(3)),
        )
        row.end()
        if not action.valid(self.scene):
            raise ValueError("invalid object command")
        goals = self.checked(tuple(targets))
        # One bounded policy invocation per advance. Zero-step polls are pure reads.
        if steps and policy:
            goals = self.checked(self.policy.sample(self.backend.read(), Input(goals, arm, body)))
        for _ in range(steps):
            self.backend.step(goals, action)
        snapshot = self.backend.read()
        if snapshot.step != self.step + steps:
            raise ValueError("unexpected backend time")
        self.seq += 1
        self.step += steps
        return snapshot


class Service:
    def __init__(self, backend=BACKEND, policy=None):
        self.backend = backend
        self.make = factory(backend) if isinstance(backend, str) else backend
        self.algorithm = factory(policy) if isinstance(policy, str) else policy
        self.worlds = {}

    def load(self, key, scene_id=None, layout=None):
        if scene_id is None:
            scene_id = next(iter(WORLDS))
        k = key, scene_id
        if k not in self.worlds:
            self.worlds[k] = self.make(CATALOG[key], WORLDS[scene_id])
        self.worlds[k].reset(layout)
        return self.worlds[k]

    def handle(self, stream):
        stream.settimeout(5)
        with stream.makefile("rb") as reader:
            epoch, pack, scene, layout = parse_bind(receive(reader))
            LOG.info("Opening %s in %s", pack["id"], scene["id"])
            backend = self.load(pack["id"], scene["id"], layout)
            session = Session(
                epoch, pack, scene, backend, self.algorithm(pack, scene) if self.algorithm else None
            )
            send(
                stream,
                "A",
                epoch,
                pack["fingerprint"],
                scene["fingerprint"],
                int(self.algorithm is not None),
                int(self.backend == BACKEND),
            )
            stream.settimeout(2.0)
            while True:
                fields = receive(reader)
                start = time.monotonic()
                result = session.command(fields)
                elapsed = time.monotonic() - start
                if elapsed > LEASE:
                    LOG.warning("Discarding late simulation advance (%.1f ms)", elapsed * 1000)
                    raise TimeoutError("advance exceeded deadline")
                snapshot(stream, epoch, session.seq, result)

    def serve(self, port=PORT):
        with socket.create_server(("127.0.0.1", port), backlog=1) as server:
            LOG.info("Waiting at 127.0.0.1:%d", server.getsockname()[1])
            while True:
                client, _ = server.accept()
                with client:
                    client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    try:
                        self.handle(client)
                    except TimeoutError:
                        LOG.warning("Simulator stopped at the connection or advance deadline")
                    except (EOFError, OSError):
                        LOG.info("Simulator detached")
                    # A plugin failure ends its session. It must not shut down the listener.
                    except Exception as exc:  # noqa: BLE001
                        LOG.warning("Simulator halted (%s)", type(exc).__name__)
                        try:
                            send(client, "E", "mismatch" if str(exc) == "mismatch" else "rejected")
                        except OSError:
                            pass
