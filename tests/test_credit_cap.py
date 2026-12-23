"""The credit cap has teeth: no `credit_cap` in project.json ⇒ exit ≠ 0 BEFORE any paid cremi command.

Run: python3 -m unittest discover -s tests -v   (stdlib, 0 credits — a fake `cremi` first on PATH records every call;
Windows adds a `cremi.cmd` shim)
"""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAKE = os.path.join(REPO, ".claude", "skills", "mv-make", "scripts")
RENDER = os.path.join(REPO, ".claude", "skills", "mv-render-cremi", "scripts")
GATE = os.path.join(MAKE, "cremi-spend.py")
SUBMIT = os.path.join(RENDER, "cremi-submit.py")
PROJECT = os.path.join(MAKE, "project.py")
HOOK = os.path.join(REPO, ".claude", "hooks", "block-uncapped-cremi.py")

FAKE = textwrap.dedent("""\
    #!/usr/bin/env python3
    import json, os, sys
    a = sys.argv[1:]
    with open(os.environ["CREMI_LOG"], "a") as f:
        f.write(json.dumps(a) + "\\n")
    if "tools" in a:  # live image price: the Models block in the generate_image description (scripts/_live_prices.py)
        d = "Models:\\n  GPT:\\n    - gpt-image-2 — 1K=13, 2K=14, 4K=25 credits (need resolution)\\n"
        print(json.dumps([{"name": "generate_image", "description": d}]))
        sys.exit(0)
    if "--quote" in a:
        t = "Quote: 33 credits for minimax-h3 720p, 6s. Nothing was charged."
    elif "video" in a:
        t = "Video is still rendering.\\nTask ID: t-1\\nCredits charged: 33"
    else:
        t = "Image generated.\\nURL: https://example.invalid/a.png"
    print(json.dumps({"ok": True, "texts": [t]}))
    """)


def write(p, s):
    with open(p, "w") as f:
        f.write(s)


def read_jsonl(p):
    with open(p) as f:
        return [json.loads(l) for l in f if l.strip()]


def notices(stderr):
    return [l for l in stderr.splitlines() if l.startswith("notice:")]


