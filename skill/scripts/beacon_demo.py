"""A fixed 12-second delivery. Move a decision, protect the flight and ending."""

import argparse, csv, json, hashlib, subprocess
from pathlib import Path
from math import pi, sin, cos
import numpy as np
import cv2 as cv
from scipy.io import wavfile
from director_clock import Clock, arc, ease, clip
from moonwake import score as s
from moonwake.world import poly, path, dot, glow, spark, ring, pt, grain

W, H = 1280, 720
heart = (456, 391)
lamp = (1014, 211)
ink = (6, 17, 40)
gold = (255, 210, 125)
white = (255, 251, 221)


def plan(delay):
    return Clock(
        24,
        (
            ("start", 0),
            ("step", 42),
            ("look", 84),
            ("guard", 120),
            ("release", 180),
            ("light", 216),
            ("reply", 242),
            ("end", 288),
        ),
    ).hold("release", delay, minimum_tail=24)


rng = np.random.default_rng(321)
stars = rng.random((390, 4))


def paint():
    y, x = np.mgrid[0:H, 0:W]
    mist = sum(
        cv.resize(rng.normal(size=(i, 2 * i)), (W, H), interpolation=cv.INTER_CUBIC)
        * (0.71**j)
        for j, i in enumerate([6, 13, 24, 59, 104])
    )
    a = np.stack(
        [
            np.interp(y, [0, 256, 430, 459, 720], ch)
            for ch in [
                (6, 54, 204, 21, 4),
                (13, 69, 138, 70, 15),
                (45, 128, 130, 104, 42),
            ]
        ],
        axis=-1,
    )
    a += mist[:, :, None] * [3, 5, 7]
    a += np.exp(-((x - 1030) ** 2 + (y - 413) ** 2) / 81000)[:, :, None] * [48, 29, 5]
    a = np.uint8(np.clip(a, 0, 255))
    for u, v, p, q in stars:
        dot(a, u * W, v * 310, q * 0.73, (146, 185, 202))
    for j in range(3):
        p = [
            (
                i,
                451
                - abs(46 * sin(i / 138 + j * 12) + 29 * cos(i / 78 + j))
                + j * 12
                + 7 * sin(i / 16),
            )
            for i in range(-10, 1301, 6)
        ]
        poly(
            a,
            p + [(1300, 484), (-10, 484)],
            [(92, 87, 125), (51, 63, 102), (19, 41, 73)][j],
        )
    poly(
        a,
        [
            (713, 513),
            (833, 484),
            (931, 391),
            (1050, 381),
            (1111, 440),
            (1153, 429),
            (1280, 508),
        ],
        ink,
    )
    poly(a, [(962, 409), (989, 231), (1039, 231), (1068, 409)], (213, 191, 174))
    poly(a, [(1006, 234), (1039, 231), (1068, 409), (1011, 409)], (48, 59, 93))
    poly(a, [(962, 409), (989, 231), (997, 231), (986, 409)], (238, 184, 131))
    for dy in [270, 323, 376]:
        cv.rectangle(a, (1016, dy), (1024, dy + 16), ink, -1)
    cv.rectangle(a, (982, 185), (1046, 237), ink, -1)
    cv.rectangle(a, (988, 192), (1040, 226), (54, 92, 132), -1)
    poly(a, [(969, 186), (1014, 151), (1059, 186)], ink)
    path(a, [(1014, 161), (1014, 132)], ink, 3)
    dot(a, 1014, 132, 3, gold)
    for y0 in [225, 239]:
        path(a, [(966, y0), (1062, y0)], ink, 4)
    for i in range(966, 1063, 12):
        path(a, [(i, 225), (i, 240)], ink, 2)
    for j in range(3):
        off = j * 58
        poly(
            a,
            [
                (-10, 436 + off),
                (180, 482 + off),
                (438, 507 + off),
                (548, 507 + off),
                (594, 540 + off),
                (539, 560 + off),
                (491, 655 + off),
                (380, 720),
                (0, 720),
            ],
            [(50, 65, 98), (22, 40, 67), ink][j],
        )
    for i in range(75):
        x = i * 5
        y = 439 + min(x, 183) * 0.24 + max(0, x - 183) * 0.12
        path(a, [(x, y + 12), (x - 5, y - 12 * (1 + sin(i * 13)))], (20, 48, 73), 2)
    return a


bg = paint()


