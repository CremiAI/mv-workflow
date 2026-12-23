"""lyric-music-video package v2: Suno lyrics, cuts snapped to the beat, per-idol library, concept repeat check,
Codex bridge (fake) + fallback to Claude, vocal separation fallback when Demucs is missing.

Run: python3 -m unittest discover -s tests -v   (standard library; no real librosa/demucs/codex, 0 credits)
"""
import json
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "packages", "lyric-music-video", "scripts"))
import beats as B  # noqa: E402
import codex_bridge as CB  # noqa: E402
import creative_prompts as CP  # noqa: E402
import library as LIB  # noqa: E402
import suno_lyrics as SL  # noqa: E402
import vocals as V  # noqa: E402


def write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class SunoLyrics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_aligned_words_seconds_tags_and_failed_words(self):
        words = [{"word": "[Verse]\nThe ", "success": True, "start_s": 0.6, "end_s": 0.9},
                 {"word": "wind ", "success": True, "start_s": 0.9, "end_s": 1.3},
                 {"word": "caught ", "success": False, "start_s": 1.3, "end_s": 1.6},
                 {"word": "the ", "success": True, "start_s": 1.6, "end_s": 1.8},
                 {"word": "curtain\n", "success": True, "start_s": 1.8, "end_s": 2.6}]
        write(os.path.join(self.d, "x.json"), json.dumps({"aligned_words": words, "hoot_cer": 0.1}))
        got = SL.load_words(os.path.join(self.d, "x.json"))
        self.assertEqual([w["w"] for w in got], ["The", "wind", "the", "curtain"])
        self.assertAlmostEqual(got[0]["s"], 0.6)

    def test_camel_case_and_milliseconds(self):
        words = [{"word": w, "startS": None, "start": i * 1000 + 500, "end": i * 1000 + 900}
                 for i, w in enumerate("one two three four five six".split())]
        write(os.path.join(self.d, "t.json"), json.dumps({"data": {"alignedWords": words}}))
        got = SL.load_words(os.path.join(self.d, "t.json"))
        self.assertEqual(len(got), 6)
        self.assertAlmostEqual(got[1]["s"], 1.5)

    def test_lrc_plain_and_enhanced(self):
        write(os.path.join(self.d, "a.lrc"), "[ti:x]\n[00:01.50]hello there my friend\n[00:04.00]<00:04.00>so <00:04.50>long\n")
        got = SL.load_words(os.path.join(self.d, "a.lrc"))
        self.assertEqual([w["w"] for w in got], ["hello", "there", "my", "friend", "so", "long"])
        self.assertAlmostEqual(got[0]["s"], 1.5)
        self.assertAlmostEqual(got[5]["s"], 4.5)

    def test_srt(self):
        write(os.path.join(self.d, "a.srt"), "1\n00:00:01,000 --> 00:00:03,000\nfirst line here\n\n"
                                             "2\n00:00:03,500 --> 00:00:05,000\nsecond line\n")
        got = SL.load_words(os.path.join(self.d, "a.srt"))
        self.assertEqual(len(got), 5)
        self.assertAlmostEqual(got[3]["s"], 3.5)

    def test_find_skips_project_files_and_needs_five_words(self):
        write(os.path.join(self.d, "project.json"), json.dumps({"shots": [{"text": "a", "start": 1}] * 9}))
        write(os.path.join(self.d, "notes.json"), json.dumps({"x": 1}))
        self.assertEqual(SL.find_timed_file(self.d), (None, []))
        write(os.path.join(self.d, "suno.lrc"), "[00:01.00]one two three four five\n")
        path, words = SL.find_timed_file(self.d)
        self.assertTrue(path.endswith("suno.lrc")); self.assertEqual(len(words), 5)


