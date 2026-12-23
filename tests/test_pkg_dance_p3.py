"""dance-to-video package P3 — per-block generation (prompt, job, DRY-RUN GATE), A/B plan, character sheet redraw /
group, join blocks → EDL, QA movement match + taste flags (ends with arms raised + static camera, standing still / little
movement), shot size, cuts, orchestration up to generation + QA. Standard library only, 0 credits, never calls cremi.
"""
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "packages", "dance-to-video", "scripts"), os.path.join(REPO, "packages", "_shared")]
import _generate_block as G  # noqa: E402
import _suggest_character as suggest  # noqa: E402
import _ab_plan as AB  # noqa: E402
import _join_blocks as N  # noqa: E402
import _block_qa as block_qa  # noqa: E402
import _dance_qa as Q  # noqa: E402
import _use_case as U  # noqa: E402


def people(t, offset=0.0, arms_up=False, mirrored=False):
    """Fake 33-point person: both forearms rotate by a non-periodic function of t (elbow angles change), torso + legs
    stay still."""
    p = [[0.5, 0.5, 0.9] for _ in range(33)]
    fix = {0: (0.5, 0.2), 11: (0.45, 0.3), 12: (0.55, 0.3), 13: (0.40, 0.40), 14: (0.60, 0.40), 23: (0.47, 0.55),
           24: (0.53, 0.55), 25: (0.47, 0.72), 26: (0.53, 0.72), 27: (0.47, 0.9), 28: (0.53, 0.9)}
    for i, (x, y) in fix.items():
        p[i] = [x, y, 0.9]
    t = t + offset
    a = 1.2 * math.sin(2.3 * t) + 0.8 * math.sin(5.1 * t) + 1.0
    b = 1.1 * math.cos(1.7 * t) + 0.7 * math.sin(4.3 * t) + 2.0
    if mirrored:
        a, b = math.pi - b, math.pi - a
    p[15] = [0.40 + 0.08 * math.cos(a), (0.1 if arms_up else 0.40 + 0.08 * math.sin(a)), 0.9]
    p[16] = [0.60 + 0.08 * math.cos(b), (0.1 if arms_up else 0.40 + 0.08 * math.sin(b)), 0.9]
    return p


def test_block(n_beats=16, bpm=120):
    beats = [i * 60 / bpm for i in range(n_beats + 1)]
    return {"i": 2, "kind": "dance", "t0": 0.0, "t1": beats[-1], "n_beats": n_beats, "length_s": beats[-1], "beats": beats,
            "choreo_t0": 0.0, "speed": 1.0,
            "shots": [{"shot": 1, "t0": 0.0, "t1": 4.0, "size": "full", "angle": "eye-level", "camera": "push-in"},
                      {"shot": 2, "t0": 4.0, "t1": 8.0, "size": "wide", "angle": "high", "camera": "orbit-right"}]}


def test_clip(length_s, fps=24, **kw):
    return {"frames": [[people(i / fps, **kw)] for i in range(int(length_s * fps))], "fps": str(fps), "w": 100, "h": 100}


class MoveMatch(unittest.TestCase):
    def setUp(self):
        self.k = test_block()
        self.times = Q.sample_times(self.k["beats"], 0.0)
        self.ref = [(people(t), 1.0) for t in self.times]

    def test_sample_times_4_per_beat(self):
        self.assertEqual(len(self.times), 16 * Q.SAMPLES_PER_BEAT)
        self.assertAlmostEqual(self.times[1], 0.125)

    def test_right_angle_elbow(self):
        p = people(0)
        p[13], p[11], p[15] = [0.4, 0.4, 0.9], [0.4, 0.3, 0.9], [0.5, 0.4, 0.9]
        self.assertAlmostEqual(Q.joint_angles(p)[0], 90.0, places=3)
        p[15][2] = 0.1
        self.assertIsNone(Q.joint_angles(p)[0])

    def test_right_choreo_high_wrong_low_mirror_detected(self):
        right = block_qa.score(self.k, self.ref, test_clip(8.0))
        offset = block_qa.score(self.k, self.ref, test_clip(8.0, offset=1.0))
        mirrored = block_qa.score(self.k, self.ref, test_clip(8.0, mirrored=True))
        self.assertGreaterEqual(right["mean_score"], 95)
        self.assertEqual(right["phrases_passed"], 2)
        self.assertLess(offset["mean_score"], 50)
        self.assertGreaterEqual(mirrored["mean_score"], 90)
        self.assertTrue(all(c["mirrored"] for c in mirrored["phrases"]))

    def test_no_person_detected_fails(self):
        empty = {"frames": [[] for _ in range(8 * 24)], "fps": "24", "w": 100, "h": 100}
        result = block_qa.score(self.k, self.ref, empty)
        self.assertFalse(result["passed"])
        self.assertEqual(result["detected"], 0.0)

    def test_block_threshold(self):
        d = [{"points": 80}, {"points": 60}, {"points": 55}, {"points": 10}]
        self.assertTrue(Q.rate_block(d, 0.9)["passed"])          # 3/4 = 75 %
        self.assertFalse(Q.rate_block(d, 0.5)["passed"])         # person detected < 70 %
        self.assertFalse(Q.rate_block(d[1:] + [{"points": 0}], 0.9)["passed"])


