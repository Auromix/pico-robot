"""Extract a kinematic tree and source inertias without evaluating ROS or MJCF code."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from defusedxml import ElementTree as ET
from scipy.spatial.transform import Rotation


def numbers(s):
    return np.array([float(v) for v in s.split()], float)


def pose(p=(0, 0, 0), r=None):
    t = np.eye(4)
    t[:3, 3] = p
    if r is not None:
        t[:3, :3] = r
    return t


def vector(t):
    q = Rotation.from_matrix(t[:3, :3]).as_quat(canonical=True)
    return [float(x) for x in (*t[:3, 3], *q)]


def rot(v):
    return Rotation.from_rotvec(v).as_matrix()


def origin(el):
    if el is None:
        return np.eye(4)
    return pose(
        numbers(el.get("xyz", "0 0 0")),
        Rotation.from_euler("xyz", numbers(el.get("rpy", "0 0 0"))).as_matrix(),
    )


def mjcf_frame(el):
    w, x, y, z = numbers(el.get("quat", "1 0 0 0"))
    return pose(numbers(el.get("pos", "0 0 0")), Rotation.from_quat([x, y, z, w]).as_matrix())


def matrix(six):
    a, b, c, d, e, f = six
    return np.array([[a, d, e], [d, b, f], [e, f, c]])


@dataclass
class Link:
    name: str
    parent: str
    joint: str
    frame: np.ndarray
    kind: str = "fixed"
    axis: np.ndarray = field(default_factory=lambda: np.array([0.0, 0.0, 1.0]))
    bounds: tuple[float, float] = (0.0, 0.0)
    velocity: float = 0
    effort: float = 0
    sources: list = field(default_factory=list)
    mimic: tuple = ()
    mass: float = 0
    com: np.ndarray = field(default_factory=lambda: np.zeros(3))
    inertia: np.ndarray = field(default_factory=lambda: np.zeros((3, 3)))

    def relative(self, value=0.0):
        if self.kind == "fixed":
            return self.frame
        return self.frame @ (
            pose(self.axis * value) if self.kind == "prismatic" else pose(r=rot(self.axis * value))
        )


def local_asset(root, name):
    f = (root / name).resolve()
    if not f.is_relative_to(root.resolve()) or f.suffix.lower() not in {".obj", ".glb", ".stl"}:
        raise ValueError(f"Not a local mesh: {name}")
    return f


def read_urdf(root, path):
    doc = ET.parse(root / path).getroot()
    colors = {
        el.get("name"): numbers(el.find("color").get("rgba"))[:3]
        for el in doc.findall("material")
        if el.find("color") is not None
    }
    joints = {x.find("child").get("link"): x for x in doc.findall("joint")}
    links = {}
    for node in doc.findall("link"):
        name = node.get("name")
        if name in links:
            raise ValueError("Duplicate link")
        j = joints.get(name)
        link = Link(name, "", "", np.eye(4))
        links[name] = link
        if j is not None:
            link.parent = j.find("parent").get("link")
            link.joint = j.get("name")
            link.kind = j.get("type")
            if link.kind not in ("fixed", "continuous", "revolute", "prismatic"):
                raise ValueError(link.kind)
            link.frame = origin(j.find("origin"))
            if j.find("axis") is not None and link.kind != "fixed":
                link.axis = numbers(j.find("axis").get("xyz"))
                if link.kind != "fixed":
                    if np.linalg.norm(link.axis) < 1e-8:
                        raise ValueError("Degenerate axis")
                    link.axis /= np.linalg.norm(link.axis)
            if (limit := j.find("limit")) is not None:
                link.bounds = tuple(float(limit.get(x, "0")) for x in ("lower", "upper"))
                link.effort = float(limit.get("effort", 0))
                link.velocity = float(limit.get("velocity", 0))
            if (mimic := j.find("mimic")) is not None:
                link.mimic = (
                    mimic.get("joint"),
                    float(mimic.get("multiplier", 1)),
                    float(mimic.get("offset", 0)),
                )
        for element in node.findall("visual"):
            mesh = element.find("geometry/mesh")
            if mesh is None:
                raise ValueError("Only mesh visuals are supported")
            frame = origin(element.find("origin"))
            frame[:3, :3] @= np.diag(numbers(mesh.get("scale", "1 1 1")))
            mat = element.find("material")
            color = colors.get(mat.get("name")) if mat is not None else None
            if mat is not None and mat.find("color") is not None:
                color = numbers(mat.find("color").get("rgba"))[:3]
            link.sources.append((local_asset(root, mesh.get("filename")), frame, color))
        if (i := node.find("inertial")) is not None:
            link.mass = float(i.find("mass").get("value"))
            frame = origin(i.find("origin"))
            link.com = frame[:3, 3]
            tensor = matrix(
                [
                    float(i.find("inertia").get("i" + a))
                    for a in ("xx", "yy", "zz", "xy", "xz", "yz")
                ]
            )
            link.inertia = frame[:3, :3] @ tensor @ frame[:3, :3].T
    remaining = dict(links)
    ordered = {}
    while remaining:
        done = []
        for name, l in remaining.items():
            if l.parent and l.parent not in ordered:
                continue
            ordered[name] = l
            done.append(name)
        if not done:
            raise ValueError("Unresolved URDF link or cycle")
        for name in done:
            del remaining[name]
    if sum(not l.parent for l in ordered.values()) != 1:
        raise ValueError("Ambiguous URDF root")
    return ordered


def read_panda(root):
    doc = ET.parse(root / "panda.xml").getroot()
    colors = {el.get("name"): numbers(el.get("rgba"))[:3] for el in doc.findall("asset/material")}
    paths = {
        el.get("name", Path(el.get("file")).stem): local_asset(root / "assets", el.get("file"))
        for el in doc.findall("asset/mesh")
    }
    links = {}

    def body(el, parent):
        name = el.get("name")
        link = Link(name, parent, "", mjcf_frame(el))
        links[name] = link
        if (j := el.find("joint")) is not None:
            link.joint = j.get("name")
            finger = j.get("class") == "finger"
            link.kind = "prismatic" if finger else "revolute"
            link.axis = numbers("0 1 0" if finger else "0 0 1")
            link.bounds = tuple(numbers(j.get("range", "0 .04" if finger else "-2.8973 2.8973")))
            link.velocity = 0.2 if finger else (2.175 if int(link.joint[-1]) < 5 else 2.61)
            link.effort = 20 if finger else (87 if int(link.joint[-1]) < 5 else 12)
        i = el.find("inertial")
        if i is not None:
            link.mass = float(i.get("mass"))
            frame = mjcf_frame(i)
            link.com = frame[:3, 3]
            if i.get("fullinertia"):
                link.inertia = matrix(numbers(i.get("fullinertia")))
            else:
                link.inertia = (
                    frame[:3, :3] @ np.diag(numbers(i.get("diaginertia"))) @ frame[:3, :3].T
                )
        for part in el.findall("geom"):
            if part.get("class") == "visual":
                link.sources.append(
                    (paths[part.get("mesh")], mjcf_frame(part), colors[part.get("material")])
                )
        for other in el.findall("body"):
            body(other, name)

    body(doc.find("worldbody/body"), "")
    return links


def load(root, key):
    root = Path(root)
    if key == "galbot_g1":
        return read_urdf(root / "gal", "urdf/galbot_one_golf.urdf")
    if key == "unitree_g1":
        return read_urdf(
            root / "unitree/robots/g1_description", "g1_29dof_mode_15_with_dex1_1.urdf"
        )
    if key == "franka":
        return read_panda(root / "models/franka_emika_panda")
    raise ValueError("No importer for this source")


def transforms(links, values=None, base=None):
    values = {} if values is None else values
    out = {"": np.eye(4) if base is None else base}
    for name, l in links.items():
        v = values.get(l.joint, 0)
        if l.mimic:
            source, scale, bias = l.mimic
            v = values.get(source, 0) * scale + bias
        out[name] = out[l.parent] @ l.relative(v)
    return out
