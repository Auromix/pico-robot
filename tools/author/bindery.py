"""Original book jackets, play mat and keyboard legends sharing one atlas."""

from math import cos, pi, sin
from pathlib import Path

from design import Form
from jackets import design

JACKETS = [
    ("28504b", "ebe1c6", "Wild Garden"),
    ("b76642", "f6e7be", "Rooms of Light"),
    ("716b5d", "f2ecda", "FORM"),
    ("ebd9bd", "5d3b2a", "Objects in Time"),
    ("382c25", "d3ab71", "The House"),
    ("d5c8a7", "303a2b", "A Quiet City"),
    ("4b5c67", "f8e6be", "Forest Walks"),
    ("843829", "ffe4bc", "A Small Field"),
    ("e1d4c2", "443828", "MOUNTAINS"),
    ("403a38", "e7d3ae", "Oak and Ash"),
    ("384630", "efd8a0", "At the Table"),
    ("eadbc5", "8d4c32", "Modern Craft"),
    ("cca76a", "442816", "Autumn"),
    ("b1aba5", "272831", "A River Home"),
    ("ded8c8", "363732", "STILL LIFE"),
    ("25323b", "e0d1ab", "City by Night"),
    ("844330", "efd6af", "Pavilions"),
    ("c6b594", "273b2c", "In the Woods"),
    ("ae8067", "492620", "Terracotta"),
    ("ced2c0", "375c51", "Kitchen Garden"),
    ("394745", "f1d9b1", "Botanica"),
    ("eee3d2", "403d39", "Types"),
    ("333239", "fff2cf", "Light &amp; Fall"),
    ("e7ddcb", "94452a", "Red Earth"),
]
KEYS = (
    ("ctrl", "fn", "alt", "cmd", "", "cmd", "alt", "◀", "▼", "▶"),
    ("shift",) + tuple("ZXCVBNM,./") + ("shift", "▲", "end"),
    ("caps",) + tuple("ASDFGHJKL") + (";", "'", "enter"),
    ("tab",) + tuple("QWERTYUIOP[]") + ("|",),
    ("esc",) + tuple("1234567890-=") + ("del",),
)
WIDTHS = (
    (1.25,) * 4 + (5,) + (1,) * 5,
    (1.75,) + (1,) * 10 + (1.25, 1, 1),
    (1.75,) + (1,) * 11 + (2.25,),
    (1.5,) + (1,) * 12 + (1.5,),
    (1,) * 13 + (2,),
)
assert all(len(a) == len(b) and sum(b) == 15 for a, b in zip(KEYS, WIDTHS))


def spine_rect(number):
    x, y = 1024 + number % 8 * 128, number // 8 * 680
    return x + 5, y + 7, x + 123, y + 673


def key_rect(i, j):
    x, y = i * 68, 1072 + (4 - j) * 68
    return x + 4, y + 4, x + 64, y + 64


