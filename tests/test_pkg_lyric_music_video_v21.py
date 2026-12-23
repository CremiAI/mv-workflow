"""lyric-music-video package v2.1 — fixes after the 2026-12-08 test run:
a clip/keyframe submit that hung is NEVER sent again, cremi found on PATH, one-command install, CTC lyric alignment +
flags on doubtful lines, editing: no more dissolve, preview does not break, auto-EDL, Short 15–31 s.

Run: python3 -m unittest discover -s tests -v   (standard library; in-process fake cremi, 0 credits, no torch)
"""
import contextlib
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

os.environ["LYRIC_MV_IN_ENV"] = "1"   # never let _env.ensure() re-run the test process in a real skill env
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(REPO, "packages", "lyric-music-video", "scripts")
sys.path.insert(0, SCRIPTS)
import _env  # noqa: E402
import align_lyrics as AL  # noqa: E402
import auto_edl as AE  # noqa: E402
import credit_cap as CAP  # noqa: E402
import cremi_cli as C  # noqa: E402
import ctc_align as A  # noqa: E402
import make_clips as MC  # noqa: E402
import make_keyframes as MK  # noqa: E402
import setup as SETUP  # noqa: E402
import suno_lyrics as SL  # noqa: E402


def res(exit=0, j=None, stderr="", timed_out=False):
    text = "\n".join((j or {}).get("texts") or []) if j else ""
    return {"exit": exit, "json": j, "text": text, "stderr": stderr, "timed_out": timed_out}


TASK = "00000000-0000-4000-8000-000000000001"
SUBMITTED = res(j={"ok": True, "texts": [f"Video submitted. Task ID: {TASK}\nCredits charged: 35"]})
READY = res(j={"ok": True, "texts": ["Video ready. URL: https://media.cremi.ai/v/clip.mp4"]})
TIMEOUT = res(4, None, "Error: MCP error -32001: Request timed out")


class Classify(unittest.TestCase):
    def test_answers(self):
        self.assertEqual(C.classify(SUBMITTED)[0], C.OK)
        self.assertEqual(C.classify(SUBMITTED)[1]["task"], TASK)
        self.assertEqual(C.classify(SUBMITTED)[1]["charged"], 35)
        self.assertEqual(C.classify(READY)[1]["url"], "https://media.cremi.ai/v/clip.mp4")
        busy = res(4, {"ok": False, "texts": [], "error": "Too many generations already running"})
        self.assertEqual(C.classify(busy)[0], C.RETRY)
        self.assertEqual(C.classify(res(3, None, "Error: Could not connect to https://x: fetch failed"))[0], C.RETRY)
        poor = res(4, {"ok": False, "texts": [], "error": "Insufficient credits. Available: 21, Required: 35"})
        self.assertEqual(C.classify(poor)[0], C.REJECTED)
        self.assertEqual(C.classify(res(2, None, "Authentication failed (401)"))[0], C.REJECTED)

    def test_timeouts_and_odd_answers_are_unknown_never_retry(self):
        self.assertEqual(C.classify(TIMEOUT)[0], C.UNKNOWN)                    # the timed-out submit case
        self.assertEqual(C.classify(res(timed_out=True, stderr="no answer within 360 s"))[0], C.UNKNOWN)
        self.assertEqual(C.classify(res(4, None, "Error: fetch failed"))[0], C.UNKNOWN)   # after connect: may be sent
        self.assertEqual(C.classify(res(j={"ok": True, "texts": ["Accepted."]}))[0], C.UNKNOWN)

    def test_image_url_and_pending_image(self):
        img = res(j={"ok": True, "texts": ["Image: https://media.cremi.ai/mcp_image/a.png"]})
        self.assertEqual(C.classify(img, "image")[1]["url"], "https://media.cremi.ai/mcp_image/a.png")
        pend = res(j={"ok": True, "texts": [f"Still rendering. Task ID: {TASK}"]})
        kind, info = C.classify(pend, "image")
        self.assertEqual((kind, info["task"], info["url"]), (C.OK, TASK, None))

    def test_after_unknown_verdicts(self):
        with mock.patch.object(C, "balance", return_value=1199.0), mock.patch("time.sleep"):
            self.assertEqual(C.after_unknown(1234.0, 35), (1199.0, 35.0, "charged"))
        with mock.patch.object(C, "balance", return_value=1234.0), mock.patch("time.sleep"):
            self.assertEqual(C.after_unknown(1234.0, 35)[2], "not_charged")
        with mock.patch.object(C, "balance", return_value=None), mock.patch("time.sleep"):
            self.assertEqual(C.after_unknown(1234.0, 35)[2], "unknown")


