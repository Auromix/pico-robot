"""Newton CPU backend. Every link, jaw and free object advances in SolverMuJoCo."""

from __future__ import annotations

import mujoco
import newton
import numpy as np
import warp as wp

from .mjcf import robot_xml
from .model import DT, START, Snapshot, Target, home, ik


class NewtonBench:
    def __init__(self, pack):
        wp.init()
        wp.set_device("cpu")
        self.pack = pack
        arms = home(pack)
        self.count = len(arms)
        self.width = len(pack["joint_limits"]) + 2
        self.n = self.count * self.width
        builder = newton.ModelBuilder()
        builder.add_mjcf(robot_xml(pack), enable_self_collisions=False)
        self.table = builder.add_shape_box(
            -1,
            xform=wp.transform(wp.vec3(0.0, 0.0, -0.025), wp.quat_identity()),
            hx=0.43,
            hy=0.31,
            hz=0.025,
        )
        self.cube = builder.add_body(
            xform=wp.transform(wp.vec3(*START), wp.quat_identity()), label="cube"
        )
        self.object_shape = builder.add_shape_box(
            self.cube, hx=0.025, hy=0.025, hz=0.025, label="test_block"
        )
        self.model = builder.finalize()
        self.q0 = np.array([q for i, t in enumerate(arms) for q in ik(pack, i, t)])
        if self.model.joint_dof_count != self.n + 6 or self.model.joint_coord_count != self.n + 7:
            raise RuntimeError("MJCF degree-of-freedom mismatch")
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
        self.shapes = self.solver.mjc_geom_to_newton_shape.numpy().reshape(-1)
        self.fingers = {}
        shape_body = self.model.shape_body.numpy()
        for shape, body in enumerate(shape_body):
            if body < 0:
                continue
            name = self.model.body_label[body].split("/")[-1]
            for i in range(self.count):
                for j in range(2):
                    if name == f"arm{i}_finger{j}":
                        self.fingers[shape] = (i, j)
        if len(self.fingers) != 2 * self.count:
            raise RuntimeError("missing named finger collision shapes")
        self.force = np.zeros(6)
        if pack["architecture"] == "cartesian":
            kp, kd = [3400, 3000, 2600], [95, 78, 64]
        else:
            kp, kd = [460, 580, 400, 250, 160], [16, 20, 11, 6.3, 4.6]
        self.kp = np.tile(kp + [1850, 1850], self.count)
        self.kd = np.tile(kd + [19, 19], self.count)
        self.limit = np.tile(
            ([75, 75, 55] if self.width == 5 else [34, 40, 22, 12, 9]) + [15, 15], self.count
        )
        self.reset()

    def reset(self):
        mujoco.mj_resetData(self.mj, self.data)
        self.a, self.b, self.control = self.model.state(), self.model.state(), self.model.control()
        self.a.joint_q.assign(self.model.joint_q)
        self.a.joint_qd.assign(self.model.joint_qd)
        newton.eval_fk(self.model, self.a.joint_q, self.a.joint_qd, self.a)
        self.u = self.control.joint_f.numpy()[: self.n]
        # Keep zero-copy CPU views. Rebuilding them inside a 500 Hz loop
        # repeatedly constructs Python and Warp array wrappers.
        self.views = [
            (a.joint_q.numpy(), a.joint_qd.numpy(), a.body_q.numpy(), a.body_qd.numpy())
            for a in (self.a, self.b)
        ]
        self.ticks = 0
        self.last = self.q0.copy()

    def step(self, targets: tuple[Target, ...]):
        if len(targets) != self.count:
            raise ValueError("unexpected arm count")
        goal = np.array([q for i, t in enumerate(targets) for q in ik(self.pack, i, t)])
        q, v, _, _ = self.views[self.ticks % 2]
        q, v = q[: self.n], v[: self.n]
        rate = np.clip((goal - self.last) / DT, -2, 2)
        rate[self.width - 2 :: self.width] = 0
        rate[self.width - 1 :: self.width] = 0
        self.last = goal
        # Bias is the previous solver evaluation in this verified scalar joint order.
        torque = self.kp * (goal - q) + self.kd * (rate - v) + self.data.qfrc_bias[: self.n]
        if not np.all(np.isfinite(torque)):
            raise RuntimeError("non-finite torque")
        self.u[:] = np.clip(torque, -self.limit, self.limit)
        self.a.clear_forces()
        self.solver.step(self.a, self.b, self.control, None, DT)
        self.a, self.b = self.b, self.a
        self.ticks += 1

    def contact_forces(self):
        pairs = []
        for k, contact in enumerate(self.data.contact):
            if contact.efc_address < 0:
                continue
            s1, s2 = [int(self.shapes[g]) for g in contact.geom]
            mujoco.mj_contactForce(self.mj, self.data, k, self.force)
            pairs.append((s1, s2, float(self.force[0])))
        return pairs

    def read(self):
        normals = [[0.0, 0.0] for _ in range(self.count)]
        grounded = False
        for a, b, f in self.contact_forces():
            if f <= 0 or self.object_shape not in (a, b):
                continue
            other = b if a == self.object_shape else a
            if other == self.table:
                grounded = True
            if other in self.fingers:
                arm, j = self.fingers[other]
                normals[arm][j] += f
        q, _, b, bv = self.views[self.ticks % 2]
        return Snapshot(
            self.ticks,
            tuple(tuple(map(float, q[i : i + self.width])) for i in range(0, self.n, self.width)),
            tuple(tuple(v) for v in normals),
            tuple(map(float, b[self.cube])),
            tuple(map(float, bv[self.cube, :3])),
            grounded,
        )

    def diagnostics(self):
        return dict(
            joint_effort_SI=self.u.tolist(),
            joint_q=self.a.joint_q.numpy().tolist(),
            joint_qd=self.a.joint_qd.numpy().tolist(),
            body_q=self.a.body_q.numpy().tolist(),
            body_qd=self.a.body_qd.numpy().tolist(),
            contacts=self.contact_forces(),
        )
