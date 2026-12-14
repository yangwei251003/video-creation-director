import cv2 as c, numpy as np, random
from math import sin, cos, pi, exp, hypot

c.setNumThreads(2)
W, H, L = 1280, 720, 536
AA = c.LINE_AA
X, Y = 658, 224
gold = (255, 203, 112)
milk = (255, 248, 203)


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def sat(u):
    return max(0, min(1, u))


def ease(u):
    u = sat(u)
    return u * u * (3 - 2 * u)


def pt(x, y):
    return round(x), round(y)


def path(a, p, col, w=1, closed=False):
    c.polylines(a, [np.rint(p).astype("i")], closed, col, w, AA)


def poly(a, p, col):
    c.fillPoly(a, [np.rint(p).astype("i")], col, AA)


def dot(a, x, y, r, col):
    c.circle(a, pt(x, y), max(0, round(r)), col, -1, AA)


def ring(a, x, y, r, col, w=1):
    c.circle(a, pt(x, y), round(r), col, w, AA)


def glow(a, x, y, r, col):
    x, y = pt(x, y)
    r = int(r)
    l, h = max(0, x - r), min(W, x + r + 1)
    u, v = max(0, y - r), min(a.shape[0], y + r + 1)
    if l >= h or u >= v:
        return
    m = np.exp(-4 * ((np.arange(l, h, dtype="f") - x) / r) ** 2)
    n = np.exp(-4 * ((np.arange(u, v, dtype="f") - y) / r) ** 2)
    f = (n[:, None] * m[None, :] * 255).astype("uint8")
    c.add(
        a[u:v, l:h],
        c.merge([c.convertScaleAbs(f, alpha=i / 255) for i in col]),
        dst=a[u:v, l:h],
    )


def spark(a, x, y, r, col):
    poly(
        a,
        [
            (
                x + cos(i * pi / 4) * r * (0.76 if i % 2 == 0 else 0.145),
                y + sin(i * pi / 4) * r * (1 if i % 2 == 0 else 0.145),
            )
            for i in range(8)
        ],
        col,
    )


def town(a, x, y, s, k, g):
    ink = (9, 23, 39)

    def P(p, col):
        poly(a, [(x + i * s, y + j * s) for i, j in p], col)

    def line(p, col):
        path(a, [(x + i * s, y + j * s) for i, j in p], col)

    for j in range(5):
        w = 34 - 3.2 * j
        z = -19 * j
        P(
            [
                (-w * 0.57, z + 6),
                (w * 0.57, z + 6),
                (w * 0.57, z - 22),
                (-w * 0.57, z - 22),
            ],
            ink,
        )
        for q in range(-2, 3):
            r = q * w * 0.175
            P(
                [
                    (r - 1.4, z - 4),
                    (r + 1.4, z - 4),
                    (r + 1.4, z - 11),
                    (r - 1.4, z - 11),
                ],
                mix((68, 63, 62), gold, k * g.uniform(0.45, 1)),
            )
        p = [
            (-w, z - 21),
            (-w * 0.8, z - 17),
            (-w * 0.44, z - 20),
            (0, z - 31),
            (w * 0.44, z - 20),
            (w * 0.8, z - 17),
            (w, z - 21),
            (w * 0.65, z - 12),
            (-w * 0.65, z - 12),
        ]
        P(p, ink)
        line(p[:7], mix((81, 109, 121), gold, k * 0.65))
    line([(0, -104), (0, -128)], ink)
    dot(a, x, y - 119 * s, 2 * s, gold)