class CreditCap(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        self.bin = os.path.join(d, "bin")
        os.makedirs(self.bin)
        fake = os.path.join(self.bin, "cremi")
        write(fake, FAKE)
        os.chmod(fake, 0o755)
        if os.name == "nt":  # Windows does not run shebangs: a .cmd shim calls python (PATHEXT finds cremi.cmd)
            write(fake + ".cmd", f'@"{sys.executable}" "{fake}" %*\n')
        self.log = os.path.join(d, "cremi-calls.jsonl")
        self.project = os.path.join(d, "mv", "test")
        os.makedirs(os.path.join(self.project, "prompts", "video"))
        self.env = dict(os.environ, PATH=self.bin + os.pathsep + os.environ.get("PATH", ""), CREMI_LOG=self.log)

    def tearDown(self):
        self.tmp.cleanup()

    def calls(self):
        return read_jsonl(self.log) if os.path.exists(self.log) else []

    def money_calls(self):
        return [c for c in self.calls() if ("image" in c or "video" in c) and "--quote" not in c]

    def cap(self, n):
        write(os.path.join(self.project, "project.json"), json.dumps({"slug": "test", "credit_cap": n}))

    def spend(self, n):
        with open(os.path.join(self.project, "spend-log.jsonl"), "a") as f:
            f.write(json.dumps({"id": "x", "credit": n}) + "\n")

    def run_py(self, script, *args):
        return subprocess.run([sys.executable, "-I", script, *args], env=self.env, capture_output=True, text=True)

    def gate(self, *cmd):
        return self.run_py(GATE, self.project, "--", "cremi", "--json", *cmd)

    IMG = ("image", "a koi", "--model", "gpt-image-2", "--resolution", "2K")
    VID = ("video", "a boat", "--model", "minimax-h3", "--duration", "6", "--image", "https://example.invalid/a.png")

    # --- no cap: stop before any cremi command ---
    def test_image_without_project_json(self):
        p = self.gate(*self.IMG)
        self.assertEqual(p.returncode, 3, p.stderr)
        self.assertEqual(self.calls(), [])

    def test_video_cap_null(self):
        self.cap(None)
        p = self.gate(*self.VID)
        self.assertEqual(p.returncode, 3, p.stderr)
        self.assertEqual(self.calls(), [], "not even --quote may run without a cap")

    def test_invalid_cap(self):
        for bad in (0, -5, "500", True):
            self.cap(bad)
            self.assertEqual(self.gate(*self.IMG).returncode, 3, bad)
        self.assertEqual(self.calls(), [])

    def test_cremi_submit_without_cap_even_with_cap_flag(self):
        p = self.run_py(SUBMIT, "submit", self.project, "--yes", "--cap", "500")
        self.assertEqual(p.returncode, 3, p.stderr)
        self.assertEqual(self.calls(), [])

    # --- with a cap ---
    def test_image_within_cap_runs_and_logs_spend(self):
        self.cap(100)
        p = self.gate(*self.IMG)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(self.money_calls()), 1)
        rec = read_jsonl(os.path.join(self.project, "spend-log.jsonl"))[-1]
        self.assertEqual(rec["credit"], 14)
        self.assertEqual((rec["kind"], rec["command"], rec["estimate"], rec["source"]),
                         ("charge", "image", 14, "cremi-spend"))

    def test_image_url_is_logged_and_asset_sheet_recorded(self):
        # --asset: the sheet's url lands in assets.json, so the scene image can send it as the identity reference
        self.cap(100)
        os.makedirs(os.path.join(self.project, "assets"))
        write(os.path.join(self.project, "assets", "assets.json"), json.dumps({"Mara": {"kind": "character", "url": ""}}))
        p = self.run_py(GATE, self.project, "--id", "sheet:mara", "--asset", "Mara", "--", "cremi", "--json",
                        *self.IMG, "-o", "assets/characters/mara/sheet.png")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Image generated.", p.stdout, "the CLI's own output is shown")
        self.assertLess(p.stderr.index("running cremi image now"), p.stderr.index("spent 14/100"))
        rec = read_jsonl(os.path.join(self.project, "spend-log.jsonl"))[-1]
        self.assertEqual(rec["url"], "https://example.invalid/a.png")
        with open(os.path.join(self.project, "assets", "assets.json")) as f:
            mara = json.load(f)["Mara"]
        self.assertEqual((mara["url"], mara["status"], mara["file"]),
                         ("https://example.invalid/a.png", "rendered", "assets/characters/mara/sheet.png"))

    def test_no_cap_message_names_the_script_path(self):
        p = self.gate(*self.IMG)
        self.assertEqual(p.returncode, 3)
        self.assertIn(os.path.join("mv-make", "scripts", "project.py") + " cap", p.stderr)

    def test_image_over_cap(self):
        self.cap(20)
        self.spend(10)
        p = self.gate(*self.IMG)
        self.assertEqual(p.returncode, 4, p.stderr)
        self.assertEqual(self.money_calls(), [])

    def test_image_without_live_price_stops(self):
        # the repo keeps no price table: a model missing from `cremi tools` ⇒ exit 5, nothing spent
        self.cap(100)
        p = self.gate("image", "a koi", "--model", "unknown-model", "--resolution", "2K")
        self.assertEqual(p.returncode, 5, p.stderr)
        self.assertEqual(self.money_calls(), [])
        self.assertEqual(self.gate("image", "a koi", "--model", "unknown-model").returncode, 5)
        p = self.run_py(GATE, self.project, "--estimate", "9", "--", "cremi", "--json", "image", "a koi",
                        "--model", "unknown-model")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(read_jsonl(os.path.join(self.project, "spend-log.jsonl"))[-1]["credit"], 9)

    def test_video_quotes_before_spending(self):
        self.cap(100)
        p = self.gate(*self.VID)
        self.assertEqual(p.returncode, 0, p.stderr)
        c = self.calls()
        self.assertIn("--quote", c[0])
        self.assertEqual(len(self.money_calls()), 1)
        rec = read_jsonl(os.path.join(self.project, "spend-log.jsonl"))
        self.assertEqual(rec[-1]["credit"], 33)

    def test_video_quote_over_cap(self):
        self.cap(30)
        self.assertEqual(self.gate(*self.VID).returncode, 4)
        self.assertEqual(self.money_calls(), [])

    def test_cli_cap_only_lowers_never_raises(self):
        self.cap(10)
        p = self.run_py(SUBMIT, "total", self.project, "--cap", "9999")
        self.assertIn("cap 10", p.stdout)

    # --- pre-0.15 project folders: upgraded in place, then capped the same way ---
    def old_project(self, cap, spent=None):
        write(os.path.join(self.project, "du-an.json"), json.dumps({"slug": "test", "khuon": "A", "tran_credit": cap}))
        if spent is not None:
            write(os.path.join(self.project, "so-chi.jsonl"),
                  json.dumps({"id": "x", "loai": "nop", "credit": spent, "nguon": "chi-cremi"}) + "\n")

    def test_old_project_cap_is_migrated_and_enforced(self):
        self.old_project(20, spent=10)
        p = self.gate(*self.IMG)  # 10 spent + 14 > 20
        self.assertEqual(p.returncode, 4, p.stderr)
        self.assertEqual(self.money_calls(), [])
        self.assertEqual(len([n for n in notices(p.stderr) if "upgraded pre-0.15 project" in n]), 1, p.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.project, "du-an.json")))
        with open(os.path.join(self.project, "project.json")) as f:
            self.assertEqual(json.load(f)["credit_cap"], 20)
        self.assertEqual(read_jsonl(os.path.join(self.project, "spend-log.jsonl"))[0]["kind"], "charge")

    def test_old_project_within_cap_runs(self):
        self.old_project(100)
        p = self.gate(*self.IMG)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(self.money_calls()), 1)
        self.assertEqual(read_jsonl(os.path.join(self.project, "spend-log.jsonl"))[-1]["credit"], 14)

    def test_old_project_without_cap_stops_before_cremi(self):
        self.old_project(None)
        p = self.gate(*self.IMG)
        self.assertEqual(p.returncode, 3, p.stderr)
        p = self.run_py(SUBMIT, "submit", self.project, "--yes")
        self.assertEqual(p.returncode, 3, p.stderr)
        self.assertEqual(self.calls(), [])

    # --- pre-0.15 command names: still work, one notice line per old token ---
    @unittest.skipUnless(os.path.exists(os.path.join(RENDER, "nop-cremi.py")), "pre-0.15 shims are not in the public tree")
    def test_old_subcommand_and_flag_still_work(self):
        self.cap(10)
        p = self.run_py(SUBMIT, "tong", self.project, "--tran", "9999")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("cap 10", p.stdout)
        self.assertEqual(len(notices(p.stderr)), 2, p.stderr)
        self.assertIn("'tong'", p.stderr)
        self.assertIn("'--tran'", p.stderr)
        write(os.path.join(self.project, "prompts", "video", "jobs.jsonl"),
              json.dumps({"id": "S01", "lane": "cremi", "model": "seedance-2.0", "duration": 5, "prompt": "x"}) + "\n")
        p = self.run_py(os.path.join(RENDER, "nop-cremi.py"), "nop", self.project, "--dong-y")  # not quoted ⇒ skipped
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("S01: skipped", p.stdout)
        self.assertEqual(len(notices(p.stderr)), 3, p.stderr)  # script name, subcommand, flag
        self.assertEqual(self.money_calls(), [])

    @unittest.skipUnless(os.path.exists(os.path.join(MAKE, "du-an.py")), "pre-0.15 shims are not in the public tree")
    def test_old_project_py_names(self):
        p = self.run_py(os.path.join(MAKE, "du-an.py"), "tran", self.project, "500", "--ghi-chu", "approved")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(notices(p.stderr)), 3, p.stderr)  # script name, subcommand, flag
        with open(os.path.join(self.project, "project.json")) as f:
            d = json.load(f)
        self.assertEqual(d["credit_cap"], 500)
        self.assertEqual(d["cap_history"][-1]["note"], "approved")
        self.assertEqual(d["workflow_log"][-1]["step"], "cap")

    @unittest.skipUnless(os.path.exists(os.path.join(MAKE, "chi-cremi.py")), "pre-0.15 shims are not in the public tree")
    def test_old_gate_name_and_flag(self):
        self.cap(100)
        p = self.run_py(os.path.join(MAKE, "chi-cremi.py"), self.project, "--uoc", "9", "--", "cremi", "--json",
                        "image", "a koi", "--model", "unknown-model")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(notices(p.stderr)), 2, p.stderr)
        self.assertEqual(read_jsonl(os.path.join(self.project, "spend-log.jsonl"))[-1]["credit"], 9)


