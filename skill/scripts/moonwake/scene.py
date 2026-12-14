"""The lost moon. All consumer timings are obtained from a Clock."""

from math import sin, cos, pi, atan2, exp
import numpy as np
import cv2 as cv
from scipy.interpolate import PchipInterpolator
from director_clock import ease, clip, arc, project, palette
from . import world as w

L, X, Y = w.L, w.X, w.Y
gold, milk = w.gold, w.milk


def camera(clock, f):
    # Booms and pans follow the pearl. Only the transition into wide is a hard cut.
    keys = {
        "start": (658, 304, 1.28),
        "fall": (658, 304, 1.32),
        "touch": (351, 490, 1.8),
        "lift": (340, 488, 1.8),
        "peak": (387, 392, 1.55),
        "miss": (485, 490, 1.82),
        "help": (498, 490, 1.7),
        "jump": (532, 456, 1.46),
        "climb": (530, 353, 1.34),
        "hit": (574, 273, 1.56),
        "wide": (670, 308, 1.065),
        "turn": (819, 300, 1.25),
        "return": (898, 446, 1.5),
        "lantern": (890, 438, 1.49),
        "end": (640, 360, 1),
    }
    a, b, u = clock.interval(f)
    if b == "wide":
        return keys[a]
    return tuple(x + (y - x) * ease(u) for x, y in zip(keys[a], keys[b]))


def make_track(clock):
    nodes = {
        "start": (102, 940),
        "touch": (246, 614),
        "lift": (284, L),
        "peak": (395, 359),
        "miss": (500, L),
        "help": (518, 669),
        "jump": (500, L),
        "climb": (542, 332),
        "hit": (X, Y),
        "turn": (892, 263),
        "return": (997, L),
        "end": (1090, 1420),
    }
    return PchipInterpolator([clock[k] for k in nodes], list(nodes.values()))


def fish(clock, track, f):
    if clock["lift"] <= f <= clock["miss"]:
        # time-warp to place the apex on peak
        u = (
            0.5 * clock.phase(f, "lift", "peak")
            if f < clock["peak"]
            else 0.5 + 0.5 * clock.phase(f, "peak", "miss")
        )
        return np.array(arc(u, (284, L), (500, L), 177))
    return track(f)


def pearl(clock, f, fishpos):
    if f < clock["fall"]:
        return X, Y
    if f < clock["touch"]:
        u = clock.phase(f, "fall", "touch")
        return X + (284 - X) * u, Y + (L - Y) * u * u
    if f < clock["lift"]:
        return 284, L - 2
    if clock["miss"] <= f < clock["jump"]:
        return 500, L - 4 - 3 * sin(pi * clock.phase(f, "miss", "jump"))
    if f >= clock["hit"]:
        return X, Y
    return fishpos


def bows(a, t, cam):
    # Near silhouettes travel faster than the mountains. Project independently.
    for side, root in [(1, 45), (-1, 1260)]:
        x, y = project(root, 730, cam, 1.34)
        for j in range(19):
            height = 88 + (j * 57) % 120
            q = np.linspace(0, 1, 15)
            dx = (j * 39 % 208 - 92) + 9 * np.sin(t * 1.6 + j)
            stem = np.stack(
                [x + side * (dx * q**1.6 + j * 7 - 49), y - height * q], axis=1
            )
            w.path(a, stem, (4, 17, 31), 2)
            tip = stem[-1]
            vec = stem[-1] - stem[-2]
            w.path(a, [tip, tip + vec * 2.1], (26, 42, 51), 4)
            w.path(a, [tip + vec * 1.1, tip + vec * 2.1], (157, 106, 54), 1)


def gather(a, f, clock):
    u = clock.phase(f, "help", "jump")
    age = (f - clock["jump"]) / clock.fps
    if u <= 0 or age > 2.5:
        return
    for j, (v, p, q, h) in enumerate(w.stars):
        k = ease(u * 1.45 - 0.45 * p)
        angle = j * 2.4 + 2 * u
        r = (445 * v + 120) * (1 - k) + 30 + q * 64
        x = 500 + r * cos(angle) + 60 * max(0, age)
        y = L - 8 - abs(r * sin(angle)) * 0.45 - max(0, age) * (50 + v * 110)
        b = (0.7 + 0.3 * cos(7 * u + j)) * clip(u * 6) * clip(1 - age / 2.5)
        if b < 0.1:
            continue
        w.glow(a, x, y, 12 + q * 8, (int(10 * b), int(43 * b), int(39 * b)))
        w.spark(a, x, y, 6 * b, milk)