class TasteFlags(unittest.TestCase):
    def setUp(self):
        self.k = test_block()
        self.ref = [(people(t), 1.0) for t in Q.sample_times(self.k["beats"], 0.0)]

    def test_arms_up_ending_with_still_camera_is_red_flag(self):
        c = test_clip(8.0)
        for i in range(len(c["frames"]) - 24, len(c["frames"])):
            c["frames"][i] = [people(i / 24, arms_up=True)]
        still = block_qa.score(self.k, self.ref, c, edge_scores=[0.0] * len(c["frames"]))
        moving = block_qa.score(self.k, self.ref, c, edge_scores=[2.0] * len(c["frames"]))
        self.assertIn("ends with arms raised + static camera", still["red_flags"])
        self.assertFalse(still["passed"])
        self.assertNotIn("ends with arms raised + static camera", moving["red_flags"])
        self.assertIn("ends with arms raised (camera moving)", moving["flags"])

    def test_standing_still_and_framing(self):
        c = test_clip(8.0)
        c["frames"] = [[people(1.0)]] * len(c["frames"])          # person detected but not moving
        result = block_qa.score(self.k, self.ref, c)
        self.assertTrue(any("standing still" in x for x in result["red_flags"]))
        empty = {"frames": [[] for _ in range(8 * 24)], "fps": "24", "w": 100, "h": 100}
        result = block_qa.score(self.k, self.ref, empty, frame_scores=[0.0] * (8 * 24))
        self.assertTrue(any("picture not changing" in x for x in result["red_flags"]))

    def test_arms_up_still_camera_shot_size(self):
        self.assertTrue(Q.arms_raised(people(0, arms_up=True)))
        self.assertFalse(Q.arms_raised(people(0)))
        self.assertTrue(Q.camera_still([5.0] * 50 + [0.0] * 40, 24))
        self.assertFalse(Q.camera_still([0.0] * 50 + [1.0] * 40, 24))
        p = people(0)
        self.assertEqual(Q.shot_size(p), "full")
        p[27][2] = p[28][2] = 0.1
        self.assertEqual(Q.shot_size(p), "medium")
        p[25][2] = p[26][2] = 0.1
        self.assertEqual(Q.shot_size(p), "close")

    def test_shot_size_and_cut_count_plan(self):
        result = block_qa.score(self.k, self.ref, test_clip(8.0), cuts_rel=[4.0])
        self.assertEqual([s["ok"] for s in result["shot_sizes"]], [True, True])  # wide ~ full body (same group)
        self.assertEqual(result["cuts"]["matched"], 1)
        missing = block_qa.score(self.k, self.ref, test_clip(8.0), cuts_rel=[2.0])
        self.assertEqual((missing["cuts"]["matched"], missing["cuts"]["extra"]), (0, [2.0]))
        self.assertFalse(missing["passed"])
        off_beat = block_qa.score(self.k, self.ref, test_clip(8.0), cuts_rel=[4.0, 6.2])      # extra cut 0.2 s off the beat
        self.assertEqual(off_beat["cuts"]["max_beat_offset_ms"], 200.0)
        self.assertTrue(any("off the beat" in x for x in off_beat["red_flags"]))
        self.assertFalse(off_beat["passed"])

    def test_picks_stars_and_table(self):
        a = dict(block_qa.score(self.k, self.ref, test_clip(8.0), cuts_rel=[4.0]), id="N02-A1", file="clips/N02-A1.mp4")
        b = dict(block_qa.score(self.k, self.ref, test_clip(8.0, offset=1.0), cuts_rel=[4.0]), id="N02-B1",
                 file="clips/N02-B1.mp4")
        self.assertTrue(a["passed"])
        self.assertEqual(block_qa.pick_best([b, a]), {"2": "clips/N02-A1.mp4"})
        self.assertIn("| N02-A1 | 2 |", block_qa.write_md([a, b], "fake"))