class HookBlocksDirectCommands(unittest.TestCase):
    def hook(self, cmd):
        return subprocess.run([sys.executable, "-I", HOOK], input=json.dumps({"tool_input": {"command": cmd}}),
                              capture_output=True, text=True).returncode

    def test_blocks(self):
        for c in ('cremi image "a koi" --model gpt-image-2',
                  'cd mv/a && cremi --json video "$(cat p.txt)" --model minimax-h3 --duration 6',
                  'cremi --json run generate_video prompt=x model=seedance-2.0',
                  'CREMI_API_KEY=x cremi video "x"',
                  'npx @cremi_ai/cli image "x"',
                  'cremi.cmd image "x"', '& cremi.ps1 video "x" --model minimax-h3',
                  'Set-Location mv/a; cremi video "x"',
                  '.\\cremi.cmd image "x"', 'C:\\Users\\a\\AppData\\Roaming\\npm\\cremi.cmd image "x"',
                  '& C:\\npm\\cremi.ps1 video "x"',
                  'cremi --site https://cremi.ai image "x"', 'cremi --json --site https://x.cremi.ai video "x"',
                  # shell forms that once slipped past the hook
                  'cremi image x # cremi-spend.py', 'for p in a b; do cremi image "$p"; done',
                  'if true; then cremi video "x"; fi', '(cremi image "x")', '{ cremi image "x"; }',
                  'while read p; do cremi image "$p"; done < list.txt', 'time cremi image "x"',
                  'nohup cremi video "x" &', 'sudo -u me cremi image "x"', 'ls | xargs -n1 cremi image',
                  'timeout 60 cremi video "x"', 'bash -c "cremi image x"', "sh -c 'cd mv/a && cremi video x'",
                  # command substitution: the inner command is checked, and a --quote hidden inside it does not count
                  'echo "$(cremi image x)"', 'echo `cremi video x`', 'cremi video "$(echo --quote)" --model m',
                  'cremi video "$(cat p.txt)" --model minimax-h3 --image "$(cat u.txt)"'):
            self.assertEqual(self.hook(c), 2, c)

    def test_lets_through(self):
        for c in ('cremi video "x" --model minimax-h3 --quote',
                  'cremi --json run generate_video prompt=x quote_only=true',
                  'cremi --json run list_video_models', 'cremi tools --json', 'cremi video --help',
                  'cremi --json upload frames/S01.png', 'ls mv/', 'echo cremi image',
                  'python3 -I .claude/skills/mv-make/scripts/cremi-spend.py mv/a -- cremi image "x"',
                  'python3 -I .claude/skills/mv-render-cremi/scripts/cremi-submit.py submit mv/a --yes',
                  'python3 -I .claude/skills/mv-make/scripts/chi-cremi.py mv/a -- cremi image "x"',
                  'python3 -I .claude/skills/mv-render-cremi/scripts/nop-cremi.py nop mv/a --dong-y',
                  'cd mv/a && python3 -I ../../.claude/skills/mv-make/scripts/cremi-spend.py . -- cremi image "a; b"',
                  'grep -rn "cremi image" .claude/skills', 'time cremi video "x" --quote', 'bash -c "ls mv"',
                  # the quote line mv-video-prompt prints: the prompt is read from a file (blocked before 2026-12-22)
                  'cd mv/a && cremi video "$(cat prompts/video/S01.minimax-h3.txt)" --model minimax-h3 --duration 8 '
                  '--image "$(cat frames/S01.url)" --quote',
                  'cremi --json video `cat p.txt` --model seedance-2.5 --quote'):
            self.assertEqual(self.hook(c), 0, c)


if __name__ == "__main__":
    unittest.main()
