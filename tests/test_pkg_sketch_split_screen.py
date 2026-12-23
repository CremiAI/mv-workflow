"""Split-screen layout + cut plan of the sketch-to-video package, and one end-to-end run on fake data (ffmpeg, 0 credits).

Run: python3 -m unittest discover -s tests -v
"""
import importlib.util
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKAGE = os.path.join(REPO, "packages", "sketch-to-video")
S = os.path.join(PACKAGE, "scripts")
sys.path.insert(0, os.path.join(REPO, "packages", "_shared"))
import contextlib  # noqa: E402

import comparison_layout as K  # noqa: E402
import text_overlay  # noqa: E402

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
HAS_DRAWTEXT = HAS_FFMPEG and text_overlay.has_drawtext()


@contextlib.contextmanager
def force_label_mode(cd):
    """Force the label mode through CREMI_LABEL_MODE (subprocesses inherit it) — to run the fallbacks on a machine that has drawtext."""
    old = os.environ.get("CREMI_LABEL_MODE")
    os.environ["CREMI_LABEL_MODE"] = cd
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("CREMI_LABEL_MODE", None)
        else:
            os.environ["CREMI_LABEL_MODE"] = old


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), os.path.join(S, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, S)
    spec.loader.exec_module(m)
    return m


class Layout(unittest.TestCase):
    def check(self, panels, W, H, ratio):
        for b, r in zip(panels, ratio):
            x, y, w, h = b["panel"]
            lx, ly, lw, lh = b["label"]
            for v in (x, y, w, h, lx, ly, lw, lh):
                self.assertEqual(v % 2, 0)
            self.assertTrue(0 <= x and x + w <= W and 0 <= y and y + h <= H)
            self.assertEqual(ly + lh, y)                 # label right above the picture panel
            self.assertAlmostEqual(w / h, r, delta=0.02)  # aspect kept
        for a, b in zip(panels, panels[1:]):
            self.assertLessEqual(a["panel"][1] + a["panel"][3], b["label"][1])  # no overlap

    def test_two_panels_9x16(self):
        r = [16 / 9, 16 / 9]
        panels = K.layout(1080, 1920, r, label_h=120)
        self.check(panels, 1080, 1920, r)
        self.assertEqual(panels[0]["panel"][2], 1080)  # full frame width
        # leftover spread evenly: top gap ≈ middle gap ≈ bottom gap
        top = panels[0]["label"][1]
        mid = panels[1]["label"][1] - (panels[0]["panel"][1] + panels[0]["panel"][3])
        bot = 1920 - (panels[1]["panel"][1] + panels[1]["panel"][3])
        self.assertLessEqual(max(top, mid, bot) - min(top, mid, bot), 4)

    def test_three_panels_shrink_to_fit(self):
        r = [16 / 9, 9 / 16, 1.0]
        panels = K.layout(1080, 1920, r, label_h=100)
        self.check(panels, 1080, 1920, r)
        self.assertLess(panels[0]["panel"][2], 1080)

    def test_errors(self):
        with self.assertRaises(ValueError):
            K.layout(1080, 200, [1, 1], label_h=120)
        with self.assertRaises(ValueError):
            K.layout(1080, 1920, [])

    def test_compose_command_has_labels_and_audio(self):
        """The compose command is right in every label mode (forced with CREMI_LABEL_MODE) — needs no ffmpeg, no drawtext."""
        panels = K.layout(1080, 1920, [16 / 9, 16 / 9])
        for cd in ("drawtext", "pixel", "none") + (("pillow",) if text_overlay.has_pillow() else ()):
            with self.subTest(cd=cd), tempfile.TemporaryDirectory() as t, force_label_mode(cd):
                cmd = K.compose_command(["a.mp4", "b.mp4"], ["STORYBOARD", "FINAL"], panels, "r.mp4", 1080, 1920, audio_from=1,
                                  seconds=14.4, folder=t)
                fc = cmd[cmd.index("-filter_complex") + 1]
                self.assertIn("1:a?", cmd)  # audio still comes from input 1 even though label images add inputs
                self.assertEqual(cmd[cmd.index("-t") + 1], "14.4000")
                if cd == "drawtext":
                    self.assertEqual(fc.count("drawtext="), 2)
                    self.assertEqual(open(os.path.join(t, "label-0.txt"), encoding="utf-8").read(), "STORYBOARD")
                elif cd == "none":
                    self.assertNotIn("drawtext", fc)
                    self.assertNotIn("[2:v]", fc)
                else:
                    self.assertNotIn("drawtext", fc)
                    self.assertIn("[2:v]overlay=", fc)
                    self.assertIn("[3:v]overlay=", fc)
                    self.assertEqual(cmd.count("-i"), 4)
                    with open(os.path.join(t, "label-0.png"), "rb") as f:
                        self.assertEqual(f.read(8), b"\x89PNG\r\n\x1a\n")