class DryRunGen(unittest.TestCase):
    def test_prompt_layout(self):
        k = test_block()
        a = G.block_prompt(k, "side-by-side", 120, {"name": "Mira", "has_look": True})
        b = G.block_prompt(k, "overlay", 120, {"name": "Mira", "has_look": False})
        for p in (a, b):
            self.assertIn("@Video1", p)
            self.assertIn("bounces down on every beat", p)
            self.assertIn("never end on a held pose with arms raised", p)
            self.assertIn("4.0–8.0 s: wide shot", p)
        self.assertIn("LEFT panel", a)
        self.assertIn("@Image2", a)
        self.assertIn("stick figure", b)
        self.assertIn("exactly 4 different people", G.block_prompt(k, "overlay", 120, {"name": "X crew"}, 4))
        self.assertIn("[CHARACTER", G.block_prompt(k, "overlay", 120, None))
        with self.assertRaises(ValueError):
            G.block_prompt(k, "la", 120)

    def test_job_matches_cremi_submit_format(self):
        k = dict(test_block(), i=3, length_s=12.4)
        j = G.block_job(k, "overlay", 2, "p", ["https://x/a.png"])
        self.assertEqual((j["id"], j["lane"], j["duration"], j["ref_s"]), ("N03-B2", "cremi", 13, 12.4))
        self.assertEqual(j["video"], ["dance/ref/block-03.overlay.mp4"])
        self.assertEqual(j["audio"], ["dance/ref/block-03.music.wav"])

    def test_group_character_image_and_unapproved(self):
        a = {"_project": {}, "Mira": {"kind": "character", "status": "approved", "url": "u1"},
             "Mira crew": {"kind": "character", "type": "group", "status": "approved", "url": "u2"},
             "Mira dance look": {"kind": "wardrobe", "wears": ["Mira"], "status": "approved", "url": "u3"}}
        self.assertEqual(G.character_images(a), ("Mira", ["u1", "u3"], None))
        self.assertEqual(G.character_images(a, dancers=3), ("Mira crew", ["u2", "u3"], None))
        a["Mira"]["status"] = "rendered"
        name, images, reason = G.character_images(a)
        self.assertEqual((name, images), ("Mira", []))
        self.assertIn("not approved", reason)
        self.assertIn("no character", G.character_images({})[2])

    def test_dry_run_gate(self):
        jobs = [{"id": "N02-A1"}, {"id": "N02-B1"}]
        prices = {"N02-A1": 202, "N02-B1": 202}
        self.assertEqual(G.dry_run_gate(jobs, prices, 1000, 0)[:2], (0, 404))
        self.assertEqual(G.dry_run_gate(jobs, prices, None, 0)[0], 3)
        self.assertEqual(G.dry_run_gate(jobs, prices, 500, 200)[0], 4)              # spent + price > cap
        self.assertEqual(G.dry_run_gate(jobs, {"N02-A1": 202}, 1000, 0)[0], 5)
        self.assertEqual(G.dry_run_gate(jobs, prices, 1000, 0, missing_files=["a.mp4"])[0], 6)
        code, _, reasons = G.dry_run_gate(jobs, {"N02-A1": None}, None, 0, missing_images="sheet not approved")
        self.assertEqual(code, 3)                                               # the FIRST failure sets the code
        self.assertEqual(len(reasons), 3)

    def test_ab_plan(self):
        blocks = [{"i": 2, "length_s": 12.0}, {"i": 3, "length_s": 12.0}]
        block_prices = {(i, n): 202 for i in (2, 3) for n in ("side-by-side", "overlay")}
        lines, total, missing = AB.matrix(blocks, ["side-by-side", "overlay"], 2, block_prices)
        self.assertEqual((len(lines), total, missing), (4, 1616, 0))
        md, t = AB.write_md(blocks, ["side-by-side", "overlay"], 2, block_prices, "seedance-2.5", "480p")
        self.assertEqual(t, 1616)
        self.assertIn("Seed: cannot be locked", md)
        self.assertIn("WAITING for your approval", md)
        self.assertEqual(AB.matrix(blocks, ["overlay-depth"], 1, {})[2], 2)


