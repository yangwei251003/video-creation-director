"""Regression fixtures are synthetic. No ratings or viewing claims."""

import unittest, sys, shutil, tempfile, json, hashlib
from pathlib import Path
import numpy as np, cv2
from scipy.io import wavfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
from director_clock import Clock, arc, stretch, follow, settle, project, palette
import check_visuals, check_review, check_procedural, motion_audit
from moonwake import scene, score

clock = Clock.load(root / "assets/moonwake.json")


class Story(unittest.TestCase):
    def test_order(self):
        for v in [(), (("a", 0), ("a", 1)), (("a", 0), ("b", 0)), (("a", 1), ("b", 2))]:
            with self.assertRaises(ValueError):
                Clock(24, v)
        with self.assertRaises(ValueError):
            clock.shift("hit", -50)

    def test_time(self):
        for dt in [-12, 0, 12]:
            a = clock.shift("hit", dt)
            self.assertEqual(a["hit"], 240 + dt)
            self.assertEqual(a["wide"] - a["hit"], 6)
            self.assertEqual(a["jump"], 159)
            self.assertEqual(a.sample("hit"), (240 + dt) * 2000)
            track = scene.make_track(a)
            for k, p in [
                ("jump", (500, 536)),
                ("hit", (658, 224)),
                ("return", (997, 536)),
            ]:
                np.testing.assert_allclose(scene.fish(a, track, a[k]), p)
            self.assertGreater(
                scene.camera(a, a["wide"] - 1)[2], scene.camera(a, a["wide"])[2]
            )

    def test_pose(self):
        self.assertAlmostEqual(arc(0.5, (0, 0), (2, 0), 4)[1], -4)
        self.assertAlmostEqual(np.prod(stretch(3)), 1)
        self.assertAlmostEqual(settle(3), 1)
        self.assertAlmostEqual(follow(2, 3, 0.1, lambda x: x), 1.7)
        self.assertGreater(
            project(100, 300, (760, 360, 1), 0.2)[0],
            project(100, 300, (760, 360, 1), 1)[0],
        )
        self.assertEqual(palette(2, [(1, (0,)), (3, (100,))]), (50,))

    def test_seek(self):
        c = clock.shift("hit", 12)
        t = scene.make_track(c)
        frame = scene.draw(c, c["hit"], t)
        scene.draw(c, c["return"], t)
        self.assertTrue(np.array_equal(frame, scene.draw(c, c["hit"], t)))

    def test_sound(self):
        c = clock.shift("hit", 12)
        with tempfile.TemporaryDirectory() as d:
            score.synth(c, Path(d))
            sr, s = wavfile.read(Path(d) / "sfx.wav")
            self.assertEqual(len(s), c.sample("end"))
            j = c.sample("hit")
            self.assertGreater(np.std(s[j : j + 2000]), np.std(s[j - 2000 : j]) * 2)
            self.assertTrue(np.max(abs(s)) < 32767)

    def test_no_empty_pass(self):
        m = {
            "schema_version": 2,
            "coverage": {
                "final_timeline_checked": True,
                "nested_media_checked": True,
                "visual_comparison_complete": True,
                "evidence": "SKILL.md",
            },
        }
        res = check_visuals.evaluate(
            m, root, shutil.which("ffmpeg"), root / "scripts/moonwake/scene.py"
        )
        self.assertEqual(res["status"], "UNVERIFIED")
        self.assertEqual(res["fingerprinted_uses"], 0)

    def test_no_unseen_score(self):
        review = json.loads(
            (root / "assets/review.example.json").read_text(encoding="utf-8-sig")
        )
        r = check_review.evaluate(review, root)
        self.assertEqual(r["status"], "INCOMPLETE")
        self.assertIsNone(r["total"])

    def test_procedural(self):
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            a = base / "audit.json"
            r = base / "record.json"
            a.write_text(
                '{"status":"SCREENED_ONLY","frames":10,"fingerprinted_frames":0}'
            )
            r.write_text('{"full_visual_review":true,"external_visual_clips":false}')
            self.assertEqual(check_procedural.evaluate(a, r)["status"], "UNVERIFIED")

    def test_screening(self):
        with tempfile.TemporaryDirectory() as td:
            v = Path(td) / "probe.avi"
            writer = cv2.VideoWriter(
                str(v), cv2.VideoWriter_fourcc(*"MJPG"), 24, (160, 90)
            )
            self.assertTrue(writer.isOpened())
            for i in range(36):
                writer.write(np.full((90, 160, 3), 230 if i == 20 else 30, np.uint8))
            writer.release()
            trace = dict(
                movie_sha256=hashlib.sha256(v.read_bytes()).hexdigest(),
                fps=24,
                frames=36,
                cuts=[],
                focus=[[0, 25, 12], [1, 90, 12]],
                boxes=[dict(frame=2, box=[-5, 0, 130, 88])],
                beats={"tip": 12},
                contacts=[
                    dict(
                        event="tip", frame=12, actual=[2, 8], target=[2, 3], tolerance=1
                    )
                ],
            )
            r = motion_audit.scan(v, trace)
            self.assertIn("contact tip", r["errors"])
            self.assertTrue(
                {"hold", "flash", "crop", "anchor jump", "repeat?", "cut?"}.issubset(
                    {x["kind"] for x in r["flags"]}
                )
            )
            trace.update(cuts=[20, 21], movie_sha256="stale")
            r = motion_audit.scan(v, trace)
            self.assertIn("stale trace", r["errors"])
            self.assertNotIn("cut?", {x["kind"] for x in r["flags"]})


if __name__ == "__main__":
    unittest.main()
