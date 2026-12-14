"""Generate the original short, a proof sheet or a repaired frame range."""

from pathlib import Path
import argparse, hashlib, json, subprocess, csv
import cv2 as cv
import numpy as np
from director_clock import Clock
from moonwake import scene, score

BASE = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--plan", type=Path, default=BASE / "assets/moonwake.json")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument(
        "--delay",
        type=int,
        default=0,
        help="frames inserted before hit, following beats move together",
    )
    p.add_argument("--proof", action="store_true")
    p.add_argument("--repair", nargs=2, type=int, metavar=("FIRST", "STOP"))
    args = p.parse_args()
    clock = Clock.load(args.plan).shift("hit", args.delay)
    out = args.out
    out.mkdir(exist_ok=True, parents=True)
    frames = out / "frames"
    track = scene.make_track(clock)
    actions = {
        b["id"]: b["action"]
        for b in json.loads(args.plan.read_text(encoding="utf-8-sig"))["beats"]
    }
    if args.proof:
        indices = [
            0,
            clock["touch"] - 5,
            clock["lift"] + 4,
            clock["peak"],
            clock["miss"] + 3,
            clock["jump"] - 5,
            clock["climb"],
            clock["hit"] - 1,
            clock["wide"] - 1,
            clock["wide"],
            clock["turn"],
            clock["return"],
            clock["lantern"] + 17,
            clock.frames - 1,
        ]
        panels = [
            cv.resize(
                scene.draw(clock, i, track), (480, 270), interpolation=cv.INTER_AREA
            )
            for i in indices
        ]
        sheet = np.vstack(
            [np.hstack(panels[i : i + 2]) for i in range(0, len(panels), 2)]
        )
        if not cv.imwrite(str(out / "proof.jpg"), sheet[:, :, ::-1]):
            raise OSError("proof write failed")
        return
    first, stop = args.repair or (0, clock.frames)
    if not 0 <= first < stop <= clock.frames:
        raise ValueError("invalid range")
    frames.mkdir(exist_ok=True)
    state = out / "cache.json"
    key = json.dumps([clock.fps, clock.beats])
    if args.repair and (not state.is_file() or state.read_text() != key):
        raise ValueError("clock changed or incomplete cache, render all")
    if state.is_file():
        state.unlink()
    for i in range(first, stop):
        frame = scene.draw(clock, i, track)
        if not cv.imwrite(
            str(frames / f"{i:05}.png"),
            frame[:, :, ::-1],
            [cv.IMWRITE_PNG_COMPRESSION, 1],
        ):
            raise OSError(i)
    if not all((frames / f"{i:05}.png").is_file() for i in range(clock.frames)):
        raise ValueError("incomplete frame cache")
    score.synth(clock, out)
    with (out / "actions.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["event", "frame", "seconds", "sample", "action"])
        for k, i in clock.beats:
            writer.writerow([k, i, i / clock.fps, clock.sample(k), actions[k]])
    movie = out / "moonwake.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-framerate",
            str(clock.fps),
            "-i",
            str(frames / "%05d.png"),
            "-i",
            str(out / "sfx.wav"),
            "-t",
            str(clock.frames / clock.fps),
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
            str(movie),
        ],
        check=True,
    )
    state.write_text(key)
    contacts = []
    for event, x, y in [
        ("lift", 284, scene.L),
        ("miss", 500, scene.L),
        ("jump", 500, scene.L),
        ("hit", scene.X, scene.Y),
        ("return", 997, scene.L),
    ]:
        contacts.append(
            dict(
                event=event,
                frame=clock[event],
                target=[x, y],
                actual=scene.fish(clock, track, clock[event]).tolist(),
                tolerance=2,
            )
        )
    points = []
    for i in range(clock["jump"], clock["return"] + 1):
        x, y = scene.fish(clock, track, i)
        cx, cy, s = scene.camera(clock, i)
        cx = np.clip(cx, 640 / s, 1280 - 640 / s)
        cy = np.clip(cy, 360 / s, 720 - 360 / s)
        points.append([i, 640 + (x - cx) * s, 360 + (y - cy) * s])
    info = dict(
        kind="procedural",
        fps=clock.fps,
        frames=clock.frames,
        cuts=[clock["wide"]],
        beats=dict(clock.beats),
        contacts=contacts,
        focus=points,
        audio_events=["touch", "lift", "miss", "jump", "hit", "return"],
        movie_sha256=hashlib.sha256(movie.read_bytes()).hexdigest(),
    )
    (out / "trace.json").write_text(json.dumps(info, indent=2))
    print("rendered", first, stop, "total", clock.frames, movie)


if __name__ == "__main__":
    main()
