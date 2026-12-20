"""Swept, tapered and hollow ceramic spout in the pot's local metric frame."""

from math import cos, hypot, pi, sin


def spout(surface):
    def ring(u, v, wall=0.0, lift=0.0):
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
        return p, (u * 0.11 + lift, 0.061 * v)

    if surface.form["kind"] == "pour_band":
        surface.rect(2, 32, lambda u, v: ring(0.957 + u * 0.017, v, -0.00013), True)
    else:
        surface.rect(28, 32, ring, True)
        surface.rect(28, 32, lambda u, v: ring(u, v, 0.00255))
        # Roll the lip from the exterior to the inner wall without a disc.
        surface.rect(
            6,
            32,
            lambda u, v: ring(1, v, 0.001275 * (1 - cos(pi * u)), 0.001275 * sin(pi * u)),
            True,
        )
        surface.rect(1, 32, lambda u, v: ring(0, v, 0.00255 * u))
