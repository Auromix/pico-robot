"""Artwork for the three table books. Atlas coordinates include a bleed on all sides."""

VOLUMES = (0, 11, 1)


def artwork(number):
    i = VOLUMES.index(number)
    x = i * 340 + 12
    q = 16 + i * 92
    return (x, 1448, x + 316, 1916), (q, 1936, q + 68, 2036)


def garden():
    herbs = []
    for x, y, lean, scale, color in (
        (105, 374, -23, 0.8, "c19b62"),
        (175, 384, 18, 1.04, "dee1b8"),
        (150, 397, -3, 1.15, "f5e8be"),
        (201, 388, 29, 0.63, "c19b62"),
    ):
        herbs.append(f"""
          <g transform="translate({x} {y}) rotate({lean}) scale({scale})"
             fill="#{color}" stroke="#{color}" stroke-width="1.4">
            <path d="M0 0Q-18 -78 1 -190" fill="none"/>
            <path d="M-6 -54Q-36 -71 -40 -105Q-15 -94 -6 -54
                     M-6 -70Q4 -110 35 -123Q24 -91 -6 -70
                     M-5 -127Q-31 -136 -35 -165Q-14 -157 -5 -127
                     M-3 -147Q6 -166 16 -168Q12 -153 -3 -147"/>
            <circle cy="-192" r="5"/>
            {"".join(f'<ellipse cy="-203" rx="2.8" ry="7.8" transform="rotate({i * 40} 0 -192)"/>' for i in range(9))}
          </g>""")
    return "".join(herbs)


def design(jackets):
    """Each board gets a separate face and a colophon on the back cover."""
    art = {
        0: ("Wild Garden", "BOTANICAL STUDIES", garden()),
        11: (
            "Modern Craft",
            "CLAY   /   STONE   /   WOOD",
            """
          <path d="M62 376V218a96 96 0 0 1 192 0v158z" fill="#c59e63"/>
          <path d="M53 386V280c0-49 44-55 44-73v-32h53v32c0 18 39 28 39 73v106z" fill="#a6492f"/>
          <path d="M97 176h53" stroke="#6f3325" stroke-width="6"/>
          <path d="M119 275h155q-7 71-66 74h-20q-61-3-69-74" fill="#34524b"/>
          <ellipse cx="196.5" cy="275" rx="77.5" ry="12" fill="#253630"/>
          <path d="M178 377h38l-8-29h-20z" fill="#34524b"/>
          <path d="M37 386h242 M53 392h190" stroke="#7b5133" stroke-width="2"/>
        """,
        ),
        1: (
            "Rooms of Light",
            "DOMESTIC ARCHITECTURE",
            """
          <path d="M57 369V211a101 101 0 0 1 202 0v158z" fill="#edd2a0"/>
          <path d="M57 369V211a101 101 0 0 1 101-101q-70 15-70 96v163z" fill="#71392b"/>
          <path d="M88 347L259 268v101H88z" fill="#8f3c26"/>
          <path d="M88 369l56-37 115-23v60z" fill="#173c3b"/>
          <path d="M38 373h240" stroke="#f5dfac" stroke-width="2"/>
        """,
        ),
    }
    out = []
    for number, (title, subtitle, figure) in art.items():
        paper, ink, spine = jackets[number]
        assert title == spine
        (x, y, _, _), (u, v, _, _) = artwork(number)
        out.append(f"""
        <g transform="translate({x} {y})">
          <rect x="-8" y="-8" width="332" height="484" fill="#{paper}"/>
          <path d="M10 -6v480" stroke="#251a11" stroke-opacity=".32" stroke-width="2.6"/>
          <path d="M12 -6v480" stroke="white" stroke-opacity=".21" stroke-width="1.8"/>
          <path d="M31 25H287 M31 412H287" stroke="#{ink}" stroke-width="1.7"/>
          {figure}
          <g text-anchor="middle" fill="#{ink}">
            <text x="159" y="70" font-family="serif" font-size="34" font-weight="600">{title}</text>
            <text x="159" y="96" font-family="sans-serif" font-size="11" letter-spacing="1.6">{subtitle}</text>
            <text x="159" y="440" font-family="serif" font-size="14" letter-spacing="1.3">MORNING PRESS    ·    {number + 1:02}</text>
          </g>
          <rect width="316" height="468" fill="url(#weave)" opacity=".39"/>
        </g>
        <g transform="translate({u} {v})">
          <rect x="-7" y="-7" width="82" height="114" fill="#{paper}"/>
          <circle cx="34" cy="40" r="20" fill="none" stroke="#{ink}" stroke-width="2.2"/>
          <path d="M21 48h7M40 48h7M24 48V32h1l9 11 9-11h1v16 M16 66h36"
            fill="none" stroke="#{ink}" stroke-width="2.1" stroke-linejoin="round"/>
          <text x="34" y="80" text-anchor="middle" font-family="serif" font-weight="600"
           font-size="11" letter-spacing=".7" fill="#{ink}">PRESS</text>
        </g>""")
    return "".join(out)
