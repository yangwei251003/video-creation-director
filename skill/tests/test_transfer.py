import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from beacon_demo import plan, draw


class Transfer(unittest.TestCase):
    def test_fix_length(self):
        for dt in [0, 12, -12]:
            clock = plan(dt)
            self.assertEqual(clock.frames, 288)
            self.assertEqual(clock["light"] - clock["release"], 36)
            self.assertEqual(clock["light"], 216 + dt)
            self.assertEqual(clock.sample("light"), 432000 + dt * 2000)
        with self.assertRaises(ValueError):
            plan(24)

    def test_cues(self):
        spec = {
            "cues": [
                dict(event="light", anchor_seconds=9),
                dict(event="light", offset_frames=-6),
                dict(anchor_seconds=3),
            ]
        }
        r = plan(12).bind(spec)
        self.assertEqual([i["anchor_seconds"] for i in r["cues"]], [9.5, 9.25, 3])
        self.assertEqual(spec["cues"][0]["anchor_seconds"], 9)

    def test_visibility(self):
        rows = []
        c = plan(12)
        for f in [0, 40, 84, 120, 149, 191, 206, 227, 254, 287]:
            draw(c, f, rows)
        self.assertEqual(len(rows), 10)
        for row in rows:
            l, t, r, b = row["box"]
            self.assertTrue(0 <= l < r <= 1280 and 0 <= t < b <= 720)
