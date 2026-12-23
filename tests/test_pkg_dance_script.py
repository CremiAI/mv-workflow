"""dance-to-video package P2 — previs script: sing/dance segments on eight-count boundaries, 4×8 blocks ≤ 15 s,
choreography placed by beat index, camera plan (cuts on bar lines, full body ≥ 60 %, never end on a still camera),
per-frame camera path. Standard library only.
"""
import math
import os
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "packages", "dance-to-video", "scripts"), os.path.join(REPO, "packages", "_shared")]
import _camera_plan as M  # noqa: E402
import _dance_blocks as K  # noqa: E402
import _camera_path as Q  # noqa: E402
import beat_grid  # noqa: E402


def song(bpm=128.0, n_beats=200, offset=0.5, secs=None, drift=0.0):
    """Fake grid: even beats (drift = extra seconds added per beat, simulates a slowing tempo)."""
    p = 60.0 / bpm
    beats, t = [], offset
    for i in range(n_beats + 1):
        beats.append(round(t * 1000))
        t += p + drift * i
    return {"beats_ms": beats, "downbeats_ms": beats[::4], "downbeat_phase_reliable": True,
            "duration_ms": beats[-1] + 500, "sections": secs or []}


def dance_blocks(bpm=128.0, n_beats=32, i=1):
    p = 60.0 / bpm
    beats = [round(j * p, 4) for j in range(n_beats + 1)]
    return {"i": i, "t0": 0.0, "n_beats": n_beats, "beats": beats, "length_s": beats[-1]}


class SegmentsAndBlocks(unittest.TestCase):
    def test_sing_dance_bounds_round_to_phrase(self):
        p = 60.0 / 128
        # verse 0.5 → ~16 beats + 1 beat off; chorus to the end: the boundary must land on the nearest eight-count
        # (beat 16)
        secs = [{"label": "verse", "start_ms": 0, "end_ms": round((0.5 + 17 * p) * 1000)},
                {"label": "chorus", "start_ms": round((0.5 + 17 * p) * 1000), "end_ms": 200 * 1000}]
        grid = beat_grid.read_grid(song(secs=secs))
        d = K.sing_dance_segments(grid, secs, {"verse": "sing"})
        self.assertEqual([(x["kind"], x["i0"], x["i1"]) for x in d], [("sing", 0, 16), ("dance", 16, 200)])
        for x in d:
            self.assertEqual((x["i1"] - x["i0"]) % 8, 0)

    def test_merges_same_kind_and_skip(self):
        p = 60.0 / 128
        ms = lambda b: round((0.5 + b * p) * 1000)  # noqa: E731
        secs = [{"label": "intro", "start_ms": 0, "end_ms": ms(16)}, {"label": "chorus", "start_ms": ms(16),
                "end_ms": ms(48)}, {"label": "bridge", "start_ms": ms(48), "end_ms": ms(80)}]
        d = K.sing_dance_segments(beat_grid.read_grid(song(secs=secs)), secs, {"intro": "skip"})
        self.assertEqual([(x["kind"], x["i0"], x["i1"], x["labels"]) for x in d],
                         [("dance", 16, 80, ["chorus", "bridge"])])

    def test_splits_evenly_without_odd_tail(self):
        self.assertEqual(K.split_evenly(5, 4), [3, 2])
        self.assertEqual(K.split_evenly(8, 4), [4, 4])
        self.assertEqual(K.split_evenly(9, 3), [3, 3, 3])
        self.assertEqual(K.split_evenly(1, 4), [1])

    def test_blocks_clamped_to_15s_cap_by_tempo(self):
        for bpm, n_beats in ((128, 32), (130, 32), (120, 24), (100, 24), (140, 32), (70, 16)):
            grid = beat_grid.read_grid(song(bpm=bpm, n_beats=96))
            d = [{"kind": "dance", "i0": 0, "i1": 96, "labels": ["x"]}]
            plan, _ = K.split_blocks(grid, d)
            self.assertEqual(plan[0]["n_beats"], n_beats, bpm)
            for k in plan:
                self.assertLessEqual(k["length_s"], 15.0 + 1e-6)
                self.assertEqual(k["n_beats"] % 8, 0)
            self.assertEqual(sum(k["n_beats"] for k in plan), 96)

    def test_music_too_slow(self):
        with self.assertRaises(ValueError):
            K.max_block_beats(beat_grid.read_grid(song(bpm=30, n_beats=40)), 0)


