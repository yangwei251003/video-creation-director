import numpy as np, scipy.signal as sig, scipy.io.wavfile as wav

sr = 48000
pi = np.pi


def put(t, v, p=0):
    i = int(round(t * sr))
    v = v[: N - i]
    if i >= N:
        return
    out[i : i + len(v)] += v[:, None] * np.sqrt([1 - p, 1 + p])


def grid(d):
    return np.arange(round(d * sr)) / sr


def gust(t, d, lo, hi, vol, p=0, attack=0.4):
    u = grid(d)
    v = sig.sosfilt(
        sig.butter(3, [lo, hi], fs=sr, btype="band", output="sos"),
        rng.normal(size=len(u)),
    )
    put(
        t,
        v
        / np.std(v)
        * vol
        * np.minimum(1, u / (attack * d)) ** 1.5
        * np.minimum(1, (d - u) / (d * (1 - attack))) ** 1.8,
        p,
    )


def drop(t, f, vol, p):
    u = grid(0.15)
    put(
        t,
        np.sin(2 * pi * f * u * (1 + u * 1.45))
        * np.exp(-u * 30)
        * (1 - np.exp(-u * 1300))
        * vol,
        p,
    )


def water(t, p, gain):
    gust(t, 0.89, 620, 4300, 0.031 * gain, p, 0.086)
    gust(t, 1.45, 172, 890, 0.042 * gain, p, 0.11)
    for j in range(68):
        i = rng.random() ** 2
        drop(
            t + 0.02 + i,
            rng.uniform(350, 1620),
            gain * rng.uniform(0.012, 0.037) * (1 - i) ** 0.72,
            p + rng.uniform(-0.25, 0.25),
        )


def crystal(t, f, gain, p):
    u = grid(3.7)
    for ratio, a, dt in [
        (1, 1, 0.88),
        (2.004, 0.32, 0.75),
        (2.75, 0.16, 0.55),
        (4.17, 0.09, 0.4),
        (5.41, 0.06, 0.22),
    ]:
        put(
            t,
            np.sin(2 * pi * f * ratio * u)
            * a
            * gain
            * 0.64
            * np.exp(-u / dt)
            * (1 - np.exp(-u * 800)),
            p,
        )


def pulse(t):
    u = grid(2.35)
    put(
        t,
        np.sin(pi * 2 * (u * 54 - 2.9 * np.exp(-16 * u)))
        * 0.34
        * np.exp(-u * 2.4)
        * (1 - np.exp(-u * 230)),
    )
    crystal(t, 392, 0.157, 0)
    crystal(t + 0.024, 587, 0.078, 0.28)
    gust(t, 1.85, 850, 7000, 0.041, 0, 0.028)


def lantern(t):
    for j in range(13):
        crystal(
            t + j * 0.109 + rng.uniform(0, 0.07),
            rng.choice([784, 880, 988, 1174, 1318, 1568]),
            0.025,
            rng.uniform(-0.76, 0.76),
        )


def synth(clock, folder):
    global rng, N, out
    rng = np.random.default_rng(731)
    N = clock.sample("end")
    out = np.zeros((N, 2))
    at = clock.seconds
    D = at("end")
    for side in (-0.65, 0.65):
        gust(0, D, 90, 410, 0.012, side, 0.67)
        gust(0, D, 1630, 6100, 0.002, side, 0.23)
    ambient = out.copy()
    out *= 0

    def motif(t, p, g):
        for i, freq in enumerate((784, 1174, 1568)):
            crystal(t + 0.124 * i, freq, g / (1 + 0.43 * i), p)

    motif(0, 0, 0.084)
    gust(at("fall"), at("touch") - at("fall"), 310, 1990, 0.044, -0.28, 0.81)
    water(at("touch"), -0.48, 0.69)
    drop(at("lift"), 493, 0.104, -0.41)
    gust(at("lift"), at("miss") - at("lift"), 160, 690, 0.041, -0.33, 0.34)
    crystal(at("peak"), 784, 0.057, -0.2)
    water(at("miss"), -0.25, 0.84)
    for i in range(12):
        t = at("help") + (at("jump") - at("help")) * (i / 12) ** 0.74
        drop(t, 510 + 74 * i, 0.025, (-1) ** i * (0.75 - i * 0.045))
    water(at("jump"), -0.15, 0.54)
    gust(at("jump"), at("hit") - at("jump"), 190, 1350, 0.042, -0.1, 0.34)
    gust(at("climb"), at("hit") - at("climb"), 75, 350, 0.051, 0, 0.79)
    pulse(at("hit"))
    motif(at("hit"), 0, 0.089)
    gust(at("wide"), 1.2, 104, 740, 0.042, 0.1, 0.11)
    gust(at("turn"), at("return") - at("turn"), 136, 1700, 0.04, 0.39, 0.86)
    water(at("return"), 0.5, 0.88)
    lantern(at("lantern"))
    motif(at("lantern") + 0.86, -0.31, 0.041)
    # same attenuation across stems keeps the mix reconstructible
    scale = 0.56 / max(np.max(abs(out + ambient)), 0.001)
    tail = min(N, int(0.65 * sr))
    for name, buf in [("air", ambient), ("actions", out), ("sfx", out + ambient)]:
        buf = buf.copy() * scale
        buf[-tail:] *= np.linspace(1, 0, tail)[:, None] ** 1.7
        wav.write(folder / (name + ".wav"), sr, np.round(buf * 32767).astype("int16"))
