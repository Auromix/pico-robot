"""Analytic soft goods with true seams. The same meshes are used for mobile and Cycles."""

import math
from math import cos, exp, pi, sin, sqrt

import numpy as np
from mathutils import Euler, Vector
from palette import TEXTURES, texture


class Cloth:
    def __init__(self, form):
        self.form = form
        self.size = form["size"]
        self.shade = form["material"]
        self.detail = form["data"][0] if form["data"] else 0
        self.matrix = np.array(Euler(form["rotation"]).to_matrix())
        self.origin = np.array(form["center"])
        self.faces = []
        self.points = []
        self.tex = []
        self.scale = TEXTURES.get(texture(self.shade), (1.0,))[0]

    def rect(self, nu, nv, vertex, reverse=False, sewn=False):
        start = len(self.points)
        for i in range(nu + 1):
            for j in range(nv + 1):
                p, uv = vertex(i / nu, j / nv)
                self.points.append(p)
                self.tex.append(uv)
                if i * j:
                    c = start + i * (nv + 1) + j
                    a, b, d = c - nv - 2, c - 1, c - nv - 1
                    # The two skins touch along the perimeter. At the two
                    # off-diagonal corners the usual split would make a
                    # triangle with all three vertices on that shared edge.
                    # Route the diagonal from the corner into the cloth.
                    if sewn and ((i == 1 and j == nv) or (i == nu and j == 1)):
                        self.faces.extend(
                            [(a, d, b), (b, d, c)] if reverse else [(a, b, d), (b, c, d)]
                        )
                    else:
                        self.faces.extend(
                            [(a, c, b), (a, d, c)] if reverse else [(a, b, c), (a, c, d)]
                        )

    def tube(self, path, r, sides=5, closed=True):
        pts = [Vector(point) for point in path]
        total = len(pts)
        axis = (pts[1] - pts[0]).normalized()
        basis = Vector((0, 0, 1)) if abs(axis.z) < 0.86 else Vector((0, 1, 0))
        pairs = []
        arc = [0.0]
        for i, p in enumerate(pts):
            last = pts[(i - 1) % total] if i > 0 or closed else pts[0]
            after = pts[(i + 1) % total] if i < total - 1 or closed else pts[-1]
            tangent = (after - last).normalized()
            if i:
                arc.append(arc[-1] + (p - last).length)
            across = basis.cross(tangent).normalized()
            basis = tangent.cross(across).normalized()
            pairs.append((across, basis))
        count = total if closed else total - 1
        if closed:
            arc.append(arc[-1] + (pts[0] - pts[-1]).length)

        def point(u, v):
            i = round(u * count) % total
            a, b = pairs[i]
            return tuple(pts[i] + a * (r * cos(v * 2 * pi)) + b * (r * sin(v * 2 * pi))), (
                arc[round(u * count)],
                r * 2 * pi * v,
            )

        self.rect(count, sides, point, True)

    def finish(self):
        p = np.asarray(self.points, dtype=np.float64)
        normal = np.zeros_like(p)
        tex = np.asarray(self.tex) / self.scale
        tri = np.asarray(self.faces, dtype=np.int32)
        points, rev = np.unique(np.round(p, 6), axis=0, return_inverse=True)
        rev = rev.reshape(-1)
        q = p[tri]
        area = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        keep = np.linalg.norm(area, axis=1) > 1e-11
        tri = tri[keep]
        area = area[keep]
        acc = np.zeros_like(points)
        # Angular weights keep the surface normal continuous across a change
        # of sampling density between the cushion wall, curved edge and cap.
        smooth = self.shade.removesuffix("_welt") in (
            "boucle",
            "twine",
            "leather",
        ) or self.form["kind"] in ("pillow", "duvet", "runner", "selvage", "case")
        if smooth:
            q = q[keep]
            length = np.linalg.norm(area, axis=1)
        for j in range(3):
            if smooth:
                a = q[:, (j + 1) % 3] - q[:, j]
                b = q[:, (j + 2) % 3] - q[:, j]
                angle = np.arctan2(length, np.sum(a * b, axis=1))
                normal_part = area * (angle / length)[:, None]
            else:
                normal_part = area
            np.add.at(acc, rev[tri[:, j]], normal_part)
        normal = acc[rev]
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1.0e-13)
        loose = np.linalg.norm(normal, axis=1) < 0.1
        if loose.any():
            normal[loose] = [0.0, 0.0, 1.0]
        p = np.einsum("ij,kj->ik", p, self.matrix) + self.origin
        normal = np.einsum("ij,kj->ik", normal, self.matrix)
        verts = np.concatenate([p, normal, tex], axis=-1)
        return verts[tri]

    def seat(self, piping):
        sx, sy, sz = (v / 2 for v in self.size)
        radius = min(self.form["edge"], sx * 0.94, sy * 0.94, sz * 0.94)
        phase = self.detail * 7.75

        from upholstery import sectional, shape

        warp = shape(self.size, self.detail, self.shade)
        if self.shade.removesuffix("_welt") in ("boucle", "twine", "leather"):
            sectional(self, warp, piping)
            return
        if piping:
            path = []
            # Round welt sits on a line of constant radius along the outer corners.
            q = 0.59
            rad = radius * sqrt(1 - q * q) + 0.0004
            height = sz - radius + q * radius
            for i in range(4):
                a = sx - radius if i in (0, 3) else -sx + radius
                b = sy - radius if i < 2 else -sy + radius
                for j in range(5):
                    theta = (i + j / 4) * pi / 2
                    path.append(warp((a + rad * cos(theta), b + rad * sin(theta), height)))
                for j in range(1, 7):
                    u = j / 7
                    path.append(
                        warp(
                            (a * (1 - 2 * u), b + math.copysign(rad, b), height)
                            if i % 2 == 0
                            else (a + math.copysign(rad, a), b * (1 - 2 * u), height)
                        )
                    )
            self.tube(path, 0.00245, 5)
            return
        radii = (sx, sy, sz)
        res = (14 if sx > 0.32 else 10, 16 if sy > 0.62 else 11, 6)
        for k in range(3):
            a = (k + 1) % 3
            b = (k + 2) % 3
            for sign in (-1, 1):

                def vertex(s, t, k=k, a=a, b=b, sign=sign):
                    src = [0, 0, 0]
                    src[k] = radii[k] * sign
                    src[a] = -cos(s * pi) * radii[a]
                    src[b] = -cos(t * pi) * radii[b]
                    near = [min(r - radius, max(-r + radius, p)) for p, r in zip(src, radii)]
                    offset = [p - o for p, o in zip(src, near)]
                    l = math.hypot(*offset)
                    point = [n + q * radius / l for n, q in zip(near, offset)]
                    return warp(point), (src[a] + 0.19 * phase, src[b])

                self.rect(res[a], res[b], vertex, sign < 0)

    def pillow(self, piping):
        sx, depth, sz = (v * 0.5 for v in self.size)
        phase = self.detail * 6.3791

        def vertex(s, t, side):
            u = -cos(pi * s)
            v = -cos(pi * t)
            a = 1 - u * u
            b = 1 - v * v
            # A sewn square pulled into a convex envelope, with unequal corner tension.
            x = u * sx * (1 - 0.082 * b + 0.027 * v * sin(phase)) + 0.012 * (1 + v) * sin(phase)
            z = v * sz * (1 - 0.084 * a + 0.032 * u * cos(phase))
            z -= 0.033 * max(v, 0.0) ** 4 * exp(-21 * (u + 0.23 * cos(phase)) ** 2)
            z += 0.013 * min(v, 0.0) ** 4 * abs(u)
            bulk = (max(0, a * b)) ** 0.4
            depression = exp(-8 * ((u + 0.16 * sin(phase)) ** 2 + (v - 0.27) ** 2))
            y = depth * bulk * (1.08 - 0.149 * depression + 0.058 * u) * side
            y -= (
                side
                * bulk
                * (
                    0.012
                    * exp(-((u + 0.51 * v + 0.2 * cos(phase)) ** 2 * 50 + (v + 0.53) ** 2 * 5))
                    + 0.0063 * sin(13 * v + 6 * u + phase) * v**4
                )
            )
            z -= 0.008 * (1 - u * u) * abs(v) ** 3 * cos(12 * u + phase)
            y += 0.014 * cos(phase + u * 2.1 + v * 2.4) + 0.008 * u * v
            # Crease fans converge at the corner seams.
            for j in range(5):
                start = -0.735 + j * 0.359 + 0.09 * sin(j * 2 + phase)
                slope = 0.17 + 0.47 * cos(phase + 2.73 * j)
                seam = u - start + slope * (1 - abs(v))
                seam2 = v - start + 0.3 * cos(phase + j) * (1 - abs(u))
                y -= (
                    side
                    * bulk
                    * (
                        0.047 * exp(-seam * seam * 391 - 6 * b)
                        + 0.033 * exp(-seam2 * seam2 * 437 - 7 * a)
                    )
                )
            y += (
                0.0026 * sin(28 * v + phase) * abs(u) ** 5
                + 0.0016 * cos(19 * u - 4 * v) * abs(v) ** 4
            )
            return (x, y, z), (u * sx, v * sz)

        n = 32 if self.shade in ("check", "rust", "slate", "olive") else 22
        if piping:
            path = [vertex(i / n, 0, 0)[0] for i in range(n)]
            path += [vertex(1, i / n, 0)[0] for i in range(n)]
            path += [vertex(1 - i / n, 1, 0)[0] for i in range(n)]
            path += [vertex(0, 1 - i / n, 0)[0] for i in range(n)]
            self.tube(path, 0.00196, 4)
            return
        for side in (-1, 1):
            self.rect(n, n, lambda s, t, side=side: vertex(s, t, side), side > 0, sewn=True)

    def pleats(self):
        w, b, h = self.size
        phase = self.detail

        def vertex(s, t):
            a = 2 * pi * (s * 5.4 + phase + t * 0.082 * sin(5 * s + phase))
            x = w * (s - 0.5) * (1 + 0.114 * (1 - t) ** 2) + 0.008 * sin(t * 6.2 + s * 9)
            y = (b * 0.42) * sin(a) + 0.012 * sin(a * 2 + 0.8) + 0.013 * cos(4 * s + 6 * t)
            z = h * (t - 0.5) + 0.01 * math.cos(a) * (1 - t) ** 2
            return (x, y, z), (s * w * 2.21, t * h)

        self.sheet(36, 6, vertex, 0.004, (0, 1, 0))

    def sheet(self, n, m, vertex, thickness, along, reverse=False):
        def back(s, t):
            p, uv = vertex(s, t)
            return tuple(p[i] + along[i] * thickness for i in range(3)), uv

        self.skin(n, m, vertex, back, reverse)

    def skin(self, n, m, vertex, back, reverse=False):
        # Two distinct sides avoid double light-map occupancy in thin cloth.
        self.rect(n, m, vertex, reverse)
        self.rect(n, m, back, not reverse)
        # Carry the face grain over the cut edge. The UV of a back
        # corner coincides with its front twin on an unfolded sheet.
        # Reusing that pair on the wall would collapse an entire triangle.
        for corner, sign in [(0, not reverse), (1, reverse)]:
            for axis, steps in enumerate((n, m)):
                path = [
                    (i / steps, corner) if not axis else (corner, i / steps)
                    for i in range(steps + 1)
                ]
                front = [vertex(*p) for p in path]
                lower = [back(*p)[0] for p in path]
                edge = []
                for i, ((pt, uv), other) in enumerate(zip(front, lower, strict=True)):
                    a = front[max(i - 1, 0)][1]
                    b = front[min(i + 1, steps)][1]
                    x, y = b[0] - a[0], b[1] - a[1]
                    width = math.dist(pt, other) / math.hypot(x, y)
                    if corner != axis:
                        width = -width
                    out = (uv[0] + y * width, uv[1] - x * width)
                    edge.append(((pt, uv), (other, out)))
                self.rect(
                    steps,
                    1,
                    lambda i, j, e=edge, n=steps: e[round(i * n)][int(j)],
                    sign if not axis else not sign,
                )

    def blanket(self, border=False, tassels=False):
        from upholstery import shape

        width, length, _ = self.size
        across, along = 56, 47
        phase, centre, size, radius = self.form["data"]
        offset_x, offset_y, offset_z = (a - b for a, b in zip(centre, self.origin))
        warp = shape(size, phase, "boucle")
        corner = size[1] * 0.5 - radius - offset_y

        def vertex(s, t, thickness=0.007):
            u = s * 2 - 1
            # Pull one corner towards the reader. Do not let the edge lose contact
            # with the rail where longer falls develop diagonal wrinkles.
            fan = 0.039 * sin(2.81 * t + 0.14) - 0.029 * t
            x = width * (s - 0.5) * (1 - 0.075 * t + 0.072 * sin(4 * t + 1)) + fan
            x += 0.064 * (1 - t) ** 2 * sin(3.9 * t + 0.47) + 0.009 * sin(5 * s + t * 6)
            ext = 0.068 * u + 0.019 * sin(6 * u - 0.6) + 0.012 * cos(14 * s)
            y0 = 0.047 * u + 0.026 * sin(8 * s) + 0.031 * sin(3 * s + 0.49)
            v = t * (length + ext) - y0 * (1 - t) ** 2
            angle = min(max((v - corner) / radius, 0), pi / 2)
            drop = max(v - corner - radius * pi / 2, 0)
            # Sample the same crown, edge roll and compression as the foam.
            # Only the free end below the tangent point hangs vertically.
            y = -min(v, corner) - radius * sin(angle)
            z = size[2] * 0.5 - radius * (1 - cos(angle))
            dx, dy, dz = warp((x - offset_x, y - offset_y, z))
            # Three pressure ridges gather, diverge, then hang under gravity.
            a = s - 0.182 - 0.103 * t - 0.067 * sin(t * 5 - 0.43)
            b = s - 0.552 + 0.094 * cos(6 * t + 0.59)
            c = s - 0.881 + 0.16 * t + 0.046 * sin(6 * t)
            folds = (
                0.047 * exp(-a * a * 109) * (0.67 + 0.34 * sin(t * 7 + 0.26))
                + 0.028 * exp(-b * b * 143) * (0.86 + 0.18 * cos(5 * t))
                + 0.036 * exp(-c * c * 235) * (1.0 - 0.67 * t)
            )
            crease = 0.006 * cos(43 * s + 2.8 * sin(5 * t + 3 * s)) + 0.003 * sin(25 * s - 12 * t)
            folds += crease + 0.022 * exp(-((t + 0.68 * s - 0.5) ** 2 * 111))
            folds += 0.0036 * sin(25 * t + 3 * u) - 0.006
            lift = 0.5 * (folds + sqrt(folds**2 + 0.000003))
            # Use a smooth contact band over the welt. A constant vertical
            # offset would collapse the two faces as the fabric turns down.
            # Reserve bend allowance before the tangent point. The straight
            # chord between sampled rows must clear the rounded corner too.
            lift += 0.0021 * exp(-(((v - corner - 0.012) / 0.041) ** 2))
            lift += 0.00055 + 0.0074 * sin(angle) ** 2 + thickness
            x = dx + offset_x
            y = dy + offset_y - sin(angle) * lift - drop * (0.072 + 0.018 * sin(7 * u))
            z = dz + offset_z - drop + cos(angle) * lift
            return (x, y, z), (s * width, v)

        if self.form["kind"] == "selvedge_stripe":
            for knot, span in [(42, 0.44), (43, 0.25), (45, 0.154)]:

                def stripe(s, t, knot=knot, span=span):
                    (x, y, z), uv = vertex(s, knot / along)
                    (a, b, c), end = vertex(s, (knot + 1) / along)
                    k = t * span
                    return (
                        x + k * (a - x),
                        y + k * (b - y) - 0.00136,
                        z + k * (c - z),
                    ), (uv[0], uv[1] + k * (end[1] - uv[1]))

                self.rect(across, 1, stripe, True)
            return
        if border:
            for side in [0, 1]:
                self.tube(
                    [vertex(side, j / along)[0] for j in range(along + 1)],
                    0.0032,
                    5,
                    False,
                )
            return
        if tassels:
            for j in range(61):
                x, y, z = vertex((j + 0.5) / 61, 1)[0]
                lean = 0.012 * sin(0.77 * j) - 0.004
                self.tube(
                    [
                        (x, y, z),
                        (x + 0.003 * sin(j), y - 0.002, z - 0.009),
                        (x + 0.57 * lean, y - 0.008, z - 0.031),
                        (
                            x + lean + 0.002 * cos(4 * j),
                            y - 0.011 - 0.009 * sin(7 * j),
                            z - 0.056 - 0.007 * sin(j),
                        ),
                    ],
                    0.00245,
                    4,
                    False,
                )
            return
        self.skin(across, along, vertex, lambda s, t: vertex(s, t, 0), True)

    def leaf(self):
        length, width, rise = self.size
        slender = self.form["kind"] == "olive_leaf"
        phase = self.detail

        def vertex(s, t):
            q = 2 * s - 1
            width_at = 0.018 + 0.98 * max(0, sin(t * pi)) ** (0.8 if slender else 0.656)
            width_at *= 0.992 + 0.042 * sin(18 * t + phase)
            x = length * t
            y = width * q * width_at * 0.5 + 0.055 * length * sin(3 * t + phase) * t
            z = (
                rise * (sin(2.51 * t) - 0.64 * t)
                + 0.18 * width * abs(q) * width_at
                + 0.1 * width * q * t * sin(6 * t + phase)
                + 0.042 * width * sin(q * 6 + t * 8) * t
            )
            u = 0.228 + q * (0.014 + 0.124 * width_at)
            v = 0.611 + 0.362 * t
            return (x, y, z), (u, v)

        nx, ny = (2, 5) if slender else ((6, 11) if length > 0.399 else (4, 7))
        self.sheet(nx, ny, vertex, min(width * 0.014, 0.0013), (0, 0, -1), True)


