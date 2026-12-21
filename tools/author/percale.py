"""A filled sleeping pillow. Cut two panels on a common edge and sew on the cuff."""

from math import cos, exp, pi, sin

# Outward-facing embroidery on the open end. The front and back fabric
# use the same knots as the inset cords, so the cords follow the folds.
CUFF = (0.056, 0.064)


def cut(width, left):
    """Return horizontal knots and the two rows for the folded cuff."""
    n = 30 if width > 0.59 else 24
    xs = [width / 2 * (1 - cos(pi * i / n)) for i in range(n + 1)]
    xs = sorted([x for x in xs if x < CUFF[0] - 0.006 or x > CUFF[1] + 0.006] + list(CUFF))
    if not left:
        xs = [width - x for x in reversed(xs)]
    cols = tuple(
        min(range(len(xs)), key=lambda j: abs((xs[j] if left else width - xs[j]) - d)) for d in CUFF
    )
    return [2 * x / width - 1 for x in xs], cols


def panel(size, phase, u, v, face):
    """Resting fabric. X and Y refer to the unrolled cloth, Z to fill height."""
    w, d, h = size
    t = phase * 2 * pi
    a, b = max(0, 1 - u * u), max(0, 1 - v * v)
    fill = (a * b) ** 0.34
    # A folded corner drops under its own weight. The middle of each seam
    # pulls in, most strongly on the side pressed by the standing cushions.
    x = w * 0.5 * u * (1 - 0.024 * b - 0.015 * v**12)
    x += u**5 * (0.0037 * sin(6 * v + t) + 0.0016 * cos(19 * v - t))
    y = d * 0.5 * v * (1 - 0.049 * a - 0.018 * u**12)
    y += v**5 * (0.004 * sin(8 * u - 2 * t) + 0.0019 * cos(17 * u + t))
    seam = (
        -0.014
        - 0.028 * (u * v) ** 2
        + 0.011 * sin(t + 2.9 * u - 1.24 * v)
        + 0.005 * sin(8 * v + t) * u**4
        + 0.005 * cos(11 * u - t) * v**4
    )
    # Inward folds from nonuniform edge tension. Their direction, spacing
    # and depth vary between sides, and their amplitude vanishes at the seam.
    folds = 0.0
    for i in range(6):
        center = (i - 2.5) * 0.323 + 0.057 * cos(t + 2.16 * i + v)
        slope = 0.3 * sin(t - 1.76 * i + 2.8 * v) - center * 0.58
        off = u - center - (1 - abs(v)) * slope
        folds += exp(-6.8 * b) * (0.024 * exp(-318 * off**2) - 0.007 * exp(-82 * off**2))
    for i in range(4):
        center = (i - 1.5) * 0.50 + 0.083 * sin(t - 2.43 * i + u)
        off = v - center + (1 - abs(u)) * (0.74 * center + 0.37 * sin(t + 2 * i))
        folds += exp(-5.0 * a) * (0.023 * exp(-177 * off**2) - 0.006 * exp(-58 * off**2))
    if face > 0:
        hollow = exp(-11 * ((u - 0.19 * cos(t)) ** 2 + (v - 0.23 * sin(t)) ** 2))
        crown = h * (0.53 - 0.08 * hollow + 0.018 * sin(4 * u + 2.2 * v + t))
        z = seam * (1 - 0.91 * fill) + fill * (crown - folds)
    else:
        # Compress a patch of the lower skin onto the upper mattress surface.
        z = max(-h * 0.5, seam - fill * (h * 0.569 - folds * 0.72))
    return (x, y, z), ((w * u * 0.5 + phase * 0.31) * 2.0, d * v)


def sew(cloth):
    xs, rows = cut(cloth.size[0], cloth.form["data"][1])
    n, m = len(xs) - 1, 22

    def vertex(s, t, face):
        return panel(cloth.size, cloth.detail, xs[round(s * n)], -cos(pi * t), face)

    if cloth.form["kind"] == "casework":
        edge = [vertex(i / n, 0, 1)[0] for i in range(n)]
        edge += [vertex(1, j / m, 1)[0] for j in range(m)]
        edge += [vertex(1 - i / n, 1, 1)[0] for i in range(n)]
        edge += [vertex(0, 1 - j / m, 1)[0] for j in range(m)]
        cloth.tube(edge, 0.00122, 5)
        for row, radius in zip(rows, (0.00120, 0.00076)):
            ring = [vertex(row / n, j / m, 1)[0] for j in range(m)]
            ring += [vertex(row / n, 1 - j / m, -1)[0] for j in range(m)]
            cloth.tube(ring, radius, 5)
        return

    for face in (-1, 1):
        cloth.rect(n, m, lambda s, t, face=face: vertex(s, t, face), face < 0, sewn=True)