def draw():
    from resvg_py import svg_to_bytes

    # The rug's double-stitched train track follows a hand drawn loop around an open centre.
    out = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="2048" height="2048">
    <defs>
      <pattern id="weave" width="7" height="9" patternUnits="userSpaceOnUse">
        <path d="M0 1h7M0 5h7" stroke="#503324" stroke-opacity=".10" stroke-width="1"/>
        <path d="M1 0v9M5 0v9" stroke="white" stroke-opacity=".18" stroke-width="1.6"/>
      </pattern>
      <linearGradient id="binding">
        <stop stop-opacity=".25"/><stop offset=".12" stop-opacity="0"/>
        <stop offset=".7" stop-opacity=".07" stop-color="white"/><stop offset="1" stop-opacity=".26"/>
      </linearGradient>
      <pattern id="pages" width="5" height="12" patternUnits="userSpaceOnUse">
        <rect width="5" height="12" fill="#d0c1a5"/>
        <path d="M0 2h5 M0 5h5 M0 10h5" stroke="#8a775e" stroke-opacity=".3"/>
      </pattern>
      <path id="rail" d="M189 217 C298 87 510 126 626 183 C771 254 927 229 900 449
       C880 612 714 539 674 718 C632 902 429 945 289 836 C184 755 246 638 159 536
       C69 430 110 302 189 217Z"/>
      <g id="tree"><path d="M-3 0v34h7V0" fill="#7a533c"/>
        <path d="M0-61L-29-7H-18L-35 14H35L18-7H29Z" fill="currentColor"/>
        <path d="M0 12V-32L9-25M0-16L-10-24" fill="none" stroke="#eee0ba" stroke-width="2"/>
      </g>
      <g id="home"><path d="M-33-11H33V35H-33Z" fill="#efe4c8"/>
        <path d="M-44-10L0-48L44-10Z" fill="#a44d32"/><path d="M-23 0H-8V15H-23ZM6 1H22V35H6Z" fill="#4b5952"/>
      </g>
    </defs>
    <rect width="2048" height="2048" fill="#dfceaf"/>
    <rect x="25" y="25" width="974" height="974" rx="29" stroke="#af7b57" stroke-width="8" fill="#ddc59d"/>
    <rect x="39" y="39" width="946" height="946" rx="23" stroke="#967858" stroke-dasharray="6 5" stroke-width="3" fill="#e2d5bd"/>
    <g stroke-linejoin="round" fill="none">
      <use href="#rail" stroke="#bca98c" stroke-width="60"/>
      <use href="#rail" stroke="#9a7153" stroke-width="36" stroke-dasharray="5 12"/>
      <use href="#rail" stroke="#544a40" stroke-width="25"/>
      <use href="#rail" stroke="#c1ad8f" stroke-width="18"/>
      <path d="M697 87q50 78 28 201T769 426Q829 485 787 680T893 938" stroke="#a1bdb6" stroke-width="37"/>
      <path d="M734 87q50 78 28 201T806 426Q866 485 824 680T930 938" stroke="#97ada6" stroke-width="4"/>
    </g>
    <path fill="#a6855d" d="M636 234l35-72 106 52-29 74zm94 324l99-41 25 78-105 33Z"/>
    <path fill="#899482" d="M249 380L380 189 493 381Z"/><path fill="#bd8157" d="M394 384L515 230 613 386Z"/>
    <path fill="#f8edd7" d="M328 265L380 189 424 264 386 241 361 268 355 252ZM473 284L515 230 553 287 514 266 495 289Z"/>
    <circle cx="572" cy="248" r="31" fill="#c48445"/>
    <use href="#home" transform="translate(372 711) scale(1.29)"/>
    <use href="#home" transform="translate(474 733) scale(.93)"/>
    <use href="#home" transform="translate(888 809) scale(1.05)"/>
    """
    ]
    for k, (x, y) in enumerate(
        [
            (137, 761),
            (82, 825),
            (145, 842),
            (538, 723),
            (592, 655),
            (296, 714),
            (923, 710),
            (841, 738),
            (561, 826),
            (621, 405),
            (269, 405),
            (536, 405),
            (285, 920),
            (893, 137),
            (832, 118),
            (181, 117),
            (79, 717),
            (652, 338),
            (717, 861),
        ]
    ):
        col = ["#38554d", "#60715d", "#bc7f47"][k % 3]
        out.append(
            f'<use href="#tree" color="{col}" transform="translate({x} {y}) scale({0.85 + sin(k) * 0.2})"/>'
        )
    out.append('<rect width="1024" height="1024" fill="url(#weave)"/>')
    out.append('<rect x="291" y="1928" width="725" height="118" fill="url(#pages)"/>')
    out.append(design(JACKETS))
    out.append('<rect y="1030" width="1024" height="401" fill="#27282b"/>')
    for j, row in enumerate(KEYS):
        for i, key in enumerate(row):
            x, y, _, _ = key_rect(i, j)
            size = 16 if len(key) > 2 else 24
            out.append(
                f'<text x="{x + 30}" y="{y + 38}" text-anchor="middle" fill="#ece3d7" font-size="{size}" font-family="sans-serif">{key}</text>'
            )
    for i, (paper, ink, text) in enumerate(JACKETS):
        a, b, _, _ = spine_rect(i)
        size = 42 if len(text) < 10 else 32
        family = "serif" if i % 3 else "sans-serif"
        out.append(f"""<g transform="translate({a - 5} {b - 7})">
        <rect fill="#{paper}" width="128" height="680"/>
        <path d="M11 26H117 M11 32H117 M11 575H117" stroke="#{ink}" stroke-width="2"/>
        <text transform="translate(51 73) rotate(90)" fill="#{ink}" font-size="{size}" font-family="{family}" font-weight="{700 if i % 4 == 0 else 500}">{text}</text>
        <circle cx="64" cy="614" r="22" fill="none" stroke="#{ink}" stroke-width="2"/>
        <text x="64" y="621" font-size="23" text-anchor="middle" fill="#{ink}" font-family="serif">{i + 1:02}</text>
        <rect fill="url(#binding)" width="128" height="680"/></g>""")
    out.append("</svg>")
    file = Path(__file__).resolve().parents[2] / "scenes/cloud_home/textures/bindery.png"
    file.write_bytes(svg_to_bytes(svg_string="".join(out)))


def textured(d, p, size, rect, tilt=pi / 2, roll=0, yaw=0):
    d.add(Form("print", "bindery", p, (*size, 0.0001), (tilt, roll, yaw), data=(rect, 0)))


def shelf(d, row, column, y, z):
    import random

    # Lay out books from one end with semi-full shelves, gaps and stacks at the bookend.
    rng = random.Random(179 * column + 44 * row + 153)
    direction = 1 if (row + 2 * column) % 5 in (1, 2, 4) else -1
    left = y - 0.464 * direction
    variant = (row + column * 2) % 6
    count = [12, 8, 14, 9, 6, 10][variant]
    for n in rng.sample(range(len(JACKETS)), count):
        w, h = rng.uniform(0.032, 0.054), rng.uniform(0.224, 0.346)
        depth = rng.uniform(0.179, 0.226)
        front = 7.73 + rng.uniform(0.002, 0.036)
        cy = left + direction * w / 2
        d.add(
            Form(
                "codex",
                "bindery",
                (front + depth / 2, cy, z + h / 2),
                (depth, w - 0.0015, h),
                data=(spine_rect(n),),
            )
        )
        left += direction * w
    yy = y + direction * 0.215
    if variant in (2, 4):
        for i in range(2 + (column + row) % 2):
            d.add(
                Form(
                    "codex",
                    "bindery",
                    (7.857 + 0.006 * cos(i), yy, z + 0.025 + 0.05 * i),
                    (0.202, 0.0495, 0.28 - i * 0.016),
                    (-pi / 2, 0, 0.044 * sin(i * 4)),
                    data=(spine_rect(rng.randrange(24)),),
                )
            )
    elif variant in (1, 3):
        d.lathe(
            "jade" if variant == 1 else "terra",
            7.845,
            yy + 0.09 * direction,
            z,
            [
                (0, 0),
                (0.064, 0),
                (0.085, 0.06),
                (0.067, 0.132),
                (0.031, 0.172),
                (0.032, 0.202),
                (0.026, 0.202),
                (0.024, 0.172),
                (0.02, 0.116),
                (0, 0.094),
            ],
            20,
        )
    elif variant == 5:
        d.box("linen", 7.84, yy + 0.02, z + 0.072, 0.206, 0.294, 0.144, 0.005)
        d.box("sand", 7.84, yy + 0.02, z + 0.144, 0.215, 0.309, 0.036, 0.004)
        d.box("leather", 7.729, yy + 0.02, z + 0.087, 0.012, 0.094, 0.016, 0.004)


if __name__ == "__main__":
    draw()


def bound_volume(part):
    """A hardback with a convex cloth spine, two boards, page edges, and endpapers."""
    from mathutils import Euler, Vector

    matrix = Euler(part["rotation"]).to_matrix()
    origin = Vector(part["center"])
    x, y, z = [0.5 * d for d in part["size"]]
    a, b, c, d = part["data"][0]
    faces = []
    pages = (314, 1937, 996, 2036)
    cover = (a + 21, b + 36, a + 29, b + 52)

    def quad(vertices, uvrect):
        u0, v0, u1, v1 = uvrect
        points = [origin + matrix @ Vector(p) for p in vertices]
        n = (points[1] - points[0]).cross(points[3] - points[0]).normalized()
        verts = [
            (*p, *n, u / 2048, 1 - v / 2048)
            for p, (u, v) in zip(points, [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
        ]
        faces.extend([(verts[0], verts[1], verts[2]), (verts[0], verts[2], verts[3])])

    # The first and last strips roll back to meet the boards.
    def edge(s):
        return -x + 0.003 * (2 * s - 1) ** 4, y * (1 - 2 * s)

    for i in range(4):
        p, q = edge(i / 4), edge((i + 1) / 4)
        quad(
            [(*p, -z), (*q, -z), (*q, z), (*p, z)],
            (a + (c - a) * i / 4, b, a + (c - a) * (i + 1) / 4, d),
        )
        for side in (-1, 1):
            v = [
                (*p, side * z),
                (*q, side * z),
                (-x + 0.006, q[1], side * z),
                (-x + 0.006, p[1], side * z),
            ]
            quad(v if side > 0 else v[::-1], cover)
    if len(part["data"]) > 1:
        # Volumes seen at arm's length have overhanging boards on three sides.
        # In this local frame X runs away from the spine and Y is thickness.
        board = part["data"][1]

        def block(x0, x1, y0, y1, z0, z1, stock):
            for side in (-1, 1):
                Y = y0 if side < 0 else y1
                Z = z0 if side < 0 else z1
                v = [(x0, Y, z0), (x1, Y, z0), (x1, Y, z1), (x0, Y, z1)]
                outside = abs(abs(Y) - y) < 1e-8
                if outside and side > 0:
                    # Reserve most of the small back-cover tile for a 32 mm
                    # publisher's device, stretching only blank paper to the edges.
                    a0, b0, a1, b1 = part["data"][2][1]
                    xs = (x1, 0.016, -0.016, x0)
                    zs = (z1, 0.016, -0.032, z0)
                    us, vs = (a0, a0 + 6, a1 - 6, a1), (b0, b0 + 8, b1 - 8, b1)
                    for i in range(3):
                        for j in range(3):
                            quad(
                                [
                                    (xs[i], Y, zs[j + 1]),
                                    (xs[i + 1], Y, zs[j + 1]),
                                    (xs[i + 1], Y, zs[j]),
                                    (xs[i], Y, zs[j]),
                                ],
                                (us[i], vs[j], us[i + 1], vs[j + 1]),
                            )
                else:
                    quad(v if side < 0 else v[::-1], part["data"][2][0] if outside else stock)
                v = [(x0, y0, Z), (x1, y0, Z), (x1, y1, Z), (x0, y1, Z)]
                quad(v if side > 0 else v[::-1], stock)
            # The long fore edge shows leaves running from head to tail.
            quad([(x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (x1, y0, z0)], stock)

        for h in (-y, y - board):
            block(-x + 0.003, x, h, h + board, -z, z, cover)
        block(-x + 0.005, x - 0.003, -y + board, y - board, -z + 0.003, z - 0.003, pages)
        return faces
    for side in (-1, 1):
        v = [
            (-x + 0.003, y * side, -z),
            (x, y * side, -z),
            (x, y * side, z),
            (-x + 0.003, y * side, z),
        ]
        quad(v if side < 0 else v[::-1], cover)
        v = [
            (-x + 0.006, -y, z * side),
            (x, -y, z * side),
            (x, y, z * side),
            (-x + 0.006, y, z * side),
        ]
        quad(v if side > 0 else v[::-1], pages)
    quad([(x, y, -z), (x, y, z), (x, -y, z), (x, -y, -z)], pages)
    return faces
