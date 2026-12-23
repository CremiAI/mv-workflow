"""Shared beat grid (packages/_shared/beat_grid.py): cuts land on the beat, shots < 1.5 s, blocks split on downbeats.

Run: python3 -m unittest discover -s tests -v   (standard library, 0 credits)
"""
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "packages", "_shared"))
import beat_grid as L  # noqa: E402


def song(bpm=100.0, seconds=30.0, offset=0.25, downbeat_reliable=True):
    period = 60 / bpm
    beats = [round((offset + i * period) * 1000) for i in range(int((seconds - offset) / period) + 1)]
    return {"beats_ms": beats, "downbeats_ms": beats[::4], "duration_ms": int(seconds * 1000),
            "downbeat_phase_reliable": downbeat_reliable, "bpm": bpm}


class ReadGrid(unittest.TestCase):
    def test_read_and_period(self):
        g = L.read_grid(song(120))
        self.assertAlmostEqual(g.period, 0.5, places=3)
        self.assertEqual(g.downbeats[0], g.beats[0])
        self.assertTrue(g.downbeat_reliable)

    def test_missing_downbeats_every_4_beats_and_unreliable(self):
        s = song()
        s.pop("downbeats_ms")
        g = L.read_grid(s)
        self.assertEqual(g.downbeats, g.beats[::4])
        self.assertFalse(g.downbeat_reliable)

    def test_no_beats_raises(self):
        with self.assertRaises(ValueError):
            L.read_grid({"beats_ms": [100]})

    def test_nearest_beat(self):
        g = L.read_grid(song(100))
        b, d = L.nearest_beat(g, 0.88)
        self.assertAlmostEqual(b, 0.85, places=3)
        self.assertAlmostEqual(d, 0.03, places=3)


class CutsOnBeats(unittest.TestCase):
    def test_every_cut_on_beat_and_starts_on_downbeat(self):
        g = L.read_grid(song(100))
        plan = L.cuts_on_beats(g, [1, 2, 2, 1, 1, 2, 8], from_s=1.0, hold={6})
        self.assertIn(plan["t0"], [round(x, 4) for x in g.downbeats])
        self.assertGreaterEqual(plan["t0"], 1.0)
        for s in plan["shots"]:
            self.assertIsNotNone(L.beat_index(g, s["t0"]))
            self.assertIsNotNone(L.beat_index(g, s["t1"]))
        for a, b in zip(plan["shots"], plan["shots"][1:]):
            self.assertEqual(a["t1"], b["t0"])  # back to back, no gap
        for s in plan["shots"][:-1]:
            self.assertLess(s["t1"] - s["t0"], 1.5)
        self.assertAlmostEqual(plan["shots"][-1]["t1"] - plan["shots"][-1]["t0"], 8 * 0.6, places=3)

    def test_shot_over_cap_lowers_beats(self):
        g = L.read_grid(song(80))  # 0.75 s/beat: 2 beats = 1.5 s ⇒ hits the cap
        plan = L.cuts_on_beats(g, [2, 1], max_shot_s=1.5)
        self.assertEqual(plan["shots"][0]["n_beats"], 1)
        self.assertTrue(any("lowered to 1" in c for c in plan["warnings"]))

    def test_stops_when_music_too_slow(self):
        g = L.read_grid(song(36))  # 1.67 s/beat
        with self.assertRaises(ValueError):
            L.cuts_on_beats(g, [1, 1])

    def test_stops_at_song_end(self):
        g = L.read_grid(song(120, seconds=4))
        with self.assertRaises(ValueError):
            L.cuts_on_beats(g, [2] * 10)

    def test_unreliable_downbeat_warns(self):
        g = L.read_grid(song(100, downbeat_reliable=False))
        self.assertTrue(any("downbeat phase unreliable" in c for c in L.cuts_on_beats(g, [1, 1])["warnings"]))


class SplitBlocks(unittest.TestCase):
    def test_128bpm_32_beat_block_fits_15s(self):
        g = L.read_grid(song(128, seconds=70))
        k = L.split_blocks(g, 32, 15.0)
        self.assertEqual(k[0]["n_beats"], 32)
        self.assertLessEqual(k[0]["t1"] - k[0]["t0"], 15.0 + 1e-6)
        for a, b in zip(k, k[1:]):
            self.assertEqual(a["t1"], b["t0"])
        for x in k:
            self.assertIn(round(x["t0"], 4), [round(d, 4) for d in g.beats])

    def test_100bpm_drops_one_eight_count(self):
        g = L.read_grid(song(100, seconds=60))  # 32 beats = 19.2 s > 15 ⇒ 24 beats = 14.4 s
        k = L.split_blocks(g, 32, 15.0)
        self.assertEqual(k[0]["n_beats"], 24)
        self.assertTrue(all(x["t1"] - x["t0"] <= 15.0 + 1e-6 for x in k))

    def test_blocks_stop_at_to_s(self):
        g = L.read_grid(song(128, seconds=70))
        k = L.split_blocks(g, 32, 15.0, from_s=0, to_s=20)
        self.assertLessEqual(k[-1]["t1"], 20.0 + 1e-6)


if __name__ == "__main__":
    unittest.main()