class BeatSnap(unittest.TestCase):
    GRID = {"engine": "test", "beats": [i * 0.5 for i in range(60)], "downbeats": []}

    def test_snaps_within_window_only(self):
        out, moves = B.snap_times([0.0, 3.6, 6.4, 9.9], self.GRID, window=0.15)
        self.assertEqual(out, [0.0, 3.5, 6.5, 10.0])
        out, _ = B.snap_times([0.0, 3.25], self.GRID, window=0.15)
        self.assertEqual(out, [0.0, 3.25])                       # 0.25 s from any beat: kept

    def test_first_cut_locked_and_downbeat_preferred(self):
        g = dict(self.GRID, downbeats=[0.0, 2.0, 4.0])
        out, moves = B.snap_times([0.1, 4.1], g, window=0.15)
        self.assertEqual(out, [0.1, 4.0]); self.assertEqual(moves[1][2], "downbeat")

    def test_min_shot_refuses_a_move(self):
        out, moves = B.snap_times([0.0, 0.9, 1.6], self.GRID, window=0.15, min_shot=0.8)
        self.assertEqual(out[1], 0.9); self.assertIn("kept", moves[1][2])

    def test_config_switch(self):
        self.assertIsNone(B.config({"beat_snap": False}))
        self.assertIsNone(B.config({"beat_snap": {"enabled": False}}))
        self.assertEqual(B.config({})["window"], 0.15)
        self.assertEqual(B.config({"beat_snap": {"window": 0.1}})["window"], 0.1)

    def test_snap_project_keeps_overrides_and_never_touches_input(self):
        P = {"edl": [[0.0, 1, 0], [6.4, 2, 0], [16.1, 3, 1]], "fx_override": {"16.1": "dissolve"},
             "shorts": [{"name": "s", "in": 6.0, "out": 30.0, "cuts": [[6.0, 1, 0, None], [9.9, 2, 1, "fade"]]}]}
        before = json.dumps(P)
        with mock.patch.object(B, "beat_grid", return_value=self.GRID):
            edl, shorts, fxo, report = B.snap_project(P, "song.mp3")
        self.assertEqual([e[0] for e in edl], [0.0, 6.5, 16.0])
        self.assertEqual(fxo, {"16.0": "dissolve"})
        self.assertEqual([c[0] for c in shorts[0]["cuts"]], [6.0, 10.0])
        self.assertEqual(json.dumps(P), before)
        with mock.patch.object(B, "beat_grid", return_value=None):
            edl, _, _, report = B.snap_project(P, "song.mp3")
        self.assertEqual([e[0] for e in edl], [0.0, 6.4, 16.1]); self.assertIn("librosa", report[0])