def draw(c, f, boxes=None):
    a = bg.copy()
    t = f / c.fps
    q = ease(c.phase(f, "light", "reply"))
    for i, (u, v, j, p) in enumerate(stars):
        if i % 8 == 0:
            spark(a, u * W, v * 312, 4 * (1 + sin(t * 2 + i)), (191, 217, 226))
        x = u * W + 9 * sin(i + t)
        y = 512 + 210 * v
        if x > 542:
            path(
                a,
                [(x, y), (x + 5 + 26 * p, y)],
                (33 + int(70 * j), 87 + int(25 * j), 123),
            )
    for i in range(48):
        x = (37 * i + 19 * t) % 1320
        path(
            a, [(x, 323 + i * 3), (x + 39 + 23 * cos(i), 323 + i * 3)], (150, 123, 149)
        )
    if f >= c["light"]:
        h = (f - c["light"]) / 24
        u = ease(c.phase(f, "light", "reply"))
        ray = a.copy()
        poly(ray, [lamp, (-50, -213 + 615 * u), (-50, 82 + 615 * u)], (255, 202, 133))
        a = cv.addWeighted(a, 1 - 0.31 * u, ray, 0.31 * u, 0)
        glow(a, *lamp, 212, (145, 95, 22))
        dot(a, *lamp, 15, white)
        spark(a, *lamp, 51, gold)
        if h < 1.3:
            ring(a, *lamp, 18 + 195 * h, (244, 207, 153))
        for i in range(36):
            y = 519 + i * 5
            x = 1014 + sin(i * 4 + t * 4) * (i + 3) * 2
            path(a, [(x - 11, y), (x + 11, y)], gold, 1)
    # Plant the supporting foot, transfer the weight, then move the other foot.
    u = clip(f / c["look"])
    g = 6 * u
    phase = g % 1
    guard = ease(c.phase(f, "look", "guard")) * (
        1 - ease(c.phase(f, "guard", "release")) ** 4
    )
    x = 234 + 180 * u
    y = 394 - 9 * sin(pi * phase) ** 2 + 13 * guard
    for j in [0, 1]:
        start = 2 * ((int(g) - j) // 2) + j
        xf = 234 + 30 * (start + 1)
        if start == int(g):
            xf += 60 * ease(phase) - 60
        yf = min(507, 482 + (xf - 180) * 25 / 258) - 17 * sin(phase * pi) ** 2 * (
            start == int(g)
        )
        path(
            a,
            [(x - 10, y + 47), ((x + xf) / 2 - 10, y + 79), (xf, yf), (xf + 17, yf)],
            (134, 198, 211),
            4,
        )

    def P(xx, yy):
        return (x + xx, y + yy)

    outline = []

    def gem(p, col):
        outline.extend(p)
        poly(a, p, col)
        path(a, p, (166, 229, 240), 1, True)

    for j in range(3):
        gem(
            [P(-51, 20), P(-190 - j * 13, 46 + j * 21), P(-48, 49 + j * 7)],
            [(51, 126, 165), (27, 70, 109), (106, 187, 208)][j],
        )
    body = [P(-125, -24), P(-31, -55), P(46, -62), P(91, -17), P(40, 65), P(-45, 64)]
    for j, col in enumerate(
        [
            (99, 180, 205),
            (158, 219, 226),
            (192, 238, 232),
            (72, 144, 180),
            (29, 77, 119),
            (63, 126, 158),
        ]
    ):
        gem([body[j], body[(j + 1) % 6], P(-3, 14)], col)
    echo = ease(c.phase(f, "reply", "end"))
    head = (
        -15 * echo + 16 * guard + 6 * sin(t * 3) - 12 * ease(c.phase(f, "step", "look"))
    )

    def D(i, j):
        return P(i, j + head)

    gem([P(1, -34), D(50, -125), D(84, -100), P(88, -12)], (124, 203, 219))
    gem(
        [D(36, -89), D(50, -125), D(98, -131), D(131, -102), D(100, -66)],
        (186, 230, 236),
    )
    gem([D(121, -108), D(170, -88), D(119, -86)], (254, 187, 96))
    dot(a, *D(98, -104), 8, ink)
    dot(a, *D(101, -106), 3, white)
    radius = 17 + 2 * sin(t * 6)
    if f < c["release"]:
        px, py = P(42, -3)
    else:
        px, py = arc(c.phase(f, "release", "light"), heart, lamp, 171)
    ring(a, *P(42, -3), 23, (37, 91, 122), 3)
    if f < c["light"]:
        for k in range(1, 28):
            if f - k * 0.5 >= c["release"]:
                dot(
                    a,
                    *arc(c.phase(f - k * 0.5, "release", "light"), heart, lamp, 171),
                    5 - k * 0.16,
                    gold,
                )
        glow(a, px, py, 108, (175, 92, 21))
        dot(a, px, py, radius, white)
        spark(a, px, py, 37, gold)
    spread = ease(c.phase(f, "guard", "release")) ** 3 * (
        1 - 0.92 * ease(c.phase(f, "light", "reply"))
    )
    for j in range(7):
        angle = (
            2.74
            + j * 0.11
            + 1.33 * spread
            + 0.64 * echo
            - 0.75 * guard
            + 0.034 * sin(3 * t - j * 0.23)
        )
        dist = 120 + 14 * j
        tip = P(-2 + dist * cos(angle), -16 + dist * sin(angle))
        gem(
            [P(2 + 55 * guard, -29), tip, P(-25 + 46 * guard, 35 - j * 4)],
            (29 + 15 * j, 94 + 15 * j, 145 + 13 * j),
        )
    if q > 0:
        glow(a, *P(42, -3), 124, (int(140 * q), int(65 * q), 6))
        spark(a, *P(42, -3), (18 + 25 * echo) * q, white)
        if echo > 0:
            for j in range(9):
                b = clip(1.5 * echo - j / 16)
                if b > 0:
                    xi, yi = P(
                        42 + b * (245 + 8 * j), -3 - 128 * sin(pi * b) - j * 11 * b
                    )
                    spark(a, xi, yi, 8 * sin(pi * b), gold)
            ring(a, *P(42, -3), 24 + 32 * echo, gold)
    for i in range(22):
        y = (41 * i + 13 * t) % 720
        x = (i * 133 + 27 * t) % 1280
        dot(a, x, y, 1, (232, 185, 134))
    # Tighten on the folded wing, restore the two-shot before transfer.
    amount = ease(c.phase(f, "step", "guard")) * (
        1 - ease(c.phase(f, "guard", "release"))
    )
    z = 1 + 0.83 * amount
    tx, ty = -138 * amount, -332 * amount
    if amount:
        a = cv.warpAffine(
            a, np.float32([[z, 0, tx], [0, z, ty]]), (W, H), flags=cv.INTER_CUBIC
        )
    if boxes is not None:
        pts = np.asarray(outline) * z + [tx, ty]
        boxes.append(
            dict(
                id="glass silhouette",
                frame=f,
                box=np.r_[pts.min(axis=0), pts.max(axis=0)].tolist(),
            )
        )
    return cv.add(a, cv.merge([grain] * 3), dtype=cv.CV_8U)


def render(folder, delay):
    c = plan(delay)
    folder.mkdir(parents=True, exist_ok=True)
    s.rng = np.random.default_rng(123)
    s.N = c.sample("end")
    s.out = np.zeros((s.N, 2))
    s.gust(0, 12, 140, 920, 0.018, -0.2, 0.47)
    s.gust(0, 12, 93, 445, 0.018, 0.31, 0.78)
    bed = s.out.copy()
    s.out *= 0
    for i in range(6):
        s.drop((i + 1) * c.seconds("look") / 6, 520 + (i % 2) * 67, 0.037, -0.38)
    s.crystal(c.seconds("guard"), 660, 0.102, -0.38)
    s.gust(c.seconds("release") - 0.6, 1.66, 200, 2100, 0.052, 0, 0.38)
    s.crystal(c.seconds("release"), 990, 0.114, -0.24)
    s.pulse(c.seconds("light"))
    s.crystal(c.seconds("reply"), 660, 0.117, -0.3)
    fade = np.minimum(1, np.arange(s.N)[::-1] / 24000)
    scale = 0.55 / np.max(abs(bed + s.out))
    for name, buf in [("air", bed), ("actions", s.out), ("sfx", bed + s.out)]:
        wavfile.write(
            folder / (name + ".wav"),
            48000,
            (buf * fade[:, None] * scale * 32767).astype("int16"),
        )
    film = folder / "beacon.mp4"
    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            "1280x720",
            "-r",
            "24",
            "-i",
            "-",
            "-i",
            str(folder / "sfx.wav"),
            "-c:v",
            "libx264",
            "-threads",
            "4",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-c:a",
            "aac",
            "-b:a",
            "224k",
            str(film),
        ],
        stdin=subprocess.PIPE,
    )
    boxes = []
    for f in range(c.frames):
        proc.stdin.write(draw(c, f, boxes).tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("encoding")
    with (folder / "actions.csv").open("w", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(["event", "frame", "seconds", "sample"])
        for k, i in c.beats:
            writer.writerow([k, i, c.seconds(k), c.sample(k)])
    tr = dict(
        kind="procedural",
        boxes=boxes,
        movie_sha256=hashlib.sha256(film.read_bytes()).hexdigest(),
        frames=c.frames,
        fps=c.fps,
        cuts=[],
        beats=dict(c.beats),
        audio_events=["guard", "release", "light", "reply"],
        focus=[
            [i, *arc(c.phase(i, "release", "light"), heart, lamp, 171)]
            for i in range(c["release"], c["light"] + 1)
        ],
        contacts=[
            dict(
                event="light",
                frame=c["light"],
                target=lamp,
                actual=arc(c.phase(c["light"], "release", "light"), heart, lamp, 171),
                tolerance=1,
            )
        ],
    )
    (folder / "trace.json").write_text(json.dumps(tr, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--delay", type=int, default=12)
    a = p.parse_args()
    render(a.out, a.delay)
