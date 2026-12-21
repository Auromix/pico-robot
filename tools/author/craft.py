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
        d.rod(
            "bronze",
            (x + 0.078 * a, y, z),
            (x + 0.078 * a, y - 0.024 * face, z),
            0.004,
            8,
        )
    d.rod(
        "gold",
        (x - 0.099, y - 0.024 * face, z),
        (x + 0.099, y - 0.024 * face, z),
        0.006,
        10,
    )


def throw(d, x, y, width, sign, style, model):
    d.mark(model + "/duvet")
    k = 0 if sign > 0 else pi
    phase = x * 0.87
    d.add(
        Form(
            "duvet",
            "ivory",
            (x, y - 0.349 * sign, -0.099),
            (width, 1.733, 0.047),
            (0, 0, k),
            data=(phase,),
        )
    )
    d.mark(model + "/runner")
    for shape, shade in [("runner", style), ("selvage", "linen")]:
        d.add(
            Form(
                shape,
                shade,
                (x, y - 0.349 * sign, -0.099),
                (width, 0.427, 0.012),
                (0, 0, k),
                data=(phase,),
            )
        )