class CharacterAndJoin(unittest.TestCase):
    def test_redraw_keeps_identity_and_group_sheet(self):
        old = {"kind": "character", "status": "approved", "url": "https://x/linh.png", "description": "late 20s."}
        out = suggest.redraw("Linh", old, "street", outfit="red jacket", dancers=4)
        self.assertNotIn("Linh", out)                                   # approved sheet: kept as is, not redrawn
        self.assertIn("red jacket", out["Linh dance look"]["description"])
        crew = out["Linh crew"]
        self.assertEqual((crew["type"], crew["members"]), ("group", 4))
        self.assertEqual(crew["refs"], [{"role": "character", "name": "Linh", "url": "https://x/linh.png"}])
        self.assertIn("Member 1 is @Linh", crew["description"])
        self.assertIn("Linh", suggest.redraw("Linh", dict(old, status="draft", url=None), "club"))

    def test_edl_order_clip_choice_and_bounds(self):
        script = {"blocks": [{"i": 2, "kind": "dance", "t0": 20.5, "t1": 32.5, "i0": 40},
                       {"i": 1, "kind": "sing", "t0": 8.5, "t1": 20.5, "i0": 16},
                       {"i": 3, "kind": "dance", "t0": 32.5, "t1": 44.5, "i0": 64}]}
        jobs = [{"id": "N02-A1", "block": 2}, {"id": "N03-A1", "block": 3}]
        manifest_map = {"N03-A1": {"status": "downloaded", "file": "clips/N03-A1.mp4"}}
        edl, warnings = N.make_edl(script, "audio/song.wav", {"2": "clips/N02-B2.mp4"}, manifest_map, jobs, {1: "clips/S01.mp4"},
                              has_file=lambda s: s != "clips/S01.mp4")
        self.assertEqual([s["id"] for s in edl["segments"]], ["block-01", "block-02", "block-03"])
        self.assertEqual([s["src"] for s in edl["segments"]], [None, "clips/N02-B2.mp4", "clips/N03-A1.mp4"])
        self.assertEqual(len(warnings), 1)
        self.assertEqual(N.check_phrase_bounds(edl, [16, 24, 32, 40, 48, 56, 64]), [])
        self.assertEqual(len(N.check_phrase_bounds(edl, [16, 24, 32, 48, 56, 64])), 1)


class OrchestrationP3(unittest.TestCase):
    def test_full_flow_to_gen_qa_join(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "audio").mkdir()
            Path(d, "audio", "song.wav").write_bytes(b"")
            Path(d, "song.json").write_text("{}")
            n = Path(d, "dance")
            for x in ("previs", "ref", "qa"):
                Path(n, x).mkdir(parents=True)
            for f in ("choreo.json", "blocks.json", "cost-table.md"):
                Path(n, f).write_text("{}")
            Path(n, "previs", "block-02.previs.mp4").write_bytes(b"")
            Path(n, "ref", "block-02.side-by-side.mp4").write_bytes(b"")
            Path(d, "assets").mkdir()
            Path(d, "assets", "assets.json").write_text(json.dumps(
                {"Mira": {"kind": "character", "status": "approved"}}))

            def todo():
                return " ".join(U.next_steps(U.detect(d), "x"))
            self.assertIn("generate-blocks.py mv/x", todo())
            self.assertIn("(optional) adjust outfit", todo())                         # no dance look yet ⇒ optional hint
            Path(n, "jobs.jsonl").write_text(json.dumps({"id": "N02-A1", "block": 2}) + "\n")
            self.assertIn("project.py cap", todo())
            Path(d, "project.json").write_text('{"credit_cap": 3000}')
            self.assertIn("--submit --yes", todo())
            Path(d, "manifest.jsonl").write_text(json.dumps({"id": "N02-A1", "status": "downloaded"}) + "\n")
            self.assertIn("dance-qa.py mv/x", todo())
            Path(n, "qa", "dance.md").write_text("x")
            self.assertIn("join-blocks.py mv/x", todo())
            Path(d, "edit").mkdir()
            Path(d, "edit", "edl.json").write_text("{}")
            self.assertIn("assemble-mv.py export", todo())


if __name__ == "__main__":
    unittest.main()
