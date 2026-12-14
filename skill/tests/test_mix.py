from pathlib import Path
import sys, json, unittest, tempfile, shutil
from scipy.io import wavfile
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import audio_mix


@unittest.skipUnless(
    shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg needed"
)
class BoundedMix(unittest.TestCase):
    def test_silent_tail(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "clock.json").write_text(
                json.dumps(
                    dict(
                        fps=24,
                        beats=[
                            dict(id="zero", frame=0),
                            dict(id="hit", frame=12),
                            dict(id="end", frame=24),
                        ],
                    )
                )
            )
            x = np.zeros(24000, dtype=np.int16)
            x[12000] = 12000
            wavfile.write(d / "in.wav", 48000, x)
            cue = dict(
                track="sfx",
                id="ping",
                file="in.wav",
                event="hit",
                anchor_seconds=0.1,
                source_range=[0.24, 0.30],
                transient_offset=0.25,
            )
            r = audio_mix.render(
                dict(clock="clock.json", cues=[cue]),
                d,
                d / "out",
                shutil.which("ffmpeg"),
            )
            self.assertAlmostEqual(r["schedule"][0]["anchor_seconds"], 0.5)
            for n in ("sfx", "mix"):
                rate, y = wavfile.read(d / "out" / (n + ".wav"))
                self.assertEqual((rate, len(y)), (48000, 48000))
                self.assertLessEqual(abs(int(np.argmax(abs(y[:, 0]))) - 24000), 1)
