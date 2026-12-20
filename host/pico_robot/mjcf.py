"""Original bench mechanisms. Joint order is explicit and shared with the viewer."""

import xml.etree.ElementTree as ET


def vec(*values):
    return " ".join(map(str, values))


def robot_xml(pack):
    root = ET.Element("mujoco", model=pack["id"])
    ET.SubElement(root, "compiler", angle="radian")
    world = ET.SubElement(root, "worldbody")
    for i, base in enumerate(pack["shoulders_m"]):
        prefix = f"arm{i}_"
        parent = world
        depth = pack["tool_offset_m"]

        def joint(name, pos, axis, pivot="hinge", inertia=0.03):
            nonlocal parent
            parent = ET.SubElement(parent, "body", name=prefix + name, pos=vec(*pos))
            ET.SubElement(
                parent,
                "joint",
                name=prefix + name + "_axis",
                type=pivot,
                axis=vec(*axis),
                armature=str(inertia),
                damping=".01",
            )

        def box(pos, size, mass):
            ET.SubElement(
                parent, "geom", type="box", pos=vec(*pos), size=vec(*size), mass=str(mass)
            )

        X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
        zero = (0, 0, 0)
        if pack["architecture"] == "cartesian":
            for k, axis in enumerate((X, Y, Z)):
                joint("xyz"[k], (0, 0, depth) if k == 0 else zero, axis, "slide", 0.06)
                box((0, 0, 0.45 + 0.04 * k), (0.012, 0.014, 0.013), 0.16)
        else:
            a, b = pack["links_m"]
            joint("base", base, Z)
            box((0, 0, -0.06), (0.032, 0.032, 0.033), 0.3)
            joint("shoulder", zero, X)
            box((0, -a / 2, 0), (0.023, a / 2 - 0.012, 0.024), 0.42)
            joint("elbow", (0, -a, 0), X)
            box((0, -b / 2, 0), (0.021, b / 2 - 0.014, 0.021), 0.30)
            joint("wrist", (0, -b, 0), X)
            box(zero, (0.021, 0.016, 0.014), 0.09)
            joint("flange", zero, Z)
        box((0, 0, -depth + 0.064), (0.058, 0.018, 0.01), 0.18)
        flange = parent
        for j, direction in enumerate((-1, 1)):
            parent = flange
            joint(
                "finger" + str(j), (0.05 * direction, 0, -depth), (-direction, 0, 0), "slide", 0.02
            )
            ET.SubElement(
                parent,
                "geom",
                type="box",
                size=".006 .019 .021",
                mass=".05",
                friction="1.15 .006 .0001",
            )
    return ET.tostring(root, encoding="unicode")
