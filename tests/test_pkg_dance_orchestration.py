"""dance-to-video package P2 — set BPM by tapping, sync self-filmed video (audio correlation), use-case orchestration,
character suggestions from templates. Standard library only, 0 credits.
"""
import array
import json
import math
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "packages", "dance-to-video", "scripts"), os.path.join(REPO, "packages", "_shared")]
import _tap_tempo as tap_tempo  # noqa: E402
import _sync as audio_sync  # noqa: E402
import _suggest_character as suggest  # noqa: E402
import _use_case as U  # noqa: E402


class Tap(unittest.TestCase):
    def test_regression_drops_missed_tap(self):
        rng = random.Random(3)
        times = [0.7 + i * 0.5 + rng.uniform(-0.02, 0.02) for i in range(20) if i not in (5, 11)]  # 2 missed beats
        times.insert(7, 3.93)                                                                       # stray tap between beats
        result = tap_tempo.bpm_from_taps(times)
        self.assertAlmostEqual(result["bpm"], 120.0, delta=0.6)
        self.assertAlmostEqual(result["start_s"], 0.7, delta=0.03)
        self.assertEqual(result["dropped"], 1)
        self.assertLess(result["offset_ms"], 25)

    def test_suggests_half_double(self):
        times = [i * 0.5 for i in range(12)]
        self.assertIn("×2", tap_tempo.bpm_from_taps(times, compare_bpm=60)["hint"])
        self.assertIn("½", tap_tempo.bpm_from_taps(times, compare_bpm=240)["hint"])
        self.assertIsNone(tap_tempo.bpm_from_taps(times, compare_bpm=120)["hint"])

    def test_errors(self):
        with self.assertRaises(ValueError):
            tap_tempo.bpm_from_taps([0, 0.5, 1.0])
        self.assertIn("sin(2*PI*1760*t)", tap_tempo.click_expr(120, 0.5))


def click(sr, length, times, to=12000):
    a = array.array("h", [0] * int(sr * length))
    for t in times:
        i = int(t * sr)
        for j in range(min(400, len(a) - i)):
            a[i + j] = int(to * math.exp(-j / 60) * math.sin(j * 0.9))
    return a


class Sync(unittest.TestCase):
    def test_find_offset(self):
        sr, rng = 8000, random.Random(1)
        times = []
        t = 0.3
        while t < 20:                       # not perfectly even (like real music: rests, off-beat accents)
            times.append(t)
            t += rng.choice([0.25, 0.5, 0.5, 0.75])
        song = click(sr, 22, times)
        for offset in (2.3, -1.15, 0.0):      # offset = song second − video second
            vid = click(sr, 25, [m - offset for m in times if m - offset >= 0], to=6000)
            for i in range(len(vid)):       # room noise
                vid[i] = max(-32768, min(32767, vid[i] + rng.randint(-800, 800)))
            result = audio_sync.best_offset(song, vid, sr, max_s=4.0)
            self.assertAlmostEqual(result["offset_s"], offset, delta=0.011)
            self.assertGreater(result["points"], 0.3)

    def test_read_pcm(self):
        self.assertEqual(list(audio_sync.read_pcm(array.array("h", [1, -2, 3]).tobytes() + b"\x00")), [1, -2, 3])


class UseCase(unittest.TestCase):
    def test_use_case_branches(self):
        self.assertEqual(U.use_case(True, True, True), (1, []))
        self.assertEqual(U.use_case(False, True, True), (2, [2]))
        self.assertEqual(U.use_case(True, False, True), (3, [3]))
        self.assertEqual(U.use_case(True, True, False), (4, [4]))
        self.assertEqual(U.use_case(False, False, False), (2, [2, 3, 4]))

    def test_detect_and_next_steps(self):
        with tempfile.TemporaryDirectory() as d:
            state = U.detect(d)
            self.assertEqual((state["music"], state["choreo"], state["character"]), (False, None, False))
            os.makedirs(os.path.join(d, "audio"))
            open(os.path.join(d, "audio", "song.wav"), "wb").close()
            Path(d, "song.json").write_text("{}")
            os.makedirs(os.path.join(d, "dance"))
            Path(d, "dance", "choreo.json").write_text("{}")
            state = U.detect(d)
            self.assertEqual((state["music"], state["song"], state["choreo"]), (True, True, "library"))
            todo = " ".join(U.next_steps(state, "x"))
            self.assertIn("suggest-character.py mv/x", todo)
            self.assertIn("dance-script.py mv/x", todo)
            os.makedirs(os.path.join(d, "assets"))
            Path(d, "assets", "assets.json").write_text(
                json.dumps({"_project": {}, "Mira": {"kind": "character", "status": "approved"}}))
            self.assertTrue(U.detect(d)["character_approved"])


class SuggestCharacter(unittest.TestCase):
    def test_groups(self):
        self.assertEqual(suggest.group_from_styles(["hiphop", "street", "club"]), "street")
        self.assertEqual(suggest.group_from_styles(["contemporary"]), "contemporary")
        self.assertEqual(suggest.group_from_styles([]), "club")
        self.assertTrue(all(len(v) == 3 for v in suggest.TEMPLATES.values()))

    def test_template_edits_outfit_makeup(self):
        e = suggest.entry(suggest.TEMPLATES["street"][1], "Mira", makeup="bold red lip")
        character, look = e["Mira"], e["Mira dance look"]
        self.assertEqual((character["kind"], look["kind"], look["wears"]), ("character", "wardrobe", ["Mira"]))
        self.assertIn("Makeup: bold red lip", look["description"])
        self.assertIn(suggest.TEMPLATES["street"][1]["outfit"], look["description"])
        self.assertNotIn("Makeup", character["description"])          # identity carries no outfit / makeup
        g = suggest.entry(suggest.TEMPLATES["club"][0], "Crew", dancers=4)["Crew"]
        self.assertEqual((g["type"], g["members"]), ("group", 4))
        self.assertIn("exactly 4", g["description"])


if __name__ == "__main__":
    unittest.main()
