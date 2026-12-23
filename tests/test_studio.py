"""Studio shortcut path: dry run up to the quote table with a fake `cremi`, the song slices add up exactly to the
selected section, no cap => stop before any paid command, the assembly comes out at the exact length. Needs ffmpeg;
0 credits.

Run: python3 -m unittest discover -s tests -v
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PT = os.path.join(REPO, ".claude", "skills", "mv-short-studio", "scripts", "studio.py")
FAKE = textwrap.dedent("""\
    #!/usr/bin/env python3
    import json, os, re, sys
    a = sys.argv[1:]
    with open(os.environ["CREMI_LOG"], "a") as f:
        f.write(json.dumps(a) + "\\n")
    if "upload" in a:
        print(json.dumps({"ok": True, "url": "https://example.invalid/" + os.path.basename(a[-1])}))
    elif "--quote" in a:
        m, d = a[a.index("--model") + 1], int(a[a.index("--duration") + 1])
        print(f"Quote: {d * 6} credits for {m} 720p, {d}s. Nothing was charged.")
    else:
        print(json.dumps({"ok": True, "texts": ["Credits charged: 14"]}))
    """)
HAS_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")


def ff(*a):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a], check=True)


@unittest.skipUnless(HAS_FFMPEG, "needs ffmpeg + ffprobe")
class StudioShortcut(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.song = os.path.join(cls.tmp, "song.mp3")
        ff("-f", "lavfi", "-i", "sine=frequency=440:duration=40", "-ar", "44100", cls.song)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.d = tempfile.mkdtemp(dir=self.tmp)
        self.bin = os.path.join(self.d, "bin")
        os.makedirs(self.bin)
        fake = os.path.join(self.bin, "cremi")
        with open(fake, "w") as f:
            f.write(FAKE)
        os.chmod(fake, 0o755)
        if os.name == "nt":
            with open(fake + ".cmd", "w") as f:
                f.write(f'@"{sys.executable}" "{fake}" %*\n')
        self.log = os.path.join(self.d, "cremi.jsonl")
        self.fake_env = dict(os.environ, PATH=self.bin + os.pathsep + os.environ.get("PATH", ""), CREMI_LOG=self.log)
        self.project = os.path.join(self.d, "mv", "test")

    def run_studio(self, *a):
        return subprocess.run([sys.executable, "-I", PT, *a], capture_output=True, text=True, encoding="utf-8",
                              env=self.fake_env, cwd=REPO)

    def calls(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(x) for x in f if x.strip()]

    def create(self, start="5", end="35.5"):
        r = self.run_studio("create", self.project, "--song", self.song, "--from", start, "--to", end, "--name", "Mai",
                            "--character", "a woman in her twenties with a short black bob and a cream knit sweater")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.project, "studio.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_slices_add_up_to_selected_section(self):
        cfg = self.create()
        self.assertEqual([x["id"] for x in cfg["slices"]], ["L01", "L02", "L03"])  # 30.5 s => 3 slices <= 15 s
        total = 0
        for x in cfg["slices"]:
            r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-count_packets", "-show_entries",
                                "stream=duration_ts,sample_rate", "-of", "json", os.path.join(self.project, x["file"])],
                               capture_output=True, text=True)
            s = json.loads(r.stdout)["streams"][0]
            self.assertEqual(int(s["sample_rate"]), 48000)
            self.assertLessEqual(int(s["duration_ts"]) / 48000, 15.0)
            total += int(s["duration_ts"])
        self.assertEqual(total, round(30.5 * 48000))  # 0 samples off
        self.assertEqual(self.calls(), [])  # create does not call cremi

    def test_dry_run_to_quote_table(self):
        self.create()
        self.assertEqual(self.run_studio("upload", self.project).returncode, 0)
        # Windows: the fake cremi is cremi.cmd, and the H3 prompt contains `<Audio 1>` — _cremi_argv refuses to pass `< >`
        # through cmd.exe (a real machine calls node + the package JS, not the .cmd) => on Windows dry-run without --quote
        win = os.name == "nt"
        r = self.run_studio("quote", self.project, *(["--no-quote"] if win else []))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.project, "prompts", "video", "jobs.jsonl"), encoding="utf-8") as f:
            jobs = [json.loads(x) for x in f if x.strip()]
        self.assertEqual(len({j["id"] for j in jobs}), 3 * 3)  # each slice × 3 models
        self.assertTrue(all(j["lane"] == "cremi" and "--audio" in j["cmd"] and (win or j["credit_quote"]) for j in jobs))
        with open(os.path.join(self.project, "quote.md"), encoding="utf-8") as f:
            table = f.read()
        for k in ("cr/s", "Total", "$", "NOT SET"):
            self.assertIn(k, table)
        self.assertFalse([c for c in self.calls() if ("image" in c or "video" in c) and "--quote" not in c])

    def test_no_cap_stops_before_paid_command(self):
        self.create()
        r = self.run_studio("images", self.project)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertFalse([c for c in self.calls() if "image" in c or "video" in c])

    def test_assemble_exact_length(self):
        cfg = self.create("2", "21")
        for x in cfg["slices"]:
            ff("-f", "lavfi", "-i", "testsrc=size=720x1280:rate=24:duration=10", "-pix_fmt", "yuv420p",
               os.path.join(self.project, "clips", f"{x['id']}.minimax-h3-lite.mp4"))
        r = self.run_studio("assemble", self.project, "--model", "minimax-h3-lite")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("≤ 1 frame", r.stdout)


if __name__ == "__main__":
    unittest.main()
