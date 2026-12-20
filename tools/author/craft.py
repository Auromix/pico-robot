"""Cut patterns, curved upholstery, citrus and floor textiles. Measurements in metres."""

from math import copysign, cos, exp, pi, sin, sqrt

from design import Form


def chair_back(form):
    # A bent, padded shell. Rolled ends and stitched welt share the same centre line.
    k = form.size[0] / 0.596

    def power(x):
        return copysign(abs(x) ** 0.435, x)

    def wrap(s, t):
        a = 2 * pi * t
        edge = min(s, 1 - s)
        fade = sqrt(max(0.0, 1 - max(0.0, 1 - edge / 0.064) ** 2))
        wave = (0.0007 * cos(37 * s) + 0.00038 * sin(78 * s)) * (1 - abs(s - 0.5))
        high = (0.110 + 0.008 * cos(5 * (s - 0.5))) * power(sin(a)) * fade
        root = 0.322 - 0.004 * abs(s - 0.5)
        radius = root + (0.034 + 0.002 * cos(s * 4 * pi)) * power(cos(a)) * fade + 0.15 * high
        phi = (s - 0.5) * 2.19
        x = radius * sin(phi)
        y = radius * cos(phi) - 0.063
        z = high + 0.019 * cos(4.2 * (s - 0.5)) + wave
        return (k * x, k * y, k * z), (k * s * 0.708, k * t * 0.557)

    if form.form["kind"] == "bend":
        form.rect(24, 14, wrap, True)
    else:
        top = [wrap(i / 28, 0.233)[0] for i in range(29)]
        bottom = [wrap(1 - i / 28, 0.767)[0] for i in range(1, 28)]
        form.tube(top + bottom, 0.0026 * k, 5)


def bedding(form):
    """Wrap down-filled linen around a radiused mattress, including the two loose corners."""
    w, b, h = form.size
    runner = form.form["kind"] != "duvet"
    phase = form.detail
    cut = 48 if runner else 54
    rows = 12 if runner else 36

    def drape(s, t, underside=False):
        # 'flat' coordinates also drive the weave so it flows continuously down each side.
        u = (s * 2 - 1) * (w / 2 + (0.401 if runner else 0.341))
        v = (t - 0.5) * b if runner else 0.754 - (1 - t) * 1.721
        p = phase + (0.27 if runner else 0)
        v += 0.009 * sin(6.1 * u - p) + 0.013 * sin(12 * u + 2.72 * t) + 0.010 * t * cos(19 * u)
        seam = (0.018 if runner else 0.012) * cos(v * 7.8 + p)
        half = w / 2 + seam
        # Signed distance to the foot and sides of a rounded rectangle. At the
        # foot corners excess cloth fans out along a continuous radial direction.
        rad = 0.117 if runner else 0.091
        fillet = 0.114
        qx, qy = abs(u) - half + fillet, -v - 0.627 + fillet
        l = sqrt(max(0, qx) ** 2 + max(0, qy) ** 2)
        edge = l + min(max(qx, qy), 0) - fillet
        nx, ny = (copysign(max(qx, 0) / l, u), -max(qy, 0) / l) if l > 0 else (0, 0)
        angle = max(0, min(pi / 2, edge / rad))
        turn = sin(angle)
        fall = rad * (1 - cos(angle)) + max(0, edge - rad * pi / 2)
        fan = max(0, -nx * ny * copysign(1, u)) * 2
        # A few millimetres of puckering become more pronounced at each gathered corner.
        side = 0.009 * sin(v * 21 + fall * 5 + p) + 0.006 * sin(v * 33 + u * 6 + fall * 6)
        foot = 0.012 * sin(17 * u + 1.3 * sin(u * 3) + fall * 3) + 0.007 * sin(
            31 * u + p + 1.3 * fall
        )
        gather = (0.13 + 0.159 * fan) * fall + (side * abs(nx) - foot * ny) * turn
        gather += turn * fan * (0.019 + 0.018 * sin((abs(u) + v) * 33 + fall * 9))
        offset = rad * turn - max(0, edge) + gather
        # Broad air pockets with localised diagonal compression under each pillow.
        wave = 0.016 * sin(9 * u + phase + 0.69 * sin(v * 6)) + 0.013 * sin(15 * v + u * 3.2)
        wrinkle = 0.007 * sin(31 * v + 4.1 * sin(3 * u + phase)) + 0.005 * sin(
            33 * u + 8 * v + phase
        )
        seamline = 0.006 * cos(23 * u + 1.14 * sin(8 * v)) + 0.006 * cos(26 * v + 3 * sin(4 * u))
        yoke = v - 0.539 - 0.046 * cos(4 * u + phase)
        fold = (
            (0.042 * exp(-((yoke / 0.082) ** 2)) - 0.008 * exp(-(((yoke - 0.083) / 0.038) ** 2)))
            if not runner
            else 0
        )
        end = min(1.0, min(s, 1 - s, t, 1 - t) * 25.0)
        border = 0.006 * exp(-((end * 3) ** 2))
        shape = (0.58 if runner else 0.78) * (wave + wrinkle + seamline)
        z = -fall + (1.0 - 0.58 * turn) * shape + fold + border
        # Taper the fill near the stitched perimeter and offset inward along the roll.
        if underside:
            amount = h * (0.32 + 0.68 * end)
            offset -= amount * turn
            z -= amount * cos(angle)
        return (u + nx * offset, v + ny * offset, z), (u, v)

    if form.form["kind"] == "selvage":
        # Narrow woven band. Share the same knots as the runner, even down its sides.
        for knot in [1, 10]:

            def line(s, t, knot=knot):
                (x, y, z), uv = drape(s, knot / rows)
                (x1, y1, z1), _ = drape(s, (knot + 1) / rows)
                (bx, by, bz), _ = drape(s, knot / rows, True)
                k = 0.29 * t
                return (
                    x + k * (x1 - x) + 0.122 * (x - bx),
                    y + k * (y1 - y) + 0.122 * (y - by),
                    z + k * (z1 - z) + 0.122 * (z - bz),
                ), uv

            form.rect(cut, 1, line)
        return
    form.rect(cut, rows, drape)
    form.rect(cut, rows, lambda s, t: drape(s, t, True), True)
    for at, reverse in [(0, True), (1, False)]:
        form.rect(cut, 1, lambda s, t, at=at: drape(s, at, t > 0), reverse)
        form.rect(rows, 1, lambda t, s, at=at: drape(at, t, s > 0), not reverse)