def landscape(k):
    g = random.Random(22)
    y, x = np.mgrid[:L, :W].astype("f")
    d = np.sqrt((x - X) ** 2 + (y - Y) ** 2)
    n = np.random.default_rng(920)

    def noise(w, h):
        return c.resize(
            n.standard_normal((h, w)).astype("f"), (W, L), interpolation=c.INTER_CUBIC
        )

    vapor = sum(
        noise(i, i // 2) * (0.72**j)
        for j, i in enumerate([6, 12, 24, 48, 96, 192, 384])
    )
    a = np.zeros((L, W, 3), "f")
    col = [(4, 10, 29), (10, 40, 67), (19, 98, 116), (135, 192, 174), (255, 204, 144)]
    warm = [(19, 10, 38), (57, 34, 73), (152, 59, 79), (239, 125, 87), (255, 211, 151)]
    for j in range(3):
        a[:, :, j] = np.interp(
            y, [0, 167, 330, 442, 535], [mix(b, f, k)[j] for b, f in zip(col, warm)]
        )
    a += np.exp(-(((d - 175) / 170) ** 2))[:, :, None] * np.array([14 + 42 * k, 28, 30])
    a += vapor[:, :, None] * np.array([2, 3, 4])
    a += (
        np.maximum(0, vapor + 1.5)[:, :, None]
        * np.exp(-(((y + 0.29 * x - 372) / 60) ** 2))[:, :, None]
        * np.array([5, 7, 8])
    )
    a = np.clip(a, 0, 255).astype("uint8")
    for _ in range(3600):
        i = g.randrange(W)
        j = g.randrange(360)
        if hypot(i - X, j - Y) > 154:
            a[j, i] = mix(a[j, i], milk, g.random() ** 4 * 0.89)
    for side in [-1, 1]:
        for z in range(10):
            bx = 0 if side == 1 else W
            by = g.uniform(100, 416)
            r = g.uniform(90, 365)
            for v in range(g.randint(2, 6)):
                p = [
                    (
                        bx + side * r * u,
                        by + v * 3.1 + 6 * sin(u * 7 + z) + 4 * sin(u * 11),
                    )
                    for u in np.linspace(0, 1 - v * 0.078, 35)
                ]
                path(
                    a,
                    p,
                    mix(
                        tuple(map(int, a[round(by), abs(bx - 1)])), gold, 0.12 + 0.2 * k
                    ),
                )
    sky = a.copy()
    for z in range(5):
        xs = np.arange(W)
        ys = 480 + z * 26 - ((np.abs(xs - 640) / 660) ** 1.55) * (232 - 9 * z)
        for j, amp in enumerate([63, 26, 12, 5, 2.6, 1.7]):
            ys += np.interp(
                xs,
                np.arange(0, W + 1, 256 // (2**j)),
                n.uniform(-amp, amp, W // (256 // 2**j) + 1),
            )
        ys += 25 * np.sin(z * 2.5 + xs / 95)
        top = mix((41, 116, 131), (3, 16, 32), z / 4)
        top = mix(top, (149, 65, 76), k * (0.6 - 0.13 * z))
        mask = y >= ys
        a[mask] = top
        if z >= 2:
            for _ in range(380):
                i = g.randint(0, W - 1)
                j = int(ys[i])
                s = g.uniform(2, 5 * z) * (1 if z < 4 else 1.8)
                if j >= L + 50:
                    continue
                for b in range(4):
                    f = s * (0.06 + 0.05 * b)
                    v = j - s + 0.24 * s * b
                    poly(a, [(i, v), (i - f, v + 0.41 * s), (i + f, v + 0.41 * s)], top)
        if z != 4:
            fog = (
                np.clip((y - ys.astype("f")) / 100, 0, 1) * (0.4 if z < 3 else 0.22)
            )[:, :, None]
            a = (
                a * (1 - fog) + np.array(mix((92, 190, 181), (255, 154, 97), k)) * fog
            ).astype("uint8")
        if z == 2:
            for i, s in [(175, 1.06), (235, 0.5), (1040, 0.64), (1100, 0.39)]:
                c.rectangle(
                    a,
                    (i - round(20 * s), int(ys[i])),
                    (i + round(20 * s), L),
                    (9, 23, 39),
                    -1,
                )
                town(a, i, min(ys[i] + 4, 529), s, k, g)
    for i in range(200):
        x = g.randrange(80, 1200)
        j = g.randrange(451, 535)
        if a[j, x, 0] < 44:
            dot(
                a,
                x,
                j,
                g.random() * 0.85,
                mix((46, 61, 72), gold, g.random() * (0.35 + 0.65 * k)),
            )
    return a, sky


bg = [landscape(i) for i in (0, 1)]
rng = np.random.default_rng(51)
grain = rng.normal(0, 2.5, (H, W)).astype("int16")
stars = rng.random((100, 4))
ry, rx = np.mgrid[0 : H - L, :W].astype("f")
wav = c.resize(rng.normal(size=(126, 26)).astype("f"), (W, H - L))


def lake(a, t):
    v = ry / (H - L)
    d = wav * np.sin(t * 2 + ry * 0.39 + rx * 0.005)
    mx = rx + v * (10 * np.sin(ry * 1.2 + t * 3) + 12 * d)
    my = L - 2 - ry * 2.3 + (1 + v * 14) * (np.sin(ry * 0.65 + t * 3 + rx * 0.03) + d)
    b = c.remap(a[:L], mx, my, c.INTER_LINEAR, borderMode=c.BORDER_REFLECT_101)
    b = c.addWeighted(b, 0.61, np.full_like(b, (4, 21, 35)), 0.8, 0)
    a[L:] = b
    a[L - 1 : L + 2] = c.GaussianBlur(a[L - 5 : L + 6], (7, 7), 1.6)[4:7]
    for i in range(200):
        x = (i * 397 + 18 * sin(t + i)) % W
        y = L + 3 + (i * 71) % 179
        c.ellipse(
            a,
            pt(x, y),
            (int(2 + 11 * (0.5 + 0.5 * sin(t * 2 + i))), 0),
            0,
            0,
            360,
            (41, 92, 105) if i % 4 else (145, 130, 95),
            1,
            AA,
        )


moonxy = np.mgrid[-150:151, -150:151].astype("f")
mr = np.hypot(*moonxy)
stone = (
    c.resize(rng.normal(size=(9, 9)), (301, 301), interpolation=c.INTER_CUBIC)
    + c.resize(rng.normal(size=(53, 53)), (301, 301)) * 0.32
)
dark = np.clip(
    np.array([9, 24, 48])
    + (np.exp((mr - 150) / 25) * 38 + stone * 2)[:, :, None] * [0.8, 1, 1],
    0,
    255,
).astype("uint8")
lit = np.clip(
    np.array([255, 210, 115])
    + (22 * stone - 62 * (mr / 150) ** 2 - 30 * moonxy[0] / 150)[:, :, None]
    * [0.18, 0.86, 0.86],
    0,
    255,
).astype("uint8")


def heavens(t, h, drift=0, afterglow=0):
    k = max(ease(h / 1.45), afterglow)
    a = np.empty((H, W, 3), "uint8")
    a[:L] = c.addWeighted(bg[0][1], 1 - k, bg[1][1], k, 0)
    valley = c.addWeighted(bg[0][0], 1 - k, bg[1][0], k, 0)
    mask = c.cvtColor(c.absdiff(bg[0][0], bg[0][1]), c.COLOR_RGB2GRAY) > 0
    if drift:
        M = np.float32([[1, 0, drift], [0, 1, 0]])
        valley = c.warpAffine(valley, M, (W, L), borderMode=c.BORDER_REFLECT_101)
        mask = (
            c.warpAffine(
                mask.astype("uint8"),
                M,
                (W, L),
                flags=c.INTER_NEAREST,
                borderMode=c.BORDER_REFLECT_101,
            )
            > 0
        )
    a[L:] = 0
    glow(a, X, Y, 464, (int(60 * k), int(24 * k), 0))
    win = a[Y - 150 : Y + 151, X - 150 : X + 151]
    win[mr <= 148] = dark[mr <= 148]
    r = round(148 * max(ease(h / 0.72), afterglow))
    if r:
        c.copyTo(
            lit, c.circle(np.zeros(mr.shape, "uint8"), (150, 150), r, 255, -1), win
        )
    for j, col in [
        (149, milk),
        (155, (176, 138, 86)),
        (177, (167, 147, 110)),
        (192, (128, 111, 94)),
    ]:
        ring(a, X, Y, j, col)
    for i in range(120):
        ang = i * pi / 60 + 0.13 * t

        def pos(r):
            return pt(X + r * cos(ang), Y + r * sin(ang))

        path(a, [pos(177), pos(171 if i % 5 else 161)], gold)
        if i % 10 == 0:
            x, y = pos(192)
            dot(a, x, y, 6, (32, 34, 46))
            ring(a, x, y, 5, gold)
            dot(a, x, y, 2, milk)
        if i % 30 == 0:
            spark(a, *pos(192), 15, milk)
    for j, (u, v, p, q) in enumerate(stars):
        x, y = u * W, v * 400
        if hypot(x - X, y - Y) < 151:
            continue
        b = (0.5 + 0.5 * sin(t * (2 + p) + j)) ** 3
        if b > 0.1:
            spark(a, x, y, b * (2 + 5 * p), mix((90, 139, 165), milk, b))
    c.copyTo(valley, mask.astype("uint8"), a[:L])
    return a


def koi(a, t, x, y, angle, size, charge=0, lit_by=0):
    # project an articulated spine, a traveling wave grows toward the caudal peduncle
    U = np.arange(451)
    theta = angle + (
        0.08 + 0.20 * charge + 0.54 * np.minimum(U / 240, 1) ** 1.5
    ) * np.sin(4.6 * t - U * 0.021)
    theta -= np.maximum(angle, 0) * np.minimum(U / 380, 1) ** 1.25 * 0.92
    xx = x - np.cumsum(np.cos(theta)) * size * (1 - 0.14 * charge)
    yy = y - np.cumsum(np.sin(theta)) * size * (1 - 0.14 * charge)
    sn = np.sin(theta) * size
    cs = np.cos(theta) * size

    def P(u, v=0):
        j = max(0, min(450, round(u)))
        return (xx[j] - sn[j] * v, yy[j] + cs[j] * v)

    def draw(p, col, w=0):
        coords = [P(i, j) for i, j in p]
        if w:
            path(a, coords, col, w)
        else:
            poly(a, coords, col)

    def fin(u, v, length, height, lean, shade):
        def rib(f):
            return [
                (
                    u + length * q * (0.58 + 0.42 * f) + lean * sin(pi * q) * f,
                    v
                    + height
                    * (
                        q**0.66 * (0.2 + 0.8 * f)
                        + sin(q * pi) * (0.46 - 0.65 * f)
                        + 0.11 * q * sin(t * 5 + q * 4 + f)
                    ),
                )
                for q in np.linspace(0, 1, 23)
            ]

        for i in range(12):
            f = i / 12
            draw(rib(f) + rib(f + 1 / 12)[::-1], mix(shade, (255, 159, 76), f))
        for i in range(13):
            draw(rib(i / 12), milk if i in (0, 12) else (255, 186, 92), 1)
        for i in [8, 12]:
            end = rib(i / 12)[-1]
            dot(a, *P(*end), 1.4 * size, milk)

    for side in (1, -1):
        fin(209, side * 2, 148, side * (79 + 14 * sin(t * 4 + side)), 19, (165, 32, 32))
    fin(67, -33, 121, -39, 7, (184, 32, 28))
    fin(130, 19, 91, 47, 5, (198, 49, 31))
    u = np.arange(0, 231, 2)
    width = (
        48
        / (1 - 0.14 * charge)
        * np.sin(pi * (u / 246) ** 0.74) ** 0.86
        * (1 - 0.42 * u / 230)
        + 4
    )

    def edge(k):
        return list(zip(u, width * k))

    draw(edge(-1) + edge(1)[::-1], milk)
    for j in range(30):
        f = j / 30
        color = (
            mix((247, 69, 32), (255, 159, 53), f * 2)
            if f < 0.5
            else mix((255, 159, 53), milk, 2 * f - 1)
        )
        draw(edge(2 * f - 1) + edge(2 * f - 1 + 0.09)[::-1], color)
    for i, j, m, w in [
        (20, -0.45, 31, 0.44),
        (89, -0.58, 33, 0.4),
        (149, 0.01, 26, 0.6),
        (200, -0.5, 22, 0.45),
        (55, 0.38, 15, 0.2),
    ]:
        draw(
            [
                (
                    abs(i + m * cos(a0)),
                    (j + sin(a0) * w) * width[round(abs(i + m * cos(a0)) / 2)],
                )
                for a0 in np.linspace(0, 2 * pi, 41)
            ],
            (215, 44, 26),
        )
    for i in range(16):
        for j in range(-3, 4):
            u0 = 59 + i * 9 + 4 * (j % 2)
            b = width[int(u0 / 2)]
            draw(
                [
                    (u0 + 5 * cos(q), b * (0.232 * j + 0.13 * sin(q)))
                    for q in np.linspace(-1.5, 1.5, 7)
                ],
                (255, 213, 125) if (i + j) % 4 else milk,
                1,
            )
    draw(edge(-1), mix(gold, milk, lit_by), 2 + round(2 * lit_by))
    draw(edge(1), milk, 2)
    fin(62, 10, 103, 65 + 16 * sin(5 * t), -11, (207, 57, 27))
    draw(
        [(45 + 11 * sin(q), q * 25) for q in np.linspace(-1.2, 1.2, 21)],
        (146, 50, 28),
        2,
    )
    for rr, col in [(10, milk), (8, (130, 44, 20)), (6, (15, 20, 35))]:
        dot(a, *P(24, -7), rr * size, col)
    dot(a, *P(22, -9), 2.45 * size, milk)
    for side in (-1, 1):
        draw(
            [
                (
                    q * 94,
                    4
                    + side * (25 * sin(q * 2.5) + q * 22 + q * 7 * cos(t * 4 + q * 6)),
                )
                for q in np.linspace(0, 1, 40)
            ],
            milk,
            1,
        )
        draw(
            [
                (
                    221 + i,
                    side * (11 + i * 0.39 + 18 * sin(0.028 * i + t * 3) * i / 160),
                )
                for i in range(0, 191, 3)
            ],
            gold,
            1,
        )
    return P(225)


def ripple(a, t, x):
    if not 0 <= t < 2.6:
        return
    for j in range(5):
        b = t - j * 0.096
        if 0 < b < 1.68:
            r = 12 + 134 * b**0.72
            c.ellipse(
                a,
                pt(x, L),
                (round(r), round(r * 0.152)),
                0,
                0,
                360,
                mix((23, 68, 78), milk, exp(-1.5 * b)),
                1,
                AA,
            )
    for f, v, p, q in stars:
        elapsed = t - 0.25 * f
        if elapsed < 0:
            continue
        j = L - 350 * v * elapsed + 370 * elapsed**2
        if j < L:
            dot(
                a,
                x + elapsed * (p - 0.5) * 390,
                j,
                2 * q,
                milk if p > 0.35 else (125, 214, 221),
            )


def lights(a, t):
    for i, (f, v, p, q) in enumerate(stars[:72]):
        b = t - 2.2 * p
        if b < 0:
            continue
        r = 2 + 8 * q**3
        x = W * f + 23 * sin(i + b)
        y = L - b * (34 + 10 * r + v * 27)
        if y < 0:
            continue
        glow(a, x, y, r * 5, (65, 24, 3))
        c.ellipse(a, pt(x, y), pt(0.81 * r, r * 1.24), 0, 0, 360, (255, 99, 38), -1, AA)
        dot(a, x, y + r * 0.3, r * 0.61, milk)
        path(a, [(x - 0.55 * r, y + r), (x + 0.55 * r, y + r)], (118, 38, 16), 1)
        path(a, [(x, y + r), (x, y + r * 1.8)], gold)


def finish(a, s, cx, cy):
    small = c.resize(a, (320, 180), interpolation=c.INTER_AREA)
    bloom = c.GaussianBlur(c.subtract(small, (153, 149, 129)), (19, 19), 4)
    a = c.addWeighted(a, 1, c.resize(bloom, (W, H)), 0.78, 0)
    cx = max(W * 0.5 / s, min(W - W * 0.5 / s, cx))
    cy = max(H * 0.5 / s, min(H - H * 0.5 / s, cy))
    a = c.warpAffine(
        a,
        np.array([[s, 0, W / 2 - s * cx], [0, s, H / 2 - s * cy]]),
        (W, H),
        flags=c.INTER_CUBIC,
        borderMode=c.BORDER_REPLICATE,
    )
    return c.add(a, c.merge([grain] * 3), dtype=c.CV_8U)