def custom(part):
    form = Cloth(part)
    kind = part["kind"]
    import craft

    if kind in ("spout", "pour_band"):
        from ceramics import spout

        spout(form)
    elif kind in ("ray_florets", "disc_florets"):
        from botanical import bloom

        bloom(form)
    elif kind == "cut_stem":
        form.tube(part["data"][0], 0.00163, 6, False)
    elif kind == "flex":
        form.tube(part["data"][0], 0.004, 8, False)
    elif kind == "power_ring":

        def band(s, t):
            a = 0.5 + s * (2 * pi - 1)
            r = 0.00667 + 0.00144 * t
            return (r * sin(a), 0, r * cos(a)), (s, t)

        form.sheet(40, 1, band, 0.00012, (0, 1, 0))
    elif kind in ("stakes", "weavers", "strap"):
        from fittings import braid

        braid(form)
    elif kind in ("bend", "chair_seam"):
        craft.chair_back(form)
    elif kind in ("runner", "duvet", "selvage"):
        from bedlinen import sew

        sew(form)
    elif kind == "citrus":
        craft.mandarin(form)
    elif kind in ("seat", "welt"):
        form.seat(kind == "welt")
    elif kind in ("case", "casework"):
        from percale import sew

        sew(form)
    elif kind in ("pillow", "pillow_trim"):
        form.pillow(kind == "pillow_trim")
    elif kind == "pleats":
        form.pleats()
    elif kind in ("blanket", "fringe", "border", "selvedge_stripe"):
        form.blanket(kind == "border", kind == "fringe")
    elif kind in ("leaf", "olive_leaf"):
        form.leaf()
    elif kind == "kettle_handle":
        form.tube(
            [
                (
                    0.049 + 0.042 * sin(i / 32 * pi) ** 0.76,
                    0,
                    -0.009 + 0.031 * cos(i / 32 * pi),
                )
                for i in range(33)
            ],
            0.0069,
            16,
            False,
        )
    elif kind == "handle":
        form.tube(
            [
                (
                    0.0271 + 0.0224 * sin(i / 26 * pi) ** 0.86,
                    0,
                    0.0222 * cos(i / 26 * pi),
                )
                for i in range(27)
            ],
            0.00468,
            14,
            False,
        )
    else:
        raise KeyError(kind)
    return form.finish()