class FindCremi(unittest.TestCase):
    def test_path_first_then_home_fallback(self):
        with mock.patch("shutil.which", return_value="/usr/local/bin/cremi"):
            self.assertEqual(C.find()[0], "/usr/local/bin/cremi")
        with tempfile.TemporaryDirectory() as home:
            exe = os.path.join(home, ".cremi", "bin", "cremi")
            os.makedirs(os.path.dirname(exe)); open(exe, "w").close()
            with mock.patch("shutil.which", return_value=None), mock.patch("os.path.expanduser", return_value=home):
                self.assertEqual(C.find(), [exe])
            os.remove(exe)
            with mock.patch("shutil.which", return_value=None), mock.patch("os.path.expanduser", return_value=home):
                self.assertIsNone(C.find())


class FakeCremi:
    """In-process stand-in for cremi_cli.run_tool / balance: answers from a script, counts every call."""

    def __init__(self, submits, balances, statuses=()):
        self.submits, self.balances, self.statuses = list(submits), list(balances), list(statuses)
        self.calls = []

    def run_tool(self, tool, params, timeout=330):
        self.calls.append(tool)
        if tool == "generate_video":
            return self.submits.pop(0)
        if tool == "get_video_task_status":
            return self.statuses.pop(0) if self.statuses else READY
        raise AssertionError(tool)

    def balance(self):
        return self.balances.pop(0) if self.balances else None