def draw(clock, f, track):
    t = f / clock.fps
    h = t - clock.seconds("hit")
    cam = camera(clock, f)
    x, y = fish(clock, track, f)
    dx, dy = fish(clock, track, f + 0.1) - fish(clock, track, f - 0.1)
    px, py = pearl(clock, f, (x, y))
    night = 1 - ease(clock.phase(f, "start", "touch"))
    a = w.heavens(t, h, (640 - cam[0]) * 0.105, 0.60 * night)
    # cool dusk deepens after the failed leap
    dusk = ease(clock.phase(f, "peak", "miss")) * (
        1 - ease(clock.phase(f, "help", "climb"))
    )
    a = cv.convertScaleAbs(a, alpha=1 - 0.30 * dusk)
    if clock["fall"] <= f < clock["touch"]:
        for j in range(1, 20):
            b = f - 0.31 * j
            if b >= clock["fall"]:
                w.dot(a, *pearl(clock, b, (x, y)), 3 - j * 0.12, gold)
    gather(a, f, clock)
    if clock["touch"] <= f < clock["end"]:
        size = 0.59 + 0.39 * ease(clock.phase(f, "help", "climb"))
        charge = exp(-(((f - clock["lift"]) / 5) ** 2)) + exp(
            -(((f - clock["jump"]) / 7) ** 2)
        )
        if clock["miss"] < f < clock["jump"]:
            if f < clock["help"]:
                y = L + float(f - clock["miss"]) * 21
                x = 500 + float(f - clock["miss"]) * 4
                dx, dy = 1, 3.35
            else:
                y = L + float(clock["jump"] - f) * 10
                x = 500 - float(clock["jump"] - f) * 1.3
                dx, dy = 1.3, -10
        if y < 1040:
            w.koi(a, t, x, y, atan2(dy, dx), size, charge, exp(-abs(h)))
            if 0 < h < 2:
                w.glow(
                    a, x - 45, y - 16, 128, (int(44 * exp(-h)), int(25 * exp(-h)), 2)
                )
    if h < 0.47:
        u = 1 - ease((h - 0.24) / 0.23)
        r = (10 + 1.6 * sin(t * 6) + 12 * ease(h / 0.22)) * u
        warm = palette(
            f,
            [
                (0, (110, 61, 13)),
                (clock["miss"], (69, 47, 8)),
                (clock["jump"], (23, 97, 128)),
                (clock["hit"], (127, 70, 22)),
            ],
        )
        w.glow(a, px, py, 58 + 2 * r, tuple(int(v * u) for v in warm))
        w.spark(a, px, py, r * 3, milk)
        w.dot(a, px, py, r, milk)
        w.ring(a, px, py, r + 4, gold)
    if 0 <= h < 2.8:
        for j in range(3):
            dt = h - j * 0.12
            if 0 < dt < 2.5:
                w.ring(a, X, Y, 4 + 447 * dt**0.83, gold if j else milk)
        for i, (v, p, q, z) in enumerate(w.stars):
            dt = h - 0.17 * p
            if dt < 0:
                continue
            r = (130 + 267 * q) * (1 - exp(-2 * dt)) + dt * 22
            xi = X + r * cos(i * 2.4)
            yi = Y + r * sin(i * 2.4) + 26 * dt * dt
            if yi < L:
                w.spark(a, xi, yi, (3 + 6 * v) * clip(1.35 - dt * 0.54), milk)
        w.glow(
            a,
            X,
            Y,
            542,
            (int(93 * exp(-3 * h)), int(65 * exp(-3 * h)), int(21 * exp(-3 * h))),
        )
    # Pulse travels from the landing point. Near lanterns rise first.
    arrival = t - clock.seconds("lantern")
    if arrival >= 0:
        w.lights(a, arrival * 1.53)
    w.lake(a, t)
    for key, lx in [("touch", 284), ("miss", 500), ("jump", 500), ("return", 997)]:
        w.ripple(a, t - clock.seconds(key), lx)
    cx, cy, s = cam
    img = w.finish(a, s, cx, cy)
    bows(img, t, cam)
    return img