class IdolLibrary(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); t = self.tmp.name
        self.proj, self.lib = os.path.join(t, "proj"), os.path.join(t, "lib")
        write(os.path.join(self.proj, "refs", "sheet.png"), "ref")
        write(os.path.join(self.proj, "kf", "a.png"), "keyframe")
        write(os.path.join(self.proj, "clips", "01_street.mp4"), "clip")
        self.P = {"title": "Wish You Were Here", "artist": "Luna Vale", "library_dir": self.lib,
                  "concept": {"name": "Golden", "locations": ["cobblestone street"], "palette": ["amber", "cream"]},
                  "shots": [{"n": 1, "name": "street", "section": "Intro", "image_url": os.path.join(self.proj, "kf", "a.png"),
                             "prompt": "film still", "motion": "slow push"},
                            {"n": 2, "name": "bed", "section": "Verse", "motion": "blink"}]}
        write(os.path.join(self.proj, "project.json"), json.dumps(self.P))
        self.cwd = os.getcwd()

    def tearDown(self):
        os.chdir(self.cwd); self.tmp.cleanup()

    def test_save_twice_list_and_spend(self):
        LIB.spend(self.proj, 12, "keyframe #1")
        LIB.save(self.proj); LIB.save(self.proj)
        d = os.path.join(self.lib, "Luna_Vale")
        idx = LIB.read_json(os.path.join(d, "index.json"))
        self.assertEqual(len(idx["mvs"]), 1)
        m = idx["mvs"][0]
        self.assertEqual(m["credits"], {"total": 12, "items": 1})
        self.assertEqual(m["concept"]["name"], "Golden")
        s1 = m["shots"][0]
        self.assertTrue(os.path.exists(os.path.join(d, s1["keyframe"])))
        self.assertTrue(os.path.exists(os.path.join(d, s1["clip"])))
        self.assertIsNone(m["shots"][1]["keyframe"])
        self.assertTrue(os.path.exists(os.path.join(d, "refs", "sheet.png")))
        prompts = LIB.read_json(os.path.join(d, m["folder"], "prompts.json"))
        self.assertEqual(prompts["shots"][0]["prompt"], "film still")

    def test_empty_library_message(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            LIB.show(LIB.idol_dir(self.P))
        self.assertIn("No library yet", buf.getvalue())


class RepeatCheck(unittest.TestCase):
    INDEX = {"mvs": [{"title": "Wish", "concept": {"palette": ["warm amber", "cream", "gold"]},
                      "shots": [{"name": "rooftop_sunset"}, {"name": "pier_dusk"}]}]}

    def test_flags_location_from_old_shot_names_and_palette(self):
        c = {"name": "x", "locations": ["rooftop at golden sunset", "greenhouse"], "outfits": [],
             "signature_shots": ["macro hand on fern"], "palette": ["amber", "cream", "moss"]}
        hits = CP.repeats(c, self.INDEX)
        self.assertIn(("locations", "rooftop at golden sunset", "rooftop_sunset", "Wish"), hits)
        self.assertTrue(any(h[0] == "palette" for h in hits))
        self.assertFalse(any(h[1] == "greenhouse" for h in hits))

    def test_schema_is_strict_for_codex(self):
        item = CP.CONCEPTS_SCHEMA["properties"]["concepts"]["items"]
        self.assertEqual(sorted(item["required"]), sorted(item["properties"]))
        self.assertFalse(item["additionalProperties"])


FAKE_CODEX = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write(json.dumps(a) + "\n")
if a[:2] == ["login", "status"]:
    print("Logged in using ChatGPT"); sys.exit(int(os.environ.get("FAKE_LOGIN_RC", "0")))
if a[:2] == ["exec", "--help"]:
    print("--ignore-user-config" if os.environ.get("FAKE_NEW") else "--sandbox"); sys.exit(0)
if a[:3] == ["mcp", "list", "--json"]:
    print(json.dumps([{"name": "cremi"}, {"name": "other-one"}])); sys.exit(0)
if a and a[0] == "exec":
    sys.stdin.read()
    open(a[a.index("-o") + 1], "w").write('{"ok": true}')
'''


class CodexBridge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = self.tmp.name
        exe = os.path.join(d, "codex"); write(exe, FAKE_CODEX)
        os.chmod(exe, os.stat(exe).st_mode | stat.S_IEXEC)
        self.log = os.path.join(d, "log.jsonl")
        self.env = {"PATH": d + os.pathsep + os.environ.get("PATH", ""), "FAKE_LOG": self.log}
        CB._STATE.clear()

    def tearDown(self):
        CB._STATE.clear(); self.tmp.cleanup()

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(l) for l in f]

    @unittest.skipIf(os.name == "nt", "the fake codex is a shebang script")
    def test_new_codex_ignores_user_config_and_locks_down(self):
        with mock.patch.dict(os.environ, dict(self.env, FAKE_NEW="1")):
            self.assertEqual(CB.ask_json("hi", {"type": "object"}), {"ok": True})
        ex = [c for c in self.calls() if c[0] == "exec" and "-o" in c][0]
        for flag in ("--ignore-user-config", "--ephemeral", "features.image_generation=false", "features.shell_tool=false"):
            self.assertIn(flag, ex)
        self.assertEqual(ex[ex.index("--sandbox") + 1], "read-only")
        self.assertIn("--output-schema", ex)

    @unittest.skipIf(os.name == "nt", "the fake codex is a shebang script")
    def test_old_codex_switches_every_mcp_server_off(self):
        with mock.patch.dict(os.environ, self.env):
            self.assertTrue(CB.status()[0])
            base = CB.status()[2]
        self.assertIn("mcp_servers.cremi.enabled=false", base)
        self.assertIn("mcp_servers.other-one.enabled=false", base)
        self.assertNotIn("--ignore-user-config", base)

    @unittest.skipIf(os.name == "nt", "the fake codex is a shebang script")
    def test_falls_back_when_not_signed_in_missing_or_disabled(self):
        with mock.patch.dict(os.environ, dict(self.env, FAKE_LOGIN_RC="1")):
            self.assertIsNone(CB.ask("hi"))
        CB._STATE.clear()
        with mock.patch.dict(os.environ, dict(self.env, LMV_NO_CODEX="1")):
            self.assertFalse(CB.status()[0])
        CB._STATE.clear()
        with mock.patch.dict(os.environ, {"PATH": self.tmp.name + "-none"}):
            self.assertEqual(CB.status()[:2], (False, "Codex CLI not installed"))


class VocalsFallback(unittest.TestCase):
    def test_no_demucs_returns_reason(self):
        with tempfile.TemporaryDirectory() as d:
            song = os.path.join(d, "song.mp3"); write(song, "x")
            with mock.patch.dict(sys.modules, {"demucs": None, "demucs.apply": None, "demucs.pretrained": None}):
                path, why = V.vocal_stem(song, os.path.join(d, "stems"))
        self.assertIsNone(path)
        self.assertTrue("not installed" in why or "Demucs" in why)


if __name__ == "__main__":
    unittest.main()
