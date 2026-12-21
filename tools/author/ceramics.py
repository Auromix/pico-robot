"""Thrown relief and a swept, hollow teapot spout. Dimensions in metres."""

from itertools import pairwise
from math import cos, hypot, inf, pi, sin


def ridges(radius, heights, rise, half_width):
    """Turn the horizontal marks in the outside wall, leaving the vessel open."""
    previous = -inf
    for height in heights:
        if height - half_width <= previous:
            raise ValueError("Overlapping ridges")
        for u in (-1, -0.52, 0, 0.52, 1):
            yield (radius + rise * (1 + cos(u * pi)) / 2, height + half_width * u)
        previous = height + half_width


def spout(surface):
    def ring(u, v, wall=0.0, lift=0.0, along=None):
        # Centre and analytic tangent of the pour curve in the XZ plane.
        s = 1 - u
        x0, z0 = -0.044, -0.0245
        x1, z1 = -0.080, -0.025
        x2, z2 = -0.071, 0.027
        x3, z3 = -0.103, 0.034
        x = s**3 * x0 + 3 * s * s * u * x1 + 3 * s * u * u * x2 + u**3 * x3
        z = s**3 * z0 + 3 * s * s * u * z1 + 3 * s * u * u * z2 + u**3 * z3
        dx = s * s * (x1 - x0) + 2 * s * u * (x2 - x1) + u * u * (x3 - x2)
        dz = s * s * (z1 - z0) + 2 * s * u * (z2 - z1) + u * u * (z3 - z2)
        length = hypot(dx, dz)
        tx, tz = dx / length, dz / length
        r = 0.00795 + 0.0148 * s * s + 0.0014 * u**14 - wall
        a = 2 * pi * v
        # azimuthal direction at the outer edge, with a modestly pinched lip
        offset = r * sin(a)
        p = (
            x + tx * lift - tz * offset,
            r * cos(a) * (1 - 0.08 * u**4),
            z + tz * lift + tx * offset,
        )
        return p, (u * 0.11 if along is None else along, 0.061 * v)

    if surface.form["kind"] == "pour_band":
        surface.rect(2, 32, lambda u, v: ring(0.957 + u * 0.017, v, -0.00013), True)
    else:
        surface.rect(28, 32, ring, True)
        # Advance the glaze over the lip and down the inside wall.
        # The only crosswise cut is at the joint hidden inside the pot.
        arc = 0.001275 * pi
        surface.rect(28, 32, lambda u, v: ring(u, v, 0.00255, along=0.11 * (2 - u) + arc))
        surface.rect(
            6,
            32,
            lambda u, v: ring(
                1,
                v,
                0.001275 * (1 - cos(pi * u)),
                0.001275 * sin(pi * u),
                0.11 + arc * u,
            ),
            True,
        )
        surface.rect(
            1,
            32,
            lambda u, v: ring(0, v, 0.00255 * u, along=0.22 + arc + (1 - u) * 0.00255),
        )


def wheel(profile, tolerance=0.00021):
    """Fair a potter's section without changing the foot, envelope or lip height.

    Chord-length Hermite interpolation uses monotone tangents on both axes.
    Recursively bound a cubic by its control polygon in the meridian plane.
    Straight runs and the short samples in a throwing ring need no extra rows.
    """
    if len(profile) < 2 or tolerance <= 0:
        raise ValueError("Expected a section and a positive chord tolerance")

    def difference(a, b):
        return b[0] - a[0], b[1] - a[1]

    def midpoint(a, b):
        return (a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5

    lengths = []
    slopes = []
    for a, b in pairwise(profile):
        x, y = difference(a, b)
        length = hypot(x, y)
        if not length:
            raise ValueError("Repeated adjacent points in a turned profile")
        lengths.append(length)
        slopes.append((x / length, y / length))

    tangents = [slopes[0]]
    for i, (a, b) in enumerate(pairwise(slopes)):
        # Weighted harmonic mean, zero at local extrema and on a flat.
        left = lengths[i] + 2 * lengths[i + 1]
        right = 2 * lengths[i] + lengths[i + 1]
        tangents.append(
            tuple(
                (left + right) / (left / x + right / y) if x * y > 0 else 0.0
                for x, y in zip(a, b, strict=True)
            )
        )
    tangents.append(slopes[-1])

    result = [profile[0]]

    def flatten(a, b, c, d):
        dx, dy = difference(a, d)

        def error(point):
            x, y = difference(a, point)
            return abs(dx * y - dy * x)

        if max(error(b), error(c)) <= tolerance * hypot(dx, dy):
            result.append(d)
            return
        ab, bc, cd = midpoint(a, b), midpoint(b, c), midpoint(c, d)
        p, q = midpoint(ab, bc), midpoint(bc, cd)
        mid = midpoint(p, q)
        flatten(a, ab, p, mid)
        flatten(mid, q, cd, d)

    for i, (a, d) in enumerate(pairwise(profile)):
        k = lengths[i] / 3
        ax, ay = tangents[i]
        dx, dy = tangents[i + 1]
        flatten(a, (a[0] + k * ax, a[1] + k * ay), (d[0] - k * dx, d[1] - k * dy), d)
    return result