class Labels(unittest.TestCase):
    def test_pixel_png_valid(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "a.png")
            w, h = text_overlay.pixel_font_image(p, "Shot 1 — Cảnh đêm\n#01", 48, "0x777777")
            # size 48 ⇒ scale k = int(48/9) = 5; longest line "SHOT 1 - CANH DEM" 17 chars × 6·5; 2 lines × 7·5 + spacing 10
            self.assertEqual((w, h), (17 * 30, 2 * 35 + 10))
            with open(p, "rb") as f:
                rest = f.read()
            self.assertEqual(rest[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", rest[16:24]), (w, h))  # IHDR matches the returned size
        # accented text (Vietnamese sample data on purpose) ⇒ no accents, upper case
        self.assertEqual(text_overlay.strip_accents("Cảnh đêm — Đi"), "Canh dem - Di")

    def test_forced_mode_invalid(self):
        with force_label_mode("abc"), self.assertRaises(ValueError):
            text_overlay.text_mode()

    def test_none_mode_drops_labels_with_warning(self):
        with tempfile.TemporaryDirectory() as t, force_label_mode("none"):
            inputs, fc, cur = text_overlay.text_filter("x", [{"txt": "A", "size": 20, "x": 0, "y": 0}], t, 1)
        self.assertEqual((inputs, fc, cur), ([], [], "x"))

    @unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
    def test_drawtext_probe_matches_ffmpeg(self):
        out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        self.assertEqual(text_overlay.has_drawtext(), " drawtext " in out)


class CutPlan(unittest.TestCase):
    def test_reused_setup_takes_next_slice(self):
        plan_mod = load("plan-cuts")
        sl = json.load(open(os.path.join(PACKAGE, "references", "example-shot-list.json"), encoding="utf-8"))
        b = [round((0.25 + i * 0.6) * 1000) for i in range(40)]
        plan = plan_mod.build({"beats_ms": b, "downbeats_ms": b[::4], "duration_ms": 25000, "bpm": 100}, sl)
        self.assertEqual(len(plan["shots"]), len(sl["shots"]))
        c = [x for x in plan["shots"] if x["setup"] == "C"]
        self.assertEqual(len(c), 4)
        for a, n in zip(c, c[1:]):  # the next slice starts where the previous one stopped ⇒ no repeated frames
            self.assertAlmostEqual(n["in"], a["in"] + a["length"], places=3)
        self.assertGreaterEqual(plan["setups"]["C"]["clip_seconds"], c[-1]["in"] + c[-1]["length"])
        self.assertEqual(plan["warnings"], [])
        e = plan_mod.edl(plan, "audio/x.wav", 24, "storyboard")
        self.assertTrue(all(s["src"].startswith("reel/sheets/") and s["in"] == 0 for s in e["segments"]))

    def test_unknown_setup_raises(self):
        plan_mod = load("plan-cuts")
        with self.assertRaises(ValueError):
            plan_mod.build({"beats_ms": [0, 600, 1200]}, {"setups": [{"id": "A"}], "shots": [{"setup": "Z"}]})


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg")
class EndToEndFakeData(unittest.TestCase):
    """make-test-data → plan-cuts → frame-storyboard --draft → split-screen → qa-reel; then move one cut off the beat."""

    @unittest.skipUnless(HAS_DRAWTEXT, "this machine's ffmpeg has no drawtext filter (e.g. Homebrew / macOS runners)")
    def test_end_to_end_drawtext(self):
        self.end_to_end("drawtext")

    def test_end_to_end_pixel(self):
        """Fallback with no drawtext and no Pillow — runs on any machine with ffmpeg."""
        self.end_to_end("pixel")

    @unittest.skipUnless(text_overlay.has_pillow(), "the Python running the tests has no Pillow")
    def test_end_to_end_pillow(self):
        self.end_to_end("pillow")

    def end_to_end(self, cd):
        with tempfile.TemporaryDirectory() as t, force_label_mode(cd):
            D = os.path.join(t, "reel-test")

            def run(name, *a):
                return subprocess.run([sys.executable, "-I", os.path.join(S, name + ".py"), D, *a],
                                      capture_output=True, text=True)

            for name, a in (("make-test-data", ()), ("plan-cuts", ()), ("frame-storyboard", ("--draft",)),
                           ("split-screen", ())):
                r = run(name, *a)
                self.assertEqual(r.returncode, 0, f"{name}: {r.stderr[-800:]}")
                if cd != "drawtext" and name == "frame-storyboard":
                    self.assertIn("label WARNING", r.stderr)  # says clearly that labels use a fallback
                    self.assertTrue(os.path.exists(os.path.join(D, "reel", "sheets", ".labels", "A", "label-0.png")))
            reel = os.path.join(D, "edit", "reel.mp4")
            pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height:"
                                            "format=duration:format_tags=comment", "-of", "json", reel],
                                           capture_output=True, text=True).stdout)
            v = next(s for s in pr["streams"] if s.get("width"))
            self.assertEqual((v["width"], v["height"]), (1080, 1920))
            plan = json.load(open(os.path.join(D, "reel", "cut-plan.json")))
            self.assertAlmostEqual(float(pr["format"]["duration"]), plan["t1"] - plan["t0"], delta=0.1)
            self.assertTrue(pr["format"]["tags"]["comment"].startswith("cremi-mv-workflow "))
            r = run("qa-reel")
            self.assertEqual(r.returncode, 0, r.stdout[-1500:])
            q = json.load(open(os.path.join(D, "qa", "beat-cuts.json")))
            self.assertTrue(q["assembled"]["passed"] and q["sync"]["passed"])
            self.assertEqual(q["assembled"]["n"], len(plan["cuts"]))
            log = json.load(open(os.path.join(D, "project.json")))["workflow_log"]
            self.assertTrue(any(x["step"] == "sketch-to-video qa-reel" and "package_version" in x for x in log))
            # move one seam 0.1 s off the beat ⇒ the plan QA must FAIL
            p = os.path.join(D, "edit", "edl.json")
            edl = json.load(open(p))
            edl["segments"][3]["t0"] += 0.1
            edl["segments"][2]["t1"] += 0.1
            json.dump(edl, open(p, "w"))
            r = run("qa-reel")
            self.assertEqual(r.returncode, 1, r.stdout[-800:])


if __name__ == "__main__":
    unittest.main()
