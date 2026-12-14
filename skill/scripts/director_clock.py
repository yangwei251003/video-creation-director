"""Integer frames, absolute audio samples, causal edits. No renderer dependency."""

from dataclasses import dataclass
from math import exp, sin, cos, pi
from fractions import Fraction
import json
from pathlib import Path


@dataclass(frozen=True)
class Clock:
    fps: int
    beats: tuple

    def __post_init__(self):
        if type(self.fps) != int or self.fps <= 0:
            raise ValueError("positive integer fps")
        labels = [k for k, _ in self.beats]
        if (
            len(set(labels)) != len(labels)
            or len(labels) < 2
            or not all(isinstance(k, str) and k.strip() for k in labels)
        ):
            raise ValueError("unique named beats")
        seq = [v for _, v in self.beats]
        if (
            seq[0] != 0
            or any(type(x) != int for x in seq)
            or any(a >= b for a, b in zip(seq, seq[1:]))
        ):
            raise ValueError("strictly increasing frames from 0")

    @classmethod
    def load(cls, path):
        record = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        return cls(record["fps"], tuple((b["id"], b["frame"]) for b in record["beats"]))

    def __getitem__(self, k):
        return dict(self.beats)[k]

    @property
    def frames(self):
        return self.beats[-1][1]

    def sample(self, k, sr=48000):
        return round(Fraction(self[k] * sr, self.fps))

    def seconds(self, k):
        return self[k] / self.fps

    def phase(self, frame, a, b):
        return clip((frame - self[a]) / (self[b] - self[a]))

    def shift(self, key, frames, ripple=True):
        anchor = self[key]
        return Clock(
            self.fps,
            tuple(
                (k, n + (frames if (k == key or (ripple and n > anchor)) else 0))
                for k, n in self.beats
            ),
        )

    def hold(self, key, frames, minimum_tail=1):
        """Move a beat and its dependents, consuming time only from the last hold."""
        if key == self.beats[-1][0] or minimum_tail < 1:
            raise ValueError("no tail to borrow")
        updated = self.shift(key, frames).shift(self.beats[-1][0], -frames)
        if updated.frames - updated.beats[-2][1] < minimum_tail:
            raise ValueError("protected ending")
        return updated

    def bind(self, spec):
        """Regenerate absolute audio anchors from event ids; never mutate the cue sheet."""
        cues = []
        for row in spec["cues"]:
            cue = dict(row)
            if "event" in cue:
                offset = cue.get("offset_frames", 0)
                if type(offset) != int:
                    raise ValueError("integer frame offset")
                cue["anchor_seconds"] = (self[cue["event"]] + offset) / self.fps
            cues.append(cue)
        return dict(
            spec, cues=cues, duration_seconds=self.frames / self.fps, fps=self.fps
        )

    def interval(self, frame):
        if not 0 <= frame < self.frames:
            raise IndexError(frame)
        for (a, i), (b, j) in zip(self.beats, self.beats[1:]):
            if frame < j:
                return a, b, (frame - i) / (j - i)


def clip(x):
    return max(0, min(1, x))


def ease(x):
    u = clip(x)
    return u * u * (3 - 2 * u)


def arc(u, start, end, height):
    u = clip(u)
    return (
        start[0] + (end[0] - start[0]) * u,
        start[1] + (end[1] - start[1]) * u - 4 * height * u * (1 - u),
    )


def settle(seconds, frequency=3, damping=7):
    t = max(0, seconds)
    w = 2 * pi * frequency
    return 1 - exp(-damping * t) * (cos(w * t) + damping / w * sin(w * t))


def stretch(speed, amount=0.12):
    x = 1 + amount * clip(abs(speed))
    return x, 1 / x


def follow(t, index, lag, sample):
    return sample(max(0, t - index * lag))


def project(x, y, camera, depth=1, center=(640, 360)):
    cx, cy, zoom = camera
    return tuple(
        c + (p - c - (v - c) * depth) * (1 + (zoom - 1) * depth)
        for p, v, c in zip((x, y), (cx, cy), center)
    )


def palette(t, stops):
    if t <= stops[0][0]:
        return stops[0][1]
    for (s, a), (e, b) in zip(stops, stops[1:]):
        if t <= e:
            q = ease((t - s) / (e - s))
            return tuple(round(x + (y - x) * q) for x, y in zip(a, b))
    return stops[-1][1]
