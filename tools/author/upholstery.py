"""Sewn foam cushions with an edge in the cloth directly under the welt.

The top is a separate fabric panel with uninterrupted planar texture coordinates.
All adjacent rings share the exact vertices of their boundary. The cord rides
one particular ring, so its lightmap coordinates can follow that ring too.
"""

from math import copysign, cos, dist, exp, pi, radians, sin


def shape(size, detail, shade):
    """Local foam surface shared by the panel, its binding and any draped cloth."""
    sx, sy, sz = (v / 2 for v in size)
    phase = detail * 7.75

    def warp(p):
        x, y, z = p
        u = x / sx
        v = y / sy
        n = z / sz
        fall = max(0.0, (1 - u * u) * (1 - v * v))
        # Compression under the back, shallow foam crown, edge buckling.
        k = (
            1
            if shade
            in (
                "boucle",
                "boucle_welt",
                "twine",
                "twine_welt",
                "leather",
                "leather_welt",
                "piping",
                "leather_edge",
            )
            else 0.68
        )
        sag = 0.017 * exp(-((u - 0.134 * sin(phase)) ** 2 / 0.36 + (v - 0.12) ** 2 / 0.318))
        puff = 0.036 * fall**0.67 if fall else 0.0
        bends = sin(3.3 * u + phase + 1.57 * v) * 0.0036 + cos(4.3 * u - 6.7 * v + phase) * 0.0016
        if n > 0:
            z += k * n * (puff - sag + bends)
            z -= 0.0045 * exp(-((u + v * 0.063 + 0.42) ** 2 * 240)) * abs(v) ** 6
        else:
            z += 0.005 * n * fall
        for s in range(4):
            at = -0.76 + 0.51 * s + 0.087 * sin(s + phase)
            fold = u - at + 0.29 * (1 - abs(v)) * cos(s + phase) + 0.03 * n
            y += (
                v**5
                * (0.0037 * sin(8 * fold + phase) - 0.0071 * exp(-fold * fold * 1153))
                * max(0.0, 1 - n * n)
            )
        x += u**5 * (0.009 * (1 - n * n) + 0.0028 * cos(v * 11 + n + phase))
        y += v**5 * (0.011 * (1 - n * n) + 0.002 * cos(u * 6 + n + phase))
        if shade in ("boucle", "boucle_welt") and sy < sz:
            # A vertical back has a fuller face and shallow compression at the foot.
            y += v**3 * (1 - u * u) * max(0.0, 1 - n * n) * (0.024 + 0.005 * cos(5 * u + n + phase))
            y -= v**3 * 0.009 * exp(-46 * (n + 0.69 - 0.09 * sin(5 * u + phase)) ** 2)
        if shade.removesuffix("_welt") == "twine":
            # Firmer supporting foam. Keep the timber plinth reveal even.
            k = 0.64 if sx < sz else 0.21
            return tuple(start + (end - start) * k for start, end in zip(p, (x, y, z)))
        return (x, y, z)

    return warp


def sectional(mesh, deform, welt):
    x, y, z = [v * 0.5 for v in mesh.size]
    r = min(mesh.form["edge"], x * 0.94, y * 0.94, z * 0.94)
    a, b, c = x - r, y - r, z - r
    nx, ny = max(2, round(a * 35)), max(2, round(b * 34))
    nz = max(3, round(c * 24))
    segments = 7
    if mesh.shade.startswith("twine"):
        nx, ny = max(2, round(a * 12)), max(2, round(b * 12))
        segments = 5
    if mesh.shade.startswith("leather"):
        nx, ny = max(4, round(a * 35)), max(4, round(b * 35))
    # (Centre of the round corner, unit outward normal). Include the points
    # that meet the planar cap grid, including the centres of the long sides.
    path = []
    for i in range(4):
        cx = a if i in (0, 3) else -a
        cy = b if i in (0, 1) else -b
        for j in range(segments + 1):
            theta = (i + j / segments) * pi / 2
            path.append((cx, cy, round(cos(theta), 12), round(sin(theta), 12)))
        length = ny if i % 2 else nx
        for j in range(1, length):
            u = 1 - 2 * j / length
            if i % 2:
                path.append((cx, cy * u, copysign(1, cx), 0))
            else:
                path.append((cx * u, cy, 0, copysign(1, cy)))

    # Arc length along the cut edge prevents visible weave stretching on the sides.
    def profile(t):
        theta = radians(abs(t))
        return (r * cos(theta) if abs(t) < 90 else 0, copysign(c + r * sin(theta), t), t)

    turns = (0, 16, 36, 51, 65, 78, 90)
    rings = [profile(-t) for t in reversed(turns[1:])]
    rings += [(r, c * (2 * i / nz - 1), 0) for i in range(nz + 1)]
    rings += [profile(t) for t in turns[1:]]
    seam = next(i for i, p in enumerate(rings) if p[2] == 36)

    def coords(i, j):
        u, v, p, q = path[i % len(path)]
        radius, h, _ = rings[j]
        return u + radius * p, v + radius * q, h

    if welt:
        # The arm is bound at its foot, clear of an elbow on the top surface.
        if mesh.shade == "twine_welt" and x < z:
            seam = next(i for i, p in enumerate(rings) if p[2] == -36)
        mesh.tube([deform(coords(i, seam)) for i in range(len(path))], 0.00245, 6)
        return

    width = [0.0]
    for i in range(len(path)):
        width.append(width[-1] + dist(coords(i, seam), coords(i + 1, seam)))
    height = [0.0]
    for j in range(1, len(rings)):
        height.append(height[-1] + dist(rings[j - 1][:2], rings[j][:2]))
    shift = mesh.detail * 1.4725

    def walls(start, end, face):
        def point(s, t):
            i = round(s * len(path))
            j = start + round(t * (end - start))
            pos = coords(i, j)
            uv = (pos[0] + shift, pos[1]) if face else (width[i] + shift, height[j])
            return deform(pos), uv

        mesh.rect(len(path), end - start, point)

    walls(0, seam, False)
    walls(seam, len(rings) - 1, True)
    for sign in (-1, 1):

        def cap(s, t, sign=sign):
            u, v = (2 * s - 1) * a, (2 * t - 1) * b
            return deform((u, v, sign * z)), (u + shift, v)

        mesh.rect(nx, ny, cap, sign < 0)