class MakeClipsMoney(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = self.d = self.tmp.name
        P = {"title": "T", "artist": "A", "video": {"credits_per_clip": 35}, "credit_cap": 1000,
             "shots": [{"n": 5, "name": "proscenium_low", "image_url": "https://x/k.png", "motion": "slow push",
                        "version": 2}]}
        with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
            json.dump(P, f)
        self.cwd = os.getcwd()

    def tearDown(self):
        os.chdir(self.cwd); self.tmp.cleanup()

    def run_mc(self, fake, *args):
        buf = io.StringIO()
        with mock.patch.object(C, "run_tool", fake.run_tool), mock.patch.object(C, "balance", fake.balance), \
                mock.patch("time.sleep"), mock.patch("urllib.request.urlretrieve") as dl, redirect_stdout(buf):
            try:
                code = MC.main([self.d, *args])
            except SystemExit as e:
                code = e.code
        return code, buf.getvalue(), dl

    def ledger(self):
        p = os.path.join(self.d, "credits.jsonl")
        return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []

    def test_timeout_is_never_resubmitted_and_the_charge_is_logged(self):
        fake = FakeCremi([TIMEOUT, SUBMITTED], [1234.0, 1199.0])
        code, out, _ = self.run_mc(fake)
        self.assertEqual(code, 3)
        self.assertEqual(fake.calls.count("generate_video"), 1)               # one submit, not two
        self.assertIn("NOT submitting it again", out)
        self.assertIn("clips/05_proscenium_low_v2.mp4", out)
        self.assertEqual([r["credits"] for r in self.ledger()], [35.0])
        unk = json.load(open(os.path.join(self.d, "clips", "unknown.json"), encoding="utf-8"))
        self.assertEqual(unk["5"]["verdict"], "charged")
        # a second run does not pay again either
        fake2 = FakeCremi([SUBMITTED], [1199.0])
        code, out, _ = self.run_mc(fake2)
        self.assertEqual((code, fake2.calls.count("generate_video")), (3, 0))

    def test_task_id_recovers_the_paid_clip_without_a_second_charge(self):
        self.run_mc(FakeCremi([TIMEOUT], [1234.0, 1199.0]))
        fake = FakeCremi([], [], [res(j={"ok": True, "texts": ["Still processing"]}), READY])
        code, out, dl = self.run_mc(fake, "--task", f"5={TASK}")
        self.assertEqual(code, 0)
        self.assertEqual(fake.calls, ["get_video_task_status", "get_video_task_status"])
        self.assertEqual(dl.call_args[0], ("https://media.cremi.ai/v/clip.mp4", "clips/05_proscenium_low_v2.mp4"))
        self.assertEqual(len(self.ledger()), 1)                                # logged once, at the timeout
        self.assertEqual(json.load(open(os.path.join(self.d, "clips", "unknown.json"), encoding="utf-8")), {})

    def test_uncharged_timeout_logs_nothing_and_resubmit_needs_only(self):
        code, out, _ = self.run_mc(FakeCremi([TIMEOUT], [1234.0, 1234.0]))
        self.assertEqual(code, 3); self.assertIn("nothing seems to have been charged", out)
        self.assertEqual(self.ledger(), [])
        self.assertIn("--only", str(self.run_mc(FakeCremi([], []), "--resubmit")[0]))
        fake = FakeCremi([SUBMITTED], [1234.0])
        code, _, _ = self.run_mc(fake, "--only", "5", "--resubmit")
        self.assertEqual((code, fake.calls.count("generate_video")), (0, 1))
        self.assertEqual([(r["credits"], r.get("task")) for r in self.ledger()], [(35, TASK)])

    def test_busy_server_is_retried_because_nothing_was_charged(self):
        busy = res(4, {"ok": False, "texts": [], "error": "Too many generations already running"})
        fake = FakeCremi([busy, SUBMITTED], [1234.0])
        code, _, _ = self.run_mc(fake)
        self.assertEqual((code, fake.calls.count("generate_video"), len(self.ledger())), (0, 2, 1))


class MakeKeyframesMoney(unittest.TestCase):
    def test_one_timeout_one_image_no_retry(self):
        with tempfile.TemporaryDirectory() as d:
            P = {"image": {"refs": ["https://x/sheet.png"]}, "credit_cap": 1000,
                 "shots": [{"n": 1, "name": "mirror", "prompt": "film still 1"},
                           {"n": 2, "name": "stage", "prompt": "film still 2"}]}
            with open(os.path.join(d, "project.json"), "w", encoding="utf-8") as f:
                json.dump(P, f)
            seen = []

            def call(args, timeout=360):
                seen.append(args[1])
                if args[1] == "film still 1":
                    return res(j={"ok": True, "texts": ["https://media.cremi.ai/mcp_image/one.png"]})
                return TIMEOUT
            cwd = os.getcwd()
            try:
                with mock.patch.object(C, "call", call), mock.patch.object(C, "balance", side_effect=[500.0, 476.0]), \
                        redirect_stdout(io.StringIO()):
                    code = MK.main([d])
            finally:
                os.chdir(cwd)
            self.assertEqual(code, 3)
            self.assertEqual(sorted(seen), ["film still 1", "film still 2"])          # each submitted once
            P = json.load(open(os.path.join(d, "project.json"), encoding="utf-8"))
            self.assertEqual(P["shots"][0]["image_url"], "https://media.cremi.ai/mcp_image/one.png")
            self.assertNotIn("image_url", P["shots"][1])
            ledger = [json.loads(l) for l in open(os.path.join(d, "credits.jsonl"), encoding="utf-8")]
            self.assertEqual([r["credits"] for r in ledger], [12, 12.0])          # the image + the unclear one
            self.assertIn("2", json.load(open(os.path.join(d, "build", "keyframes", "unknown.json"))))


class CreditCap(unittest.TestCase):
    """v2.2: nothing paid is sent without a cap, or over it (exit 3 / 4, same codes as the repo's money gates)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = self.tmp.name; self.cwd = os.getcwd()

    def tearDown(self):
        os.chdir(self.cwd); self.tmp.cleanup()

    def project(self, **extra):
        P = {"title": "T", "artist": "A", "video": {"credits_per_clip": 35}, "image": {"refs": ["https://x/s.png"]},
             "shots": [{"n": 1, "name": "a", "image_url": "https://x/k.png", "motion": "slow", "prompt": "still"}],
             **extra}
        with open(os.path.join(self.d, "project.json"), "w", encoding="utf-8") as f:
            json.dump(P, f)

    def run_main(self, module, *args):
        calls = []
        def run_tool(tool, params, timeout=330):
            calls.append(tool)
            return SUBMITTED if tool == "generate_video" else READY
        with mock.patch.object(C, "run_tool", run_tool), mock.patch("time.sleep"), \
                mock.patch.object(C, "call", lambda *a, **k: calls.append("image") or SUBMITTED), \
                mock.patch.object(C, "balance", lambda: 1000.0), mock.patch("urllib.request.urlretrieve"), \
                redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                code = module.main([self.d, *args])
            except SystemExit as e:
                code = e.code
        os.chdir(self.cwd)
        return code, calls, err.getvalue()

    def test_no_cap_sends_nothing(self):
        for module in (MC, MK):
            self.project()
            if module is MK:  # a keyframe is due only for a shot without an image yet
                P = json.load(open(os.path.join(self.d, "project.json"), encoding="utf-8"))
                P["shots"][0].pop("image_url")
                json.dump(P, open(os.path.join(self.d, "project.json"), "w", encoding="utf-8"))
            code, calls, err = self.run_main(module)
            self.assertEqual((code, calls), (CAP.NO_CAP, []), module.__name__)
            self.assertIn("no credit_cap", err)

    def test_over_cap_sends_nothing_and_counts_both_ledgers(self):
        self.project(credit_cap=60)
        with open(os.path.join(self.d, "credits.jsonl"), "w") as f:
            f.write(json.dumps({"credits": 12, "what": "keyframe"}) + "\n")
        with open(os.path.join(self.d, "spend-log.jsonl"), "w") as f:
            f.write(json.dumps({"credit": 20, "kind": "charge"}) + "\n")   # a moodboard through cremi-spend.py
        self.assertEqual(CAP.spent(self.d), 32)
        code, calls, err = self.run_main(MC)                               # 32 + 35 > 60
        self.assertEqual((code, calls), (CAP.OVER_CAP, []))
        self.assertIn("28 left", err)

    def test_within_cap_submits(self):
        self.project(credit_cap=100)
        code, calls, _ = self.run_main(MC)
        self.assertEqual((code, calls.count("generate_video")), (0, 1))

    def test_cli_set_and_check(self):
        self.project()
        script = os.path.join(SCRIPTS, "credit_cap.py")
        run = lambda *a: subprocess.run([sys.executable, "-I", script, self.d, *a], capture_output=True, text=True)
        self.assertEqual(run("check", "10").returncode, CAP.NO_CAP)
        self.assertEqual(run("set", "50", "--note", "agreed in chat").returncode, 0)
        P = json.load(open(os.path.join(self.d, "project.json"), encoding="utf-8"))
        self.assertEqual((P["credit_cap"], P["cap_history"][-1]["note"]), (50, "agreed in chat"))
        self.assertEqual(run("check", "50").returncode, 0)
        self.assertEqual(run("check", "51").returncode, CAP.OVER_CAP)


class CtcAligner(unittest.TestCase):
    V = {c: i for i, c in enumerate("-aeiou'*")}

    @staticmethod
    def rows(labels, ncls=8, star=7, weak=()):
        out = []
        for f, c in enumerate(labels):
            r = [math.log(0.01)] * ncls
            r[c] = math.log(0.6 if f in weak else 0.95); r[star] = 0.0
            out.append(r)
        return out

    def test_viterbi_needs_a_blank_between_repeats(self):
        lp = [r[:7] for r in self.rows([1, 1, 0, 1, 0])]
        path, _ = A.viterbi(lp, [1, 1])
        self.assertEqual(path, [0, 0, -1, 1, -1])
        self.assertEqual(A.viterbi(lp[:1], [1, 1]), (None, -math.inf))

    def test_star_skips_other_singing_and_start_by_keeps_it_near_whisper(self):
        lp = self.rows([0, 0, 0, 0, 1, 2, 0, 0, 1, 2, 0], weak=(4, 5))   # "ae" sung twice; the first copy weaker
        r = A.line_result(lp, [1, 2], 7, 0.02, 10.0)
        self.assertEqual(r["start"], 10.16)                         # free: the clearer second copy
        self.assertEqual(A.line_result(lp, [1, 2], 7, 0.02, 10.0, start_by=10.1)["start"], 10.08)
        self.assertGreater(r["conf"], 0.9)

    def test_tokens_romanize_vietnamese_and_curly_quotes(self):
        v = {c: i for i, c in enumerate("-abcdefghijklmnopqrstuvwxyz'*")}
        self.assertEqual(A.tokens("Đừng (đi) I’m", v), [v[c] for c in "dungdii'm"])


class LocateLines(unittest.TestCase):
    def test_repeat_sung_but_not_written_flags_both_neighbours(self):
        lines = [{"text": t, "section": "Chorus", "toks": [AL.norm(x) for x in t.split()]}
                 for t in ("Hold me higher", "I'm here, I'm here", "Through the fire")]
        heard = "Hold me higher I'm here, I'm here, I'm here through the fire".split()
        words = [{"w": w, "s": i * 0.5, "e": i * 0.5 + 0.4} for i, w in enumerate(heard)]
        r = AL.locate(lines, words)
        self.assertEqual((r[1]["fws"], r[1]["fwe"]), (1.5, 1.9))
        self.assertTrue(r[1]["extra"] and r[2]["extra"]); self.assertFalse(r[0]["extra"])
        self.assertEqual(r[1]["matched"], "4/4")

    def test_unheard_line_is_placed_between_neighbours(self):
        lines = [{"text": t, "section": "", "toks": [AL.norm(x) for x in t.split()]} for t in ("one two", "zzz", "four")]
        words = [{"w": "one", "s": 1.0, "e": 1.4}, {"w": "two", "s": 1.4, "e": 2.0}, {"w": "four", "s": 8.0, "e": 8.5}]
        r = AL.locate(lines, words)
        self.assertEqual((r[1]["s"], r[1]["fwe"], r[1]["ratio"]), (2.2, None, 0))


class SunoSkipsOwnBackups(unittest.TestCase):
    def test_timed_lines_backup_is_not_a_suno_file(self):
        with tempfile.TemporaryDirectory() as d:
            rows = [{"text": f"line {i} here", "section": "Chorus", "start": i, "end": i + 1} for i in range(9)]
            with open(os.path.join(d, "timed_lines_old.json"), "w", encoding="utf-8") as f:
                json.dump(rows, f)
            self.assertEqual(SL.find_timed_file(d), (None, []))


def tl(text, section, start, end):
    return {"text": text, "section": section, "start": start, "end": end}


SHOTS = [{"n": 1, "name": "a", "section": "Verse"}, {"n": 2, "name": "b", "section": "Verse"},
         {"n": 3, "name": "c", "section": "Chorus"}, {"n": 4, "name": "d", "section": "Chorus"}]


class AutoEdl(unittest.TestCase):
    LINES = [tl("v1", "Verse 1", 8.0, 11.0), tl("v2", "Verse 1", 11.5, 14.0), tl("v3", "Verse 1", 14.3, 18.0),
             tl("c1", "Chorus", 18.5, 20.5), tl("c2", "Chorus", 20.8, 23.0), tl("c3", "Chorus", 23.2, 26.0),
             tl("c4", "Chorus", 26.2, 29.5), tl("v4", "Verse 2", 40.0, 44.0), tl("c5", "Chorus", 45.0, 48.0)]

    def test_sections_from_headers_gaps_intro_outro(self):
        s = AE.sections(self.LINES, 60.0)
        self.assertEqual([x["kind"] for x in s], ["intro", "verse", "chorus", "break", "verse", "chorus", "outro"])
        self.assertEqual(s[3]["start"], 30.0)
        self.assertEqual(AE.sections([tl("x", "Pre-Chorus", 0.4, 3.0)], 5)[0], {"start": 0.0, "kind": "pre"})

    def test_cuts_follow_lines_with_shot_lengths_in_range(self):
        P = {"shots": SHOTS}
        new = AE.plan(P, self.LINES, 60.0)
        times = [e[0] for e in new["edl"]]
        self.assertEqual(times[0], 0.0)
        self.assertTrue(all(b - a <= 5.0 + 1e-6 for a, b in zip(times, times[1:] + [60.0])))
        for t in (8.0, 18.5, 40.0, 45.0):
            self.assertIn(t, times)
        shots = [e[1] for e in new["edl"]]
        self.assertTrue(all(a != b for a, b in zip(shots, shots[1:])))           # never the same shot twice in a row
        chorus = [e[1] for e in new["edl"] if 18.5 <= e[0] < 30.0]
        self.assertTrue(set(chorus) <= {3, 4})                                    # planned chorus shots first
        uses = {}
        for _, n, tail in new["edl"]:
            self.assertEqual(tail, uses.get(n, 0) % 2); uses[n] = uses.get(n, 0) + 1

    def test_title_cards_need_a_slot_else_tag(self):
        cards, tag = AE.titles(self.LINES, [], 60.0)
        self.assertEqual((cards[0], tag), ([0.4, 4.5], False))
        self.assertEqual(len(cards), 3)                                           # intro, the break, outro
        cards, tag = AE.titles([tl("x", "Chorus", 0.4, 30.0)], [], 30.5)
        self.assertEqual((cards, tag), ([], True))                                # starts on the voice

    def test_short_is_the_longest_chorus_within_15_to_31_s(self):
        s = AE.short(self.LINES, SHOTS, 60.0)
        self.assertEqual(s["in"], 18.4); self.assertAlmostEqual(s["out"], 33.4)   # chorus 11 s, stretched to 15
        long = [tl(f"c{i}", "Chorus", 10.0 + 3 * i, 12.5 + 3 * i) for i in range(14)]
        s = AE.short(long, SHOTS, 80.0)
        self.assertLessEqual(s["out"] - s["in"], 31.0); self.assertGreaterEqual(s["out"] - s["in"], 15.0)
        self.assertIsNone(AE.short([tl("v", "Verse", 1, 5)], SHOTS, 10))
        self.assertEqual(s["cuts"][0][3], None); self.assertNotIn("dissolve", json.dumps(s))


class RenderFixes(unittest.TestCase):
    SRC = open(os.path.join(SCRIPTS, "render.py"), encoding="utf-8").read()

    def test_no_dissolve_left_except_the_alias(self):
        code = [l for l in self.SRC.splitlines() if '"dissolve"' in l and not l.startswith("v2.1:")]
        self.assertEqual(len(code), 1); self.assertIn('ALIAS = {"dissolve": "fade"}', code[0])   # dissolve → fade
        self.assertIn('CALM_FX = ["fade", "hblur"]', self.SRC)

    def test_preview_caps_n_to_the_edl(self):
        self.assertIn("n = min(limit or len(EDL), len(EDL))", self.SRC)                         # preview of fewer shots


class Setup(unittest.TestCase):
    def test_requirements_core_and_extras(self):
        core, names = SETUP.requirements(set())
        self.assertEqual(names, {"librosa", "demucs"})
        self.assertIn("faster-whisper==1.2.1", core)
        self.assertTrue(any(c.startswith("av==") and int(c[4:].split(".")[0]) < 19 for c in core))      # av < 19
        self.assertFalse(any(c.startswith(("librosa", "demucs")) for c in core))
        self.assertTrue(any(c.startswith("demucs==") for c in SETUP.requirements({"demucs"})[0]))
        with open(SETUP.REQ, encoding="utf-8") as f:
            text = f.read().splitlines()
        for line in text:
            body = line.split("#")[0].strip()
            if body:
                self.assertIn("==", body)                                          # everything pinned

    def test_no_supported_python_explains_how_to_get_one(self):
        with mock.patch.object(SETUP, "candidates", return_value=["/usr/bin/python3.15"]), \
                mock.patch.object(SETUP, "probe", return_value=(3, 15)):
            with self.assertRaises(SystemExit) as e:
                SETUP.pick_python()
        self.assertIn("3.11, 3.12 or 3.13", str(e.exception)); self.assertIn("3.15", str(e.exception))

    def test_prefers_312_then_313(self):
        found = {"/a/python3.13": (3, 13), "/b/python3.12": (3, 12), "/c/python3.15": (3, 15)}
        with mock.patch.object(SETUP, "candidates", return_value=list(found)), \
                mock.patch.object(SETUP, "probe", side_effect=found.get):
            self.assertEqual(SETUP.pick_python(), ("/b/python3.12", (3, 12)))

    def test_env_paths_and_missing_packages_message(self):
        with mock.patch.dict(os.environ, {"LYRIC_MV_ENV": os.path.join("x", "env")}):
            self.assertTrue(_env.env_python().endswith(os.path.join("Scripts", "python.exe") if os.name == "nt"
                                                       else os.path.join("bin", "python")))
            with self.assertRaises(SystemExit) as e:
                _env.ensure(("surely_not_a_module_xyz",))
        self.assertIn("setup.py", str(e.exception))


if __name__ == "__main__":
    unittest.main()
