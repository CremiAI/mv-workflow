"""dance-to-video package P2 — beat-aligned ref composing: soft joins on the beat (xfade centred on the join beat),
the layout A side-by-side command, dancer box from joint points, cost table. Standard library; one test renders a real
previs when the machine has node + Chrome.
"""
import os
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "packages", "dance-to-video", "scripts"), os.path.join(REPO, "packages", "_shared")]
import _costs as C  # noqa: E402
import _compose_ref as G  # noqa: E402
import _dancer_box as dancer_box  # noqa: E402
import _soft_join as soft_join  # noqa: E402


def segments(id, t0, n, speed, out0, phrase_s=3.75, length=30.0):
    return {"id": id, "t0": t0, "t1": round(t0 + n * phrase_s * speed, 4), "speed": speed, "out_t0": out0,
            "out_t1": out0 + n * phrase_s, "clip_length_s": length}


class SoftJoin(unittest.TestCase):
    def test_blend_center_on_join_beat(self):
        d = [segments("a", 1.0, 2, 1.0, 0.0), segments("b", 2.0, 2, 1.02, 7.5), segments("c", 0.5, 1, 0.98, 15.0)]
        plan = soft_join.xfade_plan(d, 128.0, 0.5)
        half = 0.5 * 60 / 128 / 2
        for n, b in zip(plan["joins"], d[1:]):
            self.assertAlmostEqual(n["offset"] + n["d"] / 2, b["out_t0"], places=3)
            self.assertAlmostEqual(n["d"], 2 * half, places=3)
        a, b = plan["segments"][0], plan["segments"][1]
        self.assertEqual(a["cut_t0"], a["t0"])                               # start of the joined video: no padding
        self.assertAlmostEqual(a["cut_t1"], a["t1"] + half, places=3)
        self.assertAlmostEqual(b["cut_t0"], b["t0"] - half * 1.02, places=3)  # padding in clip seconds (×speed)
        self.assertEqual(plan["segments"][-1]["cut_t1"], plan["segments"][-1]["t1"])      # end of the joined video: no padding

    def test_total_length_unchanged(self):
        d = [segments("a", 1.0, 2, 1.0, 0.0), segments("b", 2.0, 2, 1.02, 7.5), segments("c", 0.5, 1, 0.98, 15.0)]
        plan = soft_join.xfade_plan(d, 128.0, 0.5)
        length = sum((x["cut_t1"] - x["cut_t0"]) / x["speed"] for x in plan["segments"]) - sum(n["d"] for n in plan["joins"])
        self.assertAlmostEqual(length, d[-1]["out_t1"], places=3)

    def test_out_of_material_and_continuous(self):
        d = [segments("a", 1.0, 2, 1.0, 0.0, length=8.51), segments("b", 0.01, 2, 1.0, 7.5)]
        self.assertEqual(soft_join.xfade_plan(d, 128.0)["joins"][0]["d"], 0.0)    # blend < 2 frames ⇒ hard cut
        d = [segments("a", 1.0, 2, 1.0, 0.0), segments("a", 8.5, 2, 1.0, 7.5)]
        self.assertEqual(soft_join.xfade_plan(d, 128.0)["joins"][0]["d"], 0.0)    # same clip, continuous
        filters = soft_join.filter_graph(soft_join.xfade_plan(d, 128.0), 24, 640, 360)
        self.assertIn("concat=n=2", filters)
        self.assertNotIn("xfade", filters)

    def test_filter_graph_xfade(self):
        plan = soft_join.xfade_plan([segments("a", 1.0, 2, 1.0, 0.0), segments("b", 2.0, 2, 1.0, 7.5)], 120.0)
        filters = soft_join.filter_graph(plan, 24, 640, 360)
        self.assertIn(f"xfade=transition=fade:duration={plan['joins'][0]['d']}:offset={plan['joins'][0]['offset']}", filters)
        self.assertTrue(filters.endswith("[out]"))