def mandarin(form):
    w, b, h = form.size

    def point(s, t):
        a = (t - 0.5) * pi
        u = s * 2 * pi
        z = sin(a)
        r = cos(a) * (
            1 + 0.062 * z**2 + 0.009 * cos(7 * u + 0.326 * z) + 0.006 * sin(13 * u + 2 * z)
        )
        dent = (0.148 + 0.022 * sin(7 * u)) * exp(-(((1 - t) / 0.086) ** 2))
        z = z * (1.0 - dent - 0.044 * exp(-((t / 0.052) ** 2))) + 0.009 * r * cos(u * 6) * z * z
        return (0.5 * w * r * cos(u), 0.5 * b * r * sin(u), 0.5 * h * z), (
            w * pi * s,
            h * pi * 0.5 * t,
        )

    form.rect(44, 26, point)


def dresser_drawer(d, x, y, z, face=1):
    for a in [-1, 1]:
        d.rod("bronze", (x + 0.078 * a, y, z), (x + 0.078 * a, y - 0.024 * face, z), 0.004, 8)
    d.rod("gold", (x - 0.099, y - 0.024 * face, z), (x + 0.099, y - 0.024 * face, z), 0.006, 10)


def throw(d, x, y, width, sign, style):
    k = 0 if sign > 0 else pi
    phase = x * 0.87
    d.add(
        Form(
            "duvet",
            "ivory",
            (x, y - 0.349 * sign, -0.099),
            (width - 0.029, 1.493, 0.057),
            (0, 0, k),
            data=(phase,),
        )
    )
    for shape, shade in [("runner", style), ("selvage", "linen")]:
        d.add(
            Form(
                shape,
                shade,
                (x - 0.009, y - 0.716 * sign, -0.061),
                (width + 0.041, 0.476, 0.026),
                (0, 0, k),
                data=(phase,),
            )
        )