class PlaceChoreo(unittest.TestCase):
    def _plan(self, drift=0.0):
        grid = beat_grid.read_grid(song(bpm=128, n_beats=128, drift=drift))
        d = [{"kind": "dance", "i0": 0, "i1": 32, "labels": []}, {"kind": "sing", "i0": 32, "i1": 64, "labels": []},
             {"kind": "dance", "i0": 64, "i1": 128, "labels": []}]
        return grid, K.split_blocks(grid, d)[0]

    def test_continue_skips_sing_blocks(self):
        grid, plan = self._plan()
        needed = K.place_choreo(grid, plan, 128.0)
        dances = [k for k in plan if k["kind"] == "dance"]
        self.assertEqual([k["choreo_t0"] for k in dances], [0.0, 15.0, 30.0])
        self.assertTrue(all("choreo_t0" not in k for k in plan if k["kind"] == "sing"))
        self.assertEqual(needed, {"choreo_beats_needed": 96, "choreo_phrases_needed": 12})
        for k in dances:
            self.assertAlmostEqual(k["speed"], 1.0, places=3)
            self.assertLess(k["offset_ms"], 1.0)

    def test_tempo_drift_anchored_by_beats(self):
        grid, plan = self._plan(drift=0.00005)    # slowing down: the block's last beat is a few tens of ms off the even grid
        K.place_choreo(grid, plan, 128.0)
        k = plan[0]
        self.assertAlmostEqual(k["choreo_t1"] - k["choreo_t0"], k["n_beats"] * 60 / 128, places=3)   # exact number of choreography beats
        self.assertAlmostEqual((k["choreo_t1"] - k["choreo_t0"]) / k["speed"], k["length_s"], places=3)  # fits the block exactly
        self.assertGreater(k["offset_ms"], 0.0)

    def test_song_synced_self_filmed(self):
        grid, plan = self._plan()
        K.place_choreo(grid, plan, 128.0, "song-synced", offset_s=1.5)
        k = plan[2]
        self.assertAlmostEqual(k["choreo_t0"], k["t0"] - 1.5)
        self.assertEqual(k["speed"], 1.0)

    def test_clip_position_and_arms_up(self):
        plan = {"segments": [{"id": "a", "t0": 1.0, "speed": 1.0, "out_t0": 0.0, "out_t1": 10.0},
                       {"id": "b", "t0": 2.0, "speed": 1.02, "out_t0": 10.0, "out_t1": 20.0}]}
        self.assertEqual(K.clip_position(plan, 5.0), ("a", 6.0))
        self.assertEqual(K.clip_position(plan, 15.0), ("b", 7.1))
        self.assertIsNone(K.clip_position(plan, 25.0))
        people = [[0.5, 0.3, 0.9]] + [[0.5, 0.5, 0.9]] * 32
        people[15] = [0.4, 0.1, 0.9]
        self.assertTrue(K.arms_raised([people]))
        people[15] = [0.4, 0.6, 0.9]
        self.assertFalse(K.arms_raised([people]))


class CameraPlan(unittest.TestCase):
    def test_taste_rules(self):
        for energy in (1, 2, 3, 4, 5):
            for n_beats in (16, 24, 32):
                for i in range(1, 7):
                    sh = M.plan(dance_blocks(n_beats=n_beats, i=i), energy)
                    self.assertEqual(sum(s["n_beats"] for s in sh), n_beats)
                    self.assertTrue(all(s["first_beat"] % 4 == 0 for s in sh), "cuts must be on the first beat of a bar")
                    self.assertGreaterEqual(M.full_body_ratio(sh), 0.6 - 1e-9)
                    self.assertTrue(all(s["size"] != "close" or s["n_beats"] <= 4 for s in sh))
                    last = sh[-1]
                    self.assertNotEqual(last["camera"], "static")
                    self.assertLessEqual(last["n_beats"], 16)
                    self.assertTrue(M.SIZES[sh[0]["size"]]["full_body"], "a block opening (no previous shot) must be full body")
                    for a, b in zip(sh, sh[1:]):
                        offset = abs((b["az0"] - a["az1"] + 180) % 360 - 180)
                        self.assertTrue(a["size"] != b["size"] or offset >= 30, "jump cut")

    def test_long_take(self):
        sh = M.plan(dance_blocks(n_beats=32), 4, long_take=True)
        self.assertEqual(len(sh), 1)
        self.assertEqual(abs(sh[0]["turn"]), 200.0)

    def test_orbit_keys_keep_distance(self):
        s = M.plan(dance_blocks(), 3, long_take=True)[0]
        k0, k1 = M.params(s)
        for u in (0.0, 0.3, 0.7, 1.0):
            k = {x: k0[x] + (k1[x] - k0[x]) * u for x in k0}
            p = M.look_at(k)["p"]
            self.assertAlmostEqual(math.hypot(p[0], p[2]), k0["dist"], places=3)

    def test_group_pulls_camera_back(self):
        s = M.plan(dance_blocks(), 3)[0]
        self.assertGreater(M.params(s, 5)[0]["dist"], M.params(s, 1)[0]["dist"])


class Trajectory(unittest.TestCase):
    def test_frames_and_cuts_on_beat(self):
        for bpm in (120, 128, 131.5):
            k = dance_blocks(bpm=bpm)
            sh = M.plan(k, 4)
            for fps in (24, 25, 30):
                frames = Q.trajectory(k, sh, fps)
                self.assertEqual(len(frames), round(k["length_s"] * fps))
                self.assertTrue(all(abs(x) <= 1000 / fps / 2 + 0.02 for x in Q.cut_offset_ms(k, sh, fps)))
                for c, s in zip(Q.cut_frames(k, sh, fps), sh):
                    self.assertEqual(frames[c]["shot"], s["shot"])
                    if c > 0:
                        self.assertEqual(frames[c - 1]["shot"], s["shot"] - 1)

    def test_eight_count_and_phrase(self):
        k = dance_blocks(bpm=120)                  # 0.5 s / beat, 24 fps ⇒ beat j at frame 12 j
        frames = Q.trajectory(k, M.plan(k, 3), 24)
        self.assertEqual([frames[12 * j]["count"] for j in range(10)], [1, 2, 3, 4, 5, 6, 7, 8, 1, 2])
        self.assertEqual(frames[12 * 8]["phrase"], 2)
        self.assertTrue(frames[0]["on_beat"] and not frames[6]["on_beat"])
        self.assertAlmostEqual(frames[6]["phase"], 0.5, places=3)


if __name__ == "__main__":
    unittest.main()
