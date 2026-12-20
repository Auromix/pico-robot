"""Newton CPU dynamics. The model, states, control and step are owned by Newton."""

from __future__ import annotations

import math

import mujoco
import newton
import numpy as np
import warp as wp

from .mjcf import robot_xml, scene_xml
from .model import DT, WORLDS, Body, Goal, Interaction, Snapshot, home, ik, placed

NO_INTERACTION = Interaction()


def drive(obj, q, qd, target):
    # Pick a natural frequency according to the mechanism and expected load.
    if obj["motion"] == "ball":
        kp, kd = 0.55, 0.05
    elif obj["motion"] == "slide":
        kp, kd = (640.0, 12.0) if obj.get("stiffness") else (535.0, 53.0)
    else:
        kp, kd = (
            (0.412, 0.021)
            if obj["mass"] < 0.2
            else (37.0 * obj["mass"] / 2.6, 5.2 * obj["mass"] / 2.6)
        )
    effort = kp * (target - q) - kd * qd
    return min(obj["force"], max(-obj["force"], effort))


class NewtonWorld:
    def __init__(self, pack, scene=None):
        wp.init()
        wp.set_device("cpu")
        self.pack = pack
        self.scene = scene or next(iter(WORLDS.values()))
        self.items = self.scene["instances"]
        self.count = len(pack["chains"])
        self.starts = np.cumsum([0] + [len(c["joints"]) + 2 for c in pack["chains"]]).tolist()
        self.n = self.starts[-1]
        builder = newton.ModelBuilder()
        # Explicit zero matches local MJCF. Newton's default predictive margin otherwise
        # produces hundreds of unnecessary candidate contacts across the apartment.
        builder.default_shape_cfg.gap = 0.0
        builder.add_mjcf(robot_xml(pack), enable_self_collisions=False)
        builder.add_mjcf(
            scene_xml(self.scene, pack), enable_self_collisions=True, collapse_fixed_joints=False
        )
        self.model = builder.finalize()
        self.model.set_gravity(tuple(self.scene["gravity"]))
        self.q0 = np.array([q for i, t in enumerate(home(pack)) for q in ik(pack, i, t)])
        qstart = self.model.joint_q_start.numpy()
        dstart = self.model.joint_qd_start.numpy()
        self.free = {}
        self.indices = []
        names = {n.rsplit("/", 1)[-1]: i for i, n in enumerate(self.model.body_label)}
        joints = {n.rsplit("/", 1)[-1]: i for i, n in enumerate(self.model.joint_label)}
        expected_nq = expected_nv = self.n
        for o in self.items:
            body = names["obj_" + o["id"]]
            if o["motion"] == "fixed":
                self.indices.append((body, -1, -1))
                continue
            j = joints["dof_" + o["id"]]
            q, v = int(qstart[j]), int(dstart[j])
            if (q, v) != (expected_nq, expected_nv):
                raise RuntimeError("unexpected Newton coordinate order")
            self.indices.append((body, q, v))
            if o["motion"] == "free":
                self.free[o["id"]] = q
            expected_nq += {"free": 7, "ball": 4}.get(o["motion"], 1)
            expected_nv += {"free": 6, "ball": 3}.get(o["motion"], 1)
        if self.model.joint_coord_count != expected_nq or self.model.joint_dof_count != expected_nv:
            raise RuntimeError("degree-of-freedom mismatch")
        self.model.joint_q.numpy()[: self.n] = self.q0
        self.solver = newton.solvers.SolverMuJoCo(
            self.model,
            use_mujoco_cpu=True,
            use_mujoco_contacts=True,
            cone="elliptic",
            impratio=12.0,
            iterations=32,
            tolerance=1e-10,
        )
        self.mj = self.solver.mj_model
        self.data = self.solver.mj_data
        if (self.mj.nq, self.mj.nv) != (expected_nq, expected_nv):
            raise RuntimeError("solver layout mismatch")
        for o, (_, q, v) in zip(self.items, self.indices, strict=True):
            if o["motion"] == "ball":
                # Newton's MJCF importer currently loses the ball cone bound on re-export.
                j = int(np.flatnonzero(self.mj.jnt_qposadr == q)[0])
                if self.mj.jnt_dofadr[j] != v:
                    raise RuntimeError("unexpected ball joint index")
                self.mj.jnt_range[j, :] = [0.0, o["limits"][1]]
                self.mj.jnt_limited[j] = True
        self.shapes = self.solver.mjc_geom_to_newton_shape.numpy().reshape(-1)
        self.fingers = {}
        lookup = {f"arm{i}_finger{j}": (i, j) for i in range(self.count) for j in (0, 1)}
        for shape, body in enumerate(self.model.shape_body.numpy()):
            if body >= 0 and (key := self.model.body_label[body].rsplit("/", 1)[-1]) in lookup:
                self.fingers[shape] = lookup[key]
        if len(self.fingers) != 2 * self.count:
            raise RuntimeError("missing contact pads")
        self.jaw_geoms = {
            i: self.fingers[s] for i, s in enumerate(self.shapes) if s in self.fingers
        }
        self.force = np.zeros(6)

        def values(name, pad):
            return np.array(
                [v for c in pack["chains"] for v in [*(j[name] for j in c["joints"]), pad, pad]]
            )

        self.kp, self.kd = values("kp", 1850), values("kd", 19)
        self.limit, self.speed = values("effort", 15), values("velocity", 0.18)
        self.pad_slots = [k for end in self.starts[1:] for k in (end - 2, end - 1)]
        self.reset()

    def reset(self, layout=None):
        poses = placed(self.scene, layout or {})
        mujoco.mj_resetData(self.mj, self.data)
        self.a, self.b, self.control = self.model.state(), self.model.state(), self.model.control()
        self.a.joint_q.assign(self.model.joint_q)
        self.a.joint_qd.assign(self.model.joint_qd)
        q = self.a.joint_q.numpy()
        for name, p in poses.items():
            i = self.free[name]
            q[i : i + 7] = p
        newton.eval_fk(self.model, self.a.joint_q, self.a.joint_qd, self.a)
        self.data.qpos[: self.n] = self.q0
        mujoco.mj_forward(self.mj, self.data)
        self.controls = self.control.joint_f.numpy()
        self.controls.fill(0)
        self.u = self.controls[: self.n]
        self.views = [
            (a.joint_q.numpy(), a.joint_qd.numpy(), a.body_q.numpy(), a.body_qd.numpy())
            for a in (self.a, self.b)
        ]
        self.ticks = 0
        self.last = self.q0.copy()
        self.previous = None
        self.goal = self.q0.copy()
        for item, (index, _, _) in zip(self.items, self.indices, strict=True):
            expected = poses.get(item["id"], item["position"] + item["rotation"])
            if np.linalg.norm(self.views[0][2][index, :3] - expected[:3]) > 0.0001:
                raise RuntimeError("Newton frame mismatch for " + item["id"])

    def interaction(self, action, q, v, b):
        self.controls[self.n :] = 0.0
        if action.item == -1:
            return
        if not action.valid(self.scene):
            raise ValueError("invalid object command")
        i = action.item
        body, qi, vi = self.indices[i]
        obj = self.items[i]
        mode = obj["motion"]
        if mode == "free":
            target = np.array(action.point)
            f = obj["mass"] * (
                119.0 * (target - b[body, :3]) - 20.0 * v[vi : vi + 3] - self.scene["gravity"]
            )
            self.controls[vi : vi + 3] = f * min(
                1.0, max(15.0, obj["mass"] * 28.0) / (np.linalg.norm(f) + 1e-9)
            )
        elif mode == "ball":
            axis = np.array(obj["axis"])
            vec = q[qi : qi + 3]
            if q[qi + 3] < 0:
                vec = -vec
            tau = 0.275 * (axis * action.value - 2 * vec) - 0.048 * v[vi : vi + 3]
            self.controls[vi : vi + 3] = np.clip(tau, -obj["force"], obj["force"])
        else:
            self.controls[vi] = drive(obj, q[qi], v[vi], action.value)

    def step(self, targets: tuple[Goal, ...], action: Interaction = NO_INTERACTION):
        if len(targets) != self.count:
            raise ValueError("unexpected arm count")
        if targets != self.previous:
            self.goal = np.array([q for i, t in enumerate(targets) for q in ik(self.pack, i, t)])
            self.previous = targets
        q, v, b, _ = self.views[self.ticks % 2]
        self.interaction(action, q, v, b)
        rate = np.clip((self.goal - self.last) / DT, -self.speed, self.speed)
        self.last += rate * DT
        rate[self.pad_slots] = 0.0
        torque = (
            self.kp * (self.last - q[: self.n])
            + self.kd * (rate - v[: self.n])
            + self.data.qfrc_bias[: self.n]
        )
        self.u[:] = np.clip(torque, -self.limit, self.limit)
        if not np.isfinite(self.controls).all():
            raise RuntimeError("non-finite effort")
        self.a.clear_forces()
        self.solver.step(self.a, self.b, self.control, None, DT)
        self.a, self.b = self.b, self.a
        self.ticks += 1
        if not np.isfinite(self.views[self.ticks % 2][0]).all():
            raise RuntimeError("non-finite physics state")

    def read(self):
        normals = [[0.0, 0.0] for _ in range(self.count)]
        for k, contact in enumerate(self.data.contact):
            if contact.efc_address < 0:
                continue
            for geom in contact.geom:
                which = self.jaw_geoms.get(int(geom))
                if which is not None:
                    mujoco.mj_contactForce(self.mj, self.data, k, self.force)
                    normals[which[0]][which[1]] += float(self.force[0])
        q, _, b, _ = self.views[self.ticks % 2]
        bodies = []
        for o, (index, j, _) in zip(self.items, self.indices, strict=True):
            if o["motion"] == "ball":
                x, y, z, w = map(float, q[j : j + 4])
                a = sum(p * k for p, k in zip((x, y, z), o["axis"], strict=True))
                value = 2 * math.atan2(a if w >= 0 else -a, abs(w))
            elif o["motion"] in ("free", "fixed"):
                value = 0.0
            else:
                value = float(q[j])
            bodies.append(Body(o["id"], tuple(map(float, b[index])), value))
        return Snapshot(
            self.ticks,
            tuple(
                tuple(map(float, q[start:end])) for start, end in zip(self.starts, self.starts[1:])
            ),
            tuple(tuple(v) for v in normals),
            tuple(bodies),
        )
