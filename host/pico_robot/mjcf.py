"""Build each fixed-base serial chain in the source joint order.

The two opposing contact pads represent inward travel in the grasp frame.
The visual hand linkage, mobile base and non-arm joints do not add dynamic DOFs.
"""

import xml.etree.ElementTree as ET


def vec(*values):
    return " ".join(map(str, values))


def frame(values):
    x, y, z, qx, qy, qz, qw = values
    return {"pos": vec(x, y, z), "quat": vec(qw, qx, qy, qz)}


def _robot(pack):
    root = ET.Element("mujoco", model=pack["id"])
    ET.SubElement(root, "compiler", angle="radian")
    world = ET.SubElement(root, "worldbody")
    for i, chain in enumerate(pack["chains"]):
        prefix = f"arm{i}_"
        parent = world
        for j, a in enumerate(chain["joints"]):
            parent = ET.SubElement(parent, "body", name=prefix + str(j), **frame(a["frame"]))
            ET.SubElement(
                parent,
                "joint",
                name=a["name"],
                type=a.get("type", "hinge"),
                axis=vec(*a["axis"]),
                limited="true",
                range=vec(*a["limits"]),
                armature=".065",
                damping=".02",
            )
            ET.SubElement(
                parent,
                "inertial",
                pos=vec(*a["com"]),
                mass=str(a["mass"]),
                fullinertia=vec(*a["inertia"]),
            )
            # Conservative link colliders. The detailed render meshes stay on the headset.
            if j + 1 < len(chain["joints"]):
                next_origin = chain["joints"][j + 1]["frame"][:3]
                if sum(v * v for v in next_origin) > 0.005:
                    ET.SubElement(
                        parent,
                        "geom",
                        type="capsule",
                        size=".022",
                        fromto=vec(0, 0, 0, *next_origin),
                        mass="0",
                    )
        tip = ET.SubElement(parent, "body", name=prefix + "tool", **frame(chain["tcp"]))
        ET.SubElement(tip, "geom", type="box", pos="0 0 .064", size=".048 .014 .009", mass=".16")
        for j, side in enumerate((-1, 1)):
            pad = ET.SubElement(
                tip, "body", name=prefix + "finger" + str(j), pos=vec(0.046 * side, 0, 0)
            )
            ET.SubElement(
                pad,
                "joint",
                name=prefix + "slide" + str(j),
                type="slide",
                axis=vec(-side, 0, 0),
                range="0 .038",
                limited="true",
                armature=".02",
                damping=".01",
            )
            ET.SubElement(
                pad,
                "geom",
                type="box",
                size=".006 .012 .015",
                mass=".05",
                friction="1.15 .006 .0001",
            )
    for collider in world.iter("geom"):
        collider.set("contype", "2")
        collider.set("conaffinity", "1")
    return root


def robot_xml(pack):
    return ET.tostring(_robot(pack), encoding="unicode")


def inertia_weight(c):
    import math

    a, b, h = c["size"]
    shape = c.get("shape", "box")
    return (
        a
        * b
        * h
        * {
            "box": 1.0,
            "cylinder": math.pi / 4,
            "sphere": math.pi / 6,
            "capsule": math.pi / 4 * (1 - a / (3 * h)),
        }[shape]
    )


def _geom(parent, name, c, mass=0.0, mu=0.81):
    import math

    a, b, h = (x * 0.5 for x in c["size"])
    kind = c.get("shape", "box")
    yaw = c.get("yaw", 0.0)
    ax, ay, az = c.get("pitch", 0.0) * 0.5, c.get("roll", 0.0) * 0.5, yaw * 0.5
    sx, sy, sz = map(math.sin, (ax, ay, az))
    cx, cy, cz = map(math.cos, (ax, ay, az))
    quat = vec(
        cx * cy * cz + sx * sy * sz,
        sx * cy * cz - cx * sy * sz,
        cx * sy * cz + sx * cy * sz,
        cx * cy * sz - sx * sy * cz,
    )
    g = ET.SubElement(
        parent,
        "geom",
        name=name,
        type=kind,
        size={
            "box": vec(a, b, h),
            "cylinder": vec(a, h),
            "sphere": vec(a),
            "capsule": vec(a, h - a),
        }[kind],
        pos=vec(*c.get("center", (0, 0, 0))),
        quat=quat,
        friction=vec(mu, 0.004, 0.0001),
        contype="1",
        conaffinity="3",
    )
    if mass:
        g.set("mass", str(mass))


def _add_scene(world, scene, pack):
    # Static furniture does not consume any independent degrees of freedom.
    for i, c in enumerate(scene["static"]):
        _geom(world, f"static_{i}", c)
    # Optional pedestal at the universal mounting point.
    for i, c in enumerate(pack.get("mount", [])):
        _geom(world, f"mount_{i}", c)
    for o in scene["instances"]:
        name = "obj_" + o["id"]
        body = ET.SubElement(world, "body", name=name, **frame(o["position"] + o["rotation"]))
        motion = o["motion"]
        if motion == "free":
            ET.SubElement(body, "freejoint", name="dof_" + o["id"])
        elif motion != "fixed":
            args = {
                "name": "dof_" + o["id"],
                "type": motion,
                "pos": vec(*o.get("pivot", [0, 0, 0])),
                "damping": str(o.get("damping", 0)),
                "stiffness": str(o.get("stiffness", 0)),
                "limited": "true",
                "armature": str(0.001 if motion == "hinge" else 0.0001),
            }
            if motion == "ball":
                args["range"] = vec(0, o["limits"][1])
            else:
                args.update(axis=vec(*o["axis"]), range=vec(*o["limits"]))
            ET.SubElement(body, "joint", **args)
        parts = ([o] if not o.get("compound") else []) + o.get("parts", [])
        # 'yaw' is in the body's parent frame. Compound sub-shapes can have a local yaw.
        share = o["mass"] / sum(inertia_weight(c) for c in parts)
        for j, c in enumerate(parts):
            local = {**o, "yaw": 0} if c is o else c
            _geom(body, name + "_" + str(j), local, inertia_weight(c) * share, o["friction"])


def scene_xml(scene, pack):
    root = ET.Element("mujoco", model="world_" + scene["id"])
    ET.SubElement(root, "compiler", angle="radian")
    _add_scene(ET.SubElement(root, "worldbody"), scene, pack)
    return ET.tostring(root, encoding="unicode")


def local_xml(pack, scene):
    """Single standalone model. Built from the same inputs as the Newton importer."""
    root = _robot(pack)
    world = root.find("worldbody")
    ET.SubElement(
        root,
        "option",
        timestep=".002",
        gravity=vec(*scene["gravity"]),
        cone="elliptic",
        impratio="12",
        iterations="32",
        tolerance="1e-10",
        integrator="implicitfast",
    )
    _add_scene(world, scene, pack)
    binding = f"<!-- PR3 {pack['fingerprint']} {scene['fingerprint']} -->\n"
    return binding + ET.tostring(root, encoding="unicode")
