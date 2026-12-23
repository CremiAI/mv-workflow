"""Lip-sync offset measurement and its compensation in the edit (0.3.1): the measurement has the right sign and size,
assemble-mv.py delays the picture by exactly `lipsync_comp_ms`, a negative `in` is rejected.

Run: python3 -m unittest discover -s tests -v   (0 credits; the measurement part needs numpy, the assembly part needs
ffmpeg — skipped when missing)
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EDIT = os.path.join(REPO, ".claude", "skills", "mv-edit", "scripts")
try:
    import numpy as np
except ImportError:
    np = None


def load(path, name):
    sys.path.insert(0, os.path.dirname(path))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@unittest.skipIf(np is None, "needs numpy (the repo .venv)")
class LipsyncOffsetMath(unittest.TestCase):
    """Fake vocals = sung phrases of 0.6–1.8 s separated by silences; mouth = the same curve shifted by L ms, sampled at
    24 frames/s."""

    def setUp(self):
        self.T = load(os.path.join(EDIT, "_lipsync_offset_math.py"), "_lipsync_offset_math")
        rng = np.random.default_rng(7)
        n = 1400  # 14 s on the 10 ms grid
        x, t = np.zeros(n + 400), 0
        while t < len(x) - 200:
            on = int(rng.integers(60, 180))
            x[t:t + on] = 0.5 + 0.5 * rng.random(on)
            t += on + int(rng.integers(30, 90))
        self.voice, self.n = np.convolve(x, np.ones(5) / 5, "same"), n

    def measure_at(self, lag_ms):
        T, k = self.T, int(round(lag_ms / 10))
        # the mouth at t does what the voice does at t + lag (positive lag = mouth early)
        mouth_grid = self.voice[200 + k:200 + k + self.n]
        tf = np.arange(int(self.n * T.HOP * 24)) / 24
        gap = np.interp(tf, np.arange(self.n) * T.HOP, mouth_grid)
        m = T.mouth_on_grid(gap, 24.0, 0.0, self.n)
        v = T.env_on_grid(self.voice, 2.0, self.n)
        return T.measure(m, [v])

    def test_right_sign_and_size(self):
        for lag in (-300, 0, 464, 636, 900):
            r = self.measure_at(lag)
            self.assertAlmostEqual(r["phrase_ms"], lag, delta=25, msg=f"true offset {lag} ms")
            self.assertGreater(r["phrase_r"], 0.8)
            self.assertFalse(r["phrase_edge"])

    def test_two_sources_same_timeline(self):
        T = self.T
        r1 = self.measure_at(464)
        k = 46
        gap = np.interp(np.arange(int(self.n * T.HOP * 24)) / 24, np.arange(self.n) * T.HOP,
                        self.voice[200 + k:200 + k + self.n])
        m = T.mouth_on_grid(gap, 24.0, 0.0, self.n)
        v = T.env_on_grid(self.voice, 2.0, self.n)
        r2 = T.measure(m, [v, v * 0.5 + 0.01])  # a second source on the same timeline, different amplitude: same peak
        self.assertAlmostEqual(r1["phrase_ms"], r2["phrase_ms"], delta=5)


@unittest.skipIf(shutil.which("ffmpeg") is None, "needs ffmpeg")
class AssembleLipsyncComp(unittest.TestCase):
    """A clip black for 1 s then white: `lipsync_comp_ms` 500 ⇒ white shows at 1.5 s; a negative `in` is rejected."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.d, "clips"))
        os.makedirs(os.path.join(self.d, "edit"))
        ff = ["ffmpeg", "-v", "error", "-y"]
        subprocess.run(ff + ["-f", "lavfi", "-i", "color=black:s=64x36:r=24:d=1", "-f", "lavfi", "-i",
                             "color=white:s=64x36:r=24:d=3", "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0",
                             os.path.join(self.d, "clips", "S01.mp4")], check=True)
        subprocess.run(ff + ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "3", "-c:a", "pcm_s16le",
                             os.path.join(self.d, "song.wav")], check=True)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def assemble(self, seg):
        with open(os.path.join(self.d, "edit", "edl.json"), "w") as f:
            json.dump({"fps": 24, "audio": "song.wav", "transitions": [],
                       "segments": [dict({"id": "S01", "src": "clips/S01.mp4", "t0": 0.0, "t1": 3.0, "in": 0.0}, **seg)]}, f)
        return subprocess.run([sys.executable, "-I", os.path.join(EDIT, "assemble-mv.py"), "assemble", self.d,
                               "--size", "64x36"], capture_output=True, text=True)

    def first_white_frame(self):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(self.d, "edit", "assembled.mp4"), "-vf",
                              "scale=8:8,format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        frames = [raw[i:i + 64] for i in range(0, len(raw), 64)]
        return next(i for i, f in enumerate(frames) if sum(f) / 64 > 128)

    def test_delays_picture_by_measurement(self):
        r = self.assemble({})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        base = self.first_white_frame()
        self.assertEqual(self.assemble({"lipsync_comp_ms": 500}).returncode, 0)
        self.assertEqual(self.first_white_frame() - base, 12)  # 0.5 s × 24 frames
        self.assertEqual(self.assemble({"lipsync_comp_ms": -250}).returncode, 0)
        self.assertEqual(base - self.first_white_frame(), 6)

    def test_slice_holds_first_frame(self):
        """`slice` (the clip starts at the vocal entry, after the scene edge — NG5-01): the cut stays at t0, the gap holds
        the clip's first frame."""
        r = self.assemble({})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        base = self.first_white_frame()
        self.assertEqual(self.assemble({"slice": 0.5}).returncode, 0)
        self.assertEqual(self.first_white_frame() - base, 12)
        self.assertEqual(self.assemble({"slice": 0.5, "lipsync_comp_ms": 250}).returncode, 0)  # the safety net adds on top
        self.assertEqual(self.first_white_frame() - base, 18)

    def test_negative_in_rejected(self):
        r = self.assemble({"in": -0.5})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("lipsync_comp_ms", r.stderr)


if __name__ == "__main__":
    unittest.main()