class ComposeA(unittest.TestCase):
    K = {"i": 2, "t0": 20.5, "length_s": 12.0, "choreo_t0": 12.0, "choreo_t1": 24.24, "speed": 1.02}

    def test_command_aligns_beats(self):
        cmd = G.side_by_side_cmd("choreo.mp4", "pv.mp4", "song.wav", self.K, 24, "out.mp4", crop=(444, 0, 478, 720))
        s = " ".join(cmd)
        self.assertEqual(cmd[cmd.index("-i") - 3], "12.0000")                 # -ss choreo_t0 before the choreography video
        self.assertIn("-ss 20.5000 -t 12.0000 -i song.wav", s)                # music slice matches the block
        self.assertIn("setpts=(PTS-STARTPTS)/1.02,fps=24,crop=478:720:444:0,", s)
        self.assertIn("-frames:v 288", s)
        self.assertIn("hstack=inputs=2", s)

    def test_music_slice(self):
        self.assertEqual(G.audio_slice_cmd("b.wav", self.K, "o.wav")[4:10],
                         ["-ss", "20.5000", "-t", "12.0000", "-i", "b.wav"])


class DancerBox(unittest.TestCase):
    def test_bounding_box(self):
        p = [[0.4, 0.2, 0.9], [0.6, 0.8, 0.9], [0.0, 0.0, 0.1]]
        self.assertEqual(dancer_box.bbox([p]), (0.4, 0.2, 0.6, 0.8))
        self.assertIsNone(dancer_box.bbox([[[0.5, 0.5, 0.2]]]))

    def test_portrait_into_joined_frame(self):
        # portrait clip 1080×1920 fitted into 1280×720: height 720, width 405, horizontal padding 437.5
        x0, y0, x1, y1 = dancer_box.to_joined_px((0.0, 0.0, 1.0, 1.0), 1080, 1920, 1280, 720)
        self.assertAlmostEqual(x0, 437.5)
        self.assertAlmostEqual(x1 - x0, 405.0)
        self.assertEqual((y0, y1), (0.0, 720.0))

    def test_box_percentile_and_clamp(self):
        samples = [(500, 100, 600, 600)] * 18 + [(0, 0, 1280, 720)] * 2          # 2 pose samples wrongly caught the whole frame
        x, y, w, h = dancer_box.box(samples, 1280, 720)
        self.assertTrue(x > 0 and x + w < 1280 and w % 2 == 0 and h % 2 == 0)
        self.assertGreaterEqual(w, 0.5 * h - 2)
        self.assertLessEqual(y + h, 720)
        self.assertIsNone(dancer_box.box([], 1280, 720))


class Costs(unittest.TestCase):
    def test_gen_seconds(self):
        self.assertEqual([C.gen_seconds(x) for x in (15.0, 14.77, 12.0, 12.0004, 3.75, 16.0)], [15, 15, 12, 12, 4, 15])

    def test_reads_model_and_quote(self):
        self.assertEqual(C.parse_models("seedance-2.5:480p,720p wan-3"),
                         [("seedance-2.5", "480p"), ("seedance-2.5", "720p"), ("wan-3", "480p")])
        self.assertEqual(C.parse_models(None), C.DEFAULTS)
        self.assertEqual(C.parse_quote("Quote: 1,252 credits for seedance-2.5 480p, 15s"), 1252)
        self.assertIsNone(C.parse_quote("error"))

    def test_total_table(self):
        plan = [{"i": 2, "length_s": 15.0}, {"i": 3, "length_s": 12.0}]
        models = [("seedance-2.5", "480p")]
        prices = {C.key("seedance-2.5", "480p", 15, 15.0): 252, C.key("seedance-2.5", "480p", 12, 12.0): 202}
        b = C.cost_table(plan, models, prices, takes=2)
        self.assertEqual(b["total"]["seedance-2.5 480p"], {"once": 454, "missing": 0, "takes": 2, "total": 908})
        b = C.cost_table(plan, models + [("wan-3", "480p")], prices)
        self.assertEqual(b["total"]["wan-3 480p"]["missing"], 2)
        self.assertIn("| 2 | 15.00 | 15 | 252 | ? |", C.write_md(b, n_sing=1))


class RealPrevis(unittest.TestCase):
    """Render 8 beats at 160×90 with Three.js + headless Chrome (skipped when previs is not installed)."""

    def test_render_exact_frame_count(self):
        import _previs as P
        import _camera_plan as M
        if P.check():
            self.skipTest("previs not installed: " + "; ".join(P.check()))
        k = {"i": 1, "t0": 0.0, "n_beats": 8, "length_s": 4.0, "beats": [0.5 * j for j in range(9)]}
        k["shots"] = M.plan(k, 4)
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "p.mp4")
            r = P.render(P.config(k, 1, 24, 160, 90), out)
            self.assertEqual(r["frames"], 96)
            self.assertEqual(G.measure(out)["frames"], 96)


if __name__ == "__main__":
    unittest.main()
