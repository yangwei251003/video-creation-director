"""Offline motion and sound triage. Never infers aesthetic quality or human review."""

import argparse, hashlib, json, subprocess
from pathlib import Path
import cv2 as cv
import numpy as np
from scipy.io import wavfile


def digest(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def scan(movie, trace, stem=None):
    v = cv.VideoCapture(str(movie))
    if not v.isOpened():
        raise ValueError("unreadable film")
    fps = v.get(cv.CAP_PROP_FPS)
    W = v.get(cv.CAP_PROP_FRAME_WIDTH)
    H = v.get(cv.CAP_PROP_FRAME_HEIGHT)
    if not fps > 0:
        raise ValueError("fps")
    errors = []
    flags = []
    reports = []
    focus = {i: (x, y) for i, x, y in trace.get("focus", [])}

    def flag(i, kind, detail):
        flags.append(
            dict(
                frame=i,
                kind=kind,
                detail=str(detail),
                range=[max(0, i - round(fps / 2)), i + round(fps / 2) + 1],
            )
        )

    if digest(movie) != trace["movie_sha256"]:
        errors.append("stale trace")
    if abs(fps - trace["fps"]) > 0.01:
        errors.append("fps mismatch")
    cuts = set(trace["cuts"])
    luma = []
    hashes = []
    previews = []
    flow = []
    diff = []
    prev = None
    hold = 0
    away = 0
    i = 0
    while True:
        ok, a = v.read()
        if not ok:
            break
        gray = cv.resize(
            cv.cvtColor(a, cv.COLOR_BGR2GRAY), (160, 90), interpolation=cv.INTER_AREA
        )
        luma.append(float(gray.mean()))
        if gray.max() < 8:
            flag(i, "black", "near black")
        thumb = cv.resize(gray, (17, 16), interpolation=cv.INTER_AREA)
        previews.append(cv.resize(gray, (48, 27), interpolation=cv.INTER_AREA))
        hashes.append(
            int.from_bytes(np.packbits(thumb[:, 1:] > thumb[:, :-1]).tobytes(), "big")
        )
        if prev is not None:
            delta = float(cv.absdiff(gray, prev).mean())
            diff.append(delta)
            hold = hold + 1 if delta < 0.48 and i not in cuts else 0
            if hold == round(0.5 * fps):
                flag(i, "hold", "inspect near-still interval")
            if i not in cuts:
                field = cv.calcOpticalFlowFarneback(
                    prev, gray, None, 0.5, 3, 15, 2, 5, 1.1, 0
                )
                flow.append(
                    (
                        i,
                        float(
                            np.percentile(np.hypot(field[:, :, 0], field[:, :, 1]), 97)
                        ),
                    )
                )
                if delta > 32:
                    flag(i, "cut?", round(delta, 2))
                if (
                    len(luma) >= 3
                    and abs(luma[-1] - luma[-2]) > 26
                    and (luma[-1] - luma[-2]) * (luma[-2] - luma[-3]) < -530
                    and i - 1 not in cuts
                ):
                    flag(i, "flash", "abrupt reversal")
        if i in focus:
            x, y = focus[i]
            if not (0 <= x < W and 0 <= y < H):
                errors.append(f"focus out of frame {i}")
            if (
                i - 1 in focus
                and i not in cuts
                and np.hypot(x - focus[i - 1][0], y - focus[i - 1][1]) > 0.09 * W
            ):
                flag(i, "anchor jump", "tracked point moved >9% width")
            col, row = round(x * 160 / W), round(y * 90 / H)
            window = gray[max(0, row - 10) : row + 11, max(0, col - 12) : col + 13]
            away = (
                away + 1
                if window.size
                and np.percentile(window, 95) + 45 < np.percentile(gray, 99)
                else 0
            )
            if away == round(0.4 * fps):
                flag(i, "focus", "brighter competing region; inspect composition")
        prev = gray
        i += 1
    v.release()
    if i != trace["frames"] or i < 2:
        errors.append("frame count")
    if not all(0 <= f < i for f in [*cuts, *focus]):
        errors.append("outside trace")
    for item in trace.get("boxes", []):
        l, t, r, b = item["box"]
        if not (0 <= l < r <= W and 0 <= t < b <= H):
            flag(item["frame"], "crop", item.get("id", "subject"))
    for e in trace.get("contacts", []):
        gap = float(np.linalg.norm(np.array(e["actual"]) - np.array(e["target"])))
        reports.append([e["event"], gap])
        if (
            not np.isfinite(gap)
            or gap > e["tolerance"]
            or e["frame"] != trace["beats"][e["event"]]
        ):
            errors.append("contact " + e["event"])
    if flow:
        ceiling = max(6, np.median([x for _, x in flow]) * 4)
        for frame, value in flow:
            if value > ceiling:
                flag(frame, "flow spike", round(value, 1))
    # Consecutive signatures separated in time. A candidate still needs viewing.
    span = max(4, round(fps * 0.5))
    seen = {}
    for j in range(len(hashes) - span + 1):
        key = hashes[j] >> 224
        for k in seen.get(key, [])[-30:]:
            if (
                j - k >= span
                and max(
                    (hashes[k + t] ^ hashes[j + t]).bit_count() for t in range(span)
                )
                <= 12
            ):
                # A similar static background is insufficient. Compare the changing region too.
                residual = max(
                    float(
                        np.percentile(
                            cv.absdiff(previews[j + n], previews[k + n]), 99.5
                        )
                    )
                    for n in (0, span // 2, span - 1)
                )
                if residual > 12:
                    continue
                flag(j, "repeat?", k)
                break
        seen.setdefault(key, []).append(j)
    audio = []
    if stem is not None:
        sr, ref = wavfile.read(stem)
        if sr != 48000 or len(ref) != round(i * sr / fps):
            errors.append("stem length/rate")
        pcm = np.frombuffer(
            subprocess.check_output(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-i",
                    str(movie),
                    "-map",
                    "0:a:0",
                    "-ar",
                    "48000",
                    "-ac",
                    "1",
                    "-f",
                    "f32le",
                    "-",
                ]
            ),
            np.float32,
        )
        if (
            len(pcm) < round(i * 48000 / fps) - 1024
            or not np.isfinite(pcm).all()
            or np.max(abs(pcm), initial=0) < 1e-5
        ):
            errors.append("missing, short or silent output")
        if np.max(abs(pcm), initial=0) >= 1:
            flag(0, "peak", "check headroom")
        # Isolate increases vs. local bed in 5 ms bins, keep ambiguous onsets unverified.
        for event in trace.get("audio_events", []):
            f = trace["beats"][event]
            mid = round(f * 48000 / fps)
            start = mid - 5760
            if start < 0 or mid + 5760 > len(pcm):
                audio.append([event, None])
                flag(f, "onset?", event)
                continue
            env = np.sqrt(
                np.mean(pcm[start : mid + 5760].reshape(-1, 240) ** 2, axis=1)
            )
            base = np.median(env[:10])
            thr = max(0.001, base * 1.65, base + 0.18 * (env.max() - base))
            indices = np.flatnonzero((env[:-1] > thr) & (env[1:] > thr))
            offset = round((int(indices[0]) - 24) / 200, 4) if len(indices) else None
            audio.append([event, offset])
            if offset is None or abs(offset) > 1 / fps:
                flag(f, "onset?", event)
    merged = []
    for row in sorted(flags, key=lambda x: (x["kind"], x["frame"])):
        if (
            merged
            and row["kind"] in ("repeat?", "flow spike", "crop", "black")
            and row["kind"] == merged[-1]["kind"]
            and row["range"][0] < merged[-1]["range"][1]
        ):
            merged[-1]["range"][1] = row["range"][1]
            merged[-1].setdefault("related", []).append([row["frame"], row["detail"]])
        else:
            merged.append(row)
    flags = sorted(merged, key=lambda x: x["frame"])
    for f in flags:
        f["range"][1] = min(i, f["range"][1])
    return dict(
        status="FAIL" if errors else "INSPECT" if flags else "SCREENED_ONLY",
        frames=i,
        fps=fps,
        errors=errors,
        flags=flags,
        contacts=reports,
        onset_estimates_seconds=audio,
        flow_pairs=len(flow),
        fingerprinted_frames=len(hashes),
        declared_cuts=sorted(cuts),
        coverage={
            "focus_points": len(focus),
            "boxes": len(trace.get("boxes", [])),
            "audio": stem is not None,
        },
        notice="Heuristic flags only. Empty tracks are untested. No human review inferred.",
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("movie", type=Path)
    p.add_argument("trace", type=Path)
    p.add_argument("--stem", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    trace = json.loads(a.trace.read_text(encoding="utf-8-sig"))
    report = scan(a.movie, trace, a.stem)
    report["inputs"] = [
        dict(file=str(path.resolve()), sha256=digest(path))
        for path in [a.movie, a.trace, a.stem]
        if path
    ]
    a.out.write_text(json.dumps(report, indent=2), encoding="utf8")
    print(report["status"], report["errors"], len(report["flags"]), "flags")
    return int(bool(report["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
