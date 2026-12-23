"""dance-to-video package — BPM filter (% tolerance, half / double tempo), find + rank, joining segments on eight-count
boundaries, eight-counts from the beat grid, regression BPM. Standard library, 0 credits. The numpy/librosa part (tempo
from motion) runs with the package venv when present.
"""
import json
import os
import subprocess
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(REPO, "packages", "dance-to-video", "scripts")
sys.path.insert(0, SCRIPTS)
import _eight_count as D8  # noqa: E402
import _choreo_filter as L  # noqa: E402

VENV_PY = os.path.join(REPO, ".packages-venv", "dance-to-video", "bin", "python")


def m(id, bpm, length=20.0, people=1, energy=3, difficulty=2, styles=("hiphop",), risk="low", start=0.0, n_phrases=None, state="ready"):
    n_phrases = n_phrases if n_phrases is not None else int((length - start) // (480 / bpm))
    return {"id": id, "bpm": bpm, "duration_s": length, "dancers": people, "energy": energy, "difficulty": difficulty,
            "styles": list(styles), "risk": risk, "status": state, "eight_count": {"start_s": start, "n_phrases": n_phrases}}


class MatchBpm(unittest.TestCase):
    def test_equal_half_double(self):
        self.assertEqual(L.match_bpm(128, 128)["factor"], 1.0)
        k = L.match_bpm(64, 128)
        self.assertEqual((k["factor"], k["bpm_converted"], k["speed"]), (2.0, 128.0, 1.0))
        self.assertEqual(L.match_bpm(256, 128)["factor"], 0.5)

    def test_tolerance_percent_and_speed(self):
        k = L.match_bpm(123, 128, tolerance_pct=4)          # 3.9 % off
        self.assertAlmostEqual(k["offset_pct"], 3.91, places=2)
        self.assertAlmostEqual(k["speed"], 128 / 123, places=4)
        self.assertIsNone(L.match_bpm(122, 128, tolerance_pct=4))   # 4.69 %
        self.assertIsNone(L.match_bpm(90, 128))
        self.assertIsNotNone(L.match_bpm(122, 128, tolerance_pct=5))

    def test_picks_factor_with_least_offset(self):
        self.assertEqual(L.match_bpm(100, 100, tolerance_pct=60)["factor"], 1.0)   # ×1 at exactly 0 % beats ×½ / ×2


class Find(unittest.TestCase):
    ENTRIES = [m("a", 126, risk="medium"), m("b", 64), m("c", 129), m("d", 90), m("e", 128, people=4, energy=5),
           m("f", 128, state="pending-download"), m("g", 128, length=12), {**m("h", 128), "hidden": True}]

    def test_sorts_by_risk_then_offset(self):
        ids = [x[0]["id"] for x in L.find(self.ENTRIES, bpm=128)]
        self.assertEqual(ids, ["b", "e", "g", "c", "a"])   # low first (b 0 %, e 0 %, g 0 %, c 0.78 %), then medium

    def test_filter(self):
        self.assertEqual([x[0]["id"] for x in L.find(self.ENTRIES, bpm=128, dancers=4)], ["e"])
        self.assertEqual([x[0]["id"] for x in L.find(self.ENTRIES, bpm=128, energy=(5, 5))], ["e"])
        self.assertNotIn("g", [x[0]["id"] for x in L.find(self.ENTRIES, bpm=128, min_length=15)])
        self.assertNotIn("f", [x[0]["id"] for x in L.find(self.ENTRIES)])
        self.assertIn("f", [x[0]["id"] for x in L.find(self.ENTRIES, include_unfinished=True)])
        self.assertEqual(L.find(self.ENTRIES, bpm=128, max_risk="low")[-1][0]["id"], "c")


class JoinSegments(unittest.TestCase):
    def test_enough_phrases_cut_on_phrase_bounds(self):
        candidates = L.find([m("x", 120, length=20, start=0.5), m("y", 60, length=30)], bpm=120)
        plan = L.join_plan(candidates, 120, 8)
        self.assertEqual((plan["n_phrases"], plan["missing"]), (8, 0))
        self.assertAlmostEqual(plan["length_s"], 32.0)
        for d in plan["segments"]:
            u = 4.0 * d["speed"]                          # 1 phrase of a 120 BPM song = 4 s in the joined video
            self.assertAlmostEqual(((d["t1"] - d["t0"]) / u) % 1, 0, places=3)
            self.assertAlmostEqual(d["out_t1"] - d["out_t0"], d["n_phrases"] * 4.0, places=3)
        self.assertEqual(plan["segments"][0]["t0"], 0.5)          # starts on the entry's '1'

    def test_repeats_when_short_and_reports_missing(self):
        plan = L.join_plan(L.find([m("x", 120, length=8.5)], bpm=120), 120, 5, max_segments=6)
        self.assertEqual(plan["n_phrases"], 5)
        self.assertTrue(any("repeating" in c for c in plan["warnings"]))
        plan = L.join_plan([], 120, 4)
        self.assertEqual((plan["n_phrases"], plan["missing"]), (0, 4))
        self.assertTrue(plan["warnings"])

    def test_speed_converted_keeps_clip(self):
        plan = L.join_plan(L.find([m("x", 123, length=30)], bpm=128), 128, 2)
        d = plan["segments"][0]
        self.assertAlmostEqual(d["t1"] - d["t0"], 2 * 3.75 * 128 / 123, places=2)   # 2 song phrases, measured in clip time


class EightCount(unittest.TestCase):
    def song(self, bpm=120, length=20.0, starts=0.5):
        p = 60000 / bpm
        beats = [round(starts * 1000 + i * p) for i in range(int((length * 1000 - starts * 1000) // p) + 1)]
        return {"beats_ms": beats, "downbeats_ms": beats[::4], "duration_ms": int(length * 1000),
                "downbeat_phase_reliable": True}

    def test_summary(self):
        state = D8.summarize(self.song())
        self.assertEqual((state["bpm"], state["start_s"], state["n_phrases"]), (120.0, 0.5, 4))
        self.assertTrue(all(c["n_beats"] == 8 for c in state["phrases"]))

    def test_set_start(self):
        s, t = D8.set_start(self.song(), 2.52)           # the listener sets the '1' on the 5th beat (2.5 s)
        self.assertEqual(t, 2.5)
        state = D8.summarize(s, from_s=t)
        self.assertEqual((state["start_s"], state["n_phrases"]), (2.5, 4))

    def test_bpm_regression_less_quantized(self):
        b = [round(i * 60000 / 124 / 20) * 20 for i in range(40)]   # times on a 20 ms grid like beat_this
        self.assertAlmostEqual(D8.bpm_regression(b), 124, delta=0.1)
        self.assertEqual(D8.bpm_regression([0, 500]), 0.0)


@unittest.skipUnless(os.path.exists(VENV_PY), "package venv not installed (.packages-venv/dance-to-video)")
class MotionTempo(unittest.TestCase):
    def test_synthetic_bounce_on_beat(self):
        code = r"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import _motion_tempo as N
rng = np.random.default_rng(0); out = []
for bpm, fps in [(120, 30), (96, 25), (128, 29.97), (140, 24)]:
    frames = []
    for i in range(int(20 * fps)):
        t = i / fps; dy = 0.04 * np.exp(-((t * bpm / 60) % 1) * 6)
        p = [[0.5, 0.5, 0.0] for _ in range(33)]
        for j in (11, 12): p[j] = [0.5, 0.3 + dy + rng.normal(0, 0.002), 0.9]
        for j in (23, 24): p[j] = [0.5, 0.55 + dy + rng.normal(0, 0.002), 0.9]
        frames.append([p])
    env, coverage = N.pose_signal(frames); out.append([bpm, N.detect_beats(env, fps)["bpm"]])
print(json.dumps(out))
"""
        r = subprocess.run([VENV_PY, "-c", code, SCRIPTS], capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        for expected, estimate in json.loads(r.stdout.strip().splitlines()[-1]):
            self.assertAlmostEqual(estimate, expected, delta=expected * 0.02)


if __name__ == "__main__":
    unittest.main()
