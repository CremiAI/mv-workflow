"""Shared cut-on-beat QA (packages/_shared/beat_cut_qa.py): on the beat PASSES, more than 1 frame off FAILS, long
shots are caught except the held shot, two panels in sync. Also detects cuts on a synthetic video (ffmpeg, 0 credits).

Run: python3 -m unittest discover -s tests -v
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "packages", "_shared"))
import beat_grid as L  # noqa: E402
import beat_cut_qa as Q  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None


def grid(bpm=100.0, seconds=20.0):
    period = 60 / bpm
    b = [round((0.25 + i * period) * 1000) for i in range(int(seconds / period))]
    return L.read_grid({"beats_ms": b, "downbeats_ms": b[::4], "duration_ms": int(seconds * 1000)})


class Evaluate(unittest.TestCase):
    def test_on_beat_passes(self):
        g = grid()
        result = Q.evaluate([0.85, 1.45, 2.65], g, t_start=0.25, t_end=3.25)
        self.assertTrue(result["passed"], result["reasons"])
        self.assertEqual(result["max_offset_ms"], 0.0)

    def test_24fps_frame_rounding_still_passes(self):
        result = Q.evaluate([0.8333, 2.0417], grid(), t_start=0.25, t_end=2.65)
        self.assertTrue(result["passed"])
        self.assertLessEqual(result["max_offset_ms"], 1000 / 48 + 0.1)

    def test_off_by_more_than_one_frame_fails(self):
        result = Q.evaluate([0.85, 1.51], grid())  # 1.51 is 60 ms off the 1.45 beat
        self.assertFalse(result["passed"])
        self.assertEqual(result["within"], 1)
        self.assertFalse(result["cuts"][1]["passed"])
        self.assertAlmostEqual(result["cuts"][1]["offset_ms"], 60.0, places=1)

    def test_long_shot_flagged_except_hold_shot(self):
        g = grid()
        result = Q.evaluate([0.85, 3.25], g, t_start=0.25, t_end=8.05)
        self.assertFalse(result["passed"])
        self.assertEqual([s["shot"] for s in result["long_shots"]], [2, 3])
        result = Q.evaluate([0.85, 2.05], g, t_start=0.25, t_end=8.05, hold={2})
        self.assertTrue(result["passed"], result["reasons"])

    def test_no_cuts_fails(self):
        self.assertFalse(Q.evaluate([], grid())["passed"])

    def test_cut_sources(self):
        edl = {"segments": [{"t0": 1.45, "t1": 2}, {"t0": 0.25, "t1": 1.45}, {"t0": 2.0, "t1": 3}]}
        self.assertEqual(Q.cuts_from_edl(edl), [1.45, 2.0])
        res = {"events": [{"t": 1.0, "kind": "hard"}, {"t": 2.0, "kind": "flash"}, {"t": 3.0, "kind": "dissolve"}]}
        self.assertEqual(Q.cuts_from_measurement(res, t0=10), [11.0, 13.0])
        self.assertIn("PASS", Q.print_table(Q.evaluate([0.85], grid())))


class Sync(unittest.TestCase):
    def test_same_frame(self):
        self.assertTrue(Q.compare_sync([1.0, 2.0], [1.0, 2.0])["passed"])

    def test_unpaired_and_offset(self):
        result = Q.compare_sync([1.0, 2.5], [1.0, 2.0])
        self.assertFalse(result["passed"])
        self.assertEqual(result["unpaired_a"], [2.5])
        self.assertEqual(result["unpaired_b"], [2.0])


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
class MeasureVideoCuts(unittest.TestCase):
    def test_detects_color_cut_at_same_brightness(self):
        """Two shots with different colours but nearly the same brightness (red ↔ green) are still caught, on the right frame."""
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "v.mp4")
            fil = ("color=c=0xb03030:s=160x90:r=24:d=1[a];color=c=0x308a30:s=160x90:r=24:d=1[b];"
                   "color=c=0x3040b0:s=160x90:r=24:d=1[c];[a][b][c]concat=n=3:v=1[v]")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-filter_complex", fil, "-map", "[v]", "-pix_fmt",
                            "yuv420p", p], check=True)
            cuts = Q.measure_video_cuts(p, threshold=8, t0=5.0)
            self.assertEqual(len(cuts), 2, cuts)
            self.assertAlmostEqual(cuts[0], 6.0, delta=1 / 24 + 1e-6)
            self.assertAlmostEqual(cuts[1], 7.0, delta=1 / 24 + 1e-6)


if __name__ == "__main__":
    unittest.main()
