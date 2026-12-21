"""Cut a duvet and its runner on one grid. Lengths and material coordinates in metres."""

from math import ceil, copysign, cos, exp, hypot, pi, sin


def ease(t):
    k = max(0.0, min(1.0, t))
    return k * k * (3.0 - 2.0 * k)


def intervals(a, b, n):
    # Left end included, right end belongs to the next span.
    return [a + (b - a) * k / n for k in range(n)]


class Pattern:
    """Unrolled coordinates measured from the duvet centre, positive Y towards the pillows."""

    foot, head = -1.009, 0.724
    band_a, band_b = -0.548, -0.121

    def __init__(self, width, phase):
        self.phase = phase
        self.shoulder = width * 0.5 - 0.052
        self.edge = self.shoulder + 0.416
        start = self.shoulder - 0.122
        side = (
            intervals(0.0, start, ceil(start / 0.042))
            + intervals(start, self.edge - 0.046, 16)
            + [self.edge - 0.046, self.edge - 0.025, self.edge - 0.012, self.edge]
        )
        self.x = [-x for x in side[:0:-1]] + side
        self.run_x = self.x[2:-2]
        # Keep knots for paired narrow bands in the weave at the same indices
        # on both pieces of cloth. No nearest-point sampling or free-floating ribbons.
        a, b = self.band_a, self.band_b
        self.run_y = (
            [a, a + 0.012, a + 0.029, a + 0.044, a + 0.052, a + 0.057]
            + intervals(a + 0.083, b - 0.083, 8)
            + [b - 0.083, b - 0.057, b - 0.052, b - 0.044, b - 0.029, b - 0.012, b]
        )
        self.y = (
            [self.foot, self.foot + 0.017]
            + intervals(self.foot + 0.040, a, 14)
            + self.run_y
            + intervals(b + 0.042, self.head - 0.050, 21)
            + [self.head - 0.050, self.head - 0.019, self.head]
        )

    def surface(self, u, v):
        """Return the down-filled top and the outward direction of its supporting roll."""
        phase = self.phase
        y = v + 0.013 * sin(6.5 * u + phase + 1.8 * v) + 0.008 * cos(13 * u + 3.25 * v - phase)
        y += 0.0053 * sin(23 * u - 4 * v + phase)
        # Signed distance to the sides and foot of a rounded mattress.
        # The excess at each corner falls in a fan outside the rail.
        fillet = 0.161
        dx = max(0.0, abs(u) - self.shoulder + fillet)
        dy = max(0.0, -y - 0.619 + fillet)
        length = hypot(dx, dy)
        distance = max(0.0, length - fillet)
        nx = copysign(dx / length, u) if distance else 0.0
        ny = -dy / length if distance else 0.0
        radius = 0.128
        angle = min(pi / 2, distance / radius)
        bend, vertical = sin(angle), cos(angle)
        tail = max(0.0, distance - pi / 2 * radius)
        fall = (1 - vertical) * radius + tail
        fan = 2 * abs(nx * ny)
        at_side = sin(18.7 * y - 1.8 * fall + phase) + 0.37 * cos(36 * y + 3 * fall)
        at_foot = cos(14 * u + 3 * fall - phase) + 0.48 * sin(28 * u - 2 * fall + phase)
        tucks = 0.011 * (abs(nx) * at_side - ny * at_foot)
        tucks += fan * (0.015 + 0.025 * sin(26 * (abs(u) + y) - 3 * fall + phase))
        flare = (0.076 + 0.268 * fan) * fall + tucks * bend * bend
        shift = radius * bend - distance + flare
        # Soft baffles, shallow compressions and the fold near the pillow cases.
        bulk = 0.0087 * sin(6 * u + 2.5 * v + phase) + 0.0084 * cos(
            11.6 * v + 2.2 * sin(4 * u - phase)
        )
        fold = y - (0.523 + 0.042 * cos(5 * u + phase))
        bulk += 0.039 * exp(-((fold / 0.081) ** 2)) - 0.013 * exp(-(((fold - 0.085) / 0.043) ** 2))
        bulk += 0.0036 * sin(23 * v + 9 * u + 1.1 * sin(6 * u + phase)) + 0.0042 * cos(
            24 * u - 4 * v + phase
        )
        seam = 0.0043 * (cos(17.1 * u + 0.71 * sin(8 * v)) + cos(20 * v - 0.84 * cos(4 * u)))
        margin = min(self.edge - abs(u), v - self.foot, self.head - v)
        tuck = 0.018 * (1 - ease(margin / 0.094))
        offset = shift - bend * tuck
        z = -fall + (0.012 + bulk + seam) * (1.0 - 0.65 * bend) - tuck * vertical
        return (u + nx * offset, y + ny * offset, z), (nx * bend, ny * bend, vertical)

    def point(self, u, v, runner=False, back=False, seam=False):
        p, n = self.surface(u, v)
        if runner:
            margin = min(self.run_x[-1] - abs(u), v - self.band_a, self.band_b - v)
            roll = 1 - ease(margin / 0.029)
            rib = 0.0019 * cos(29 * u - 4.9 * v + self.phase) + 0.0018 * sin(32 * v + 9 * u)
            # The underside rests 1.1 mm above the common surface. The
            # turned hem is thicker towards the ends of the runner.
            amount = 0.0011 if back else 0.012 + rib + 0.002 * roll
            if seam:
                amount += 0.0010
        elif back:
            margin = min(self.edge - abs(u), v - self.foot, self.head - v)
            amount = -(0.009 + 0.038 * ease(margin / 0.10))
        else:
            amount = 0.0
        return tuple(x + amount * d for x, d in zip(p, n)), (u, v)


def sew(cloth):
    kind = cloth.form["kind"]
    pattern = Pattern(cloth.size[0], cloth.detail)
    runner = kind != "duvet"
    xs, ys = (pattern.run_x, pattern.run_y) if runner else (pattern.x, pattern.y)
    nu, nv = len(xs) - 1, len(ys) - 1

    def cut(s, t, back=False):
        return pattern.point(xs[round(s * nu)], ys[round(t * nv)], runner, back)

    if kind == "selvage":
        for start in (2, 4, nv - 3, nv - 5):
            cloth.rect(
                nu,
                1,
                lambda s, t, i=start: pattern.point(
                    xs[round(s * nu)], ys[i + round(t)], True, seam=True
                ),
            )
        return
    cloth.skin(nu, nv, cut, lambda s, t: cut(s, t, True))
