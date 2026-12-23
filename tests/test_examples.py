"""examples/: the sample project passes the storyboard check, teaches the rules it is meant to show (cuts on downbeats,
shot text sized for its video model), holds scene images until the character has a sheet, and the commands in
examples/README.md §1 run as written in a fresh checkout ($0).

The scripts run with a PATH whose only `cremi` is a fake that fails, so nothing reaches Cremi: no quote, no credits.
"""
import glob
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(REPO, ".claude", "skills")
EXAMPLE = os.path.join(REPO, "examples", "porch-light")
SHEET_URL = "https://example.invalid/mara-sheet.png"


def free_steps_block():
    """The first ```bash block after the '### 1.' heading of examples/README.md."""
    with open(os.path.join(REPO, "examples", "README.md"), encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"^### 1\..*?```bash\n(.*?)```", text, re.S | re.M)
    return m.group(1)


@unittest.skipIf(os.name == "nt", "the fake cremi is a sh script")
class PorchLight(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.proj = os.path.join(self.tmp.name, "porch-light")
        shutil.copytree(EXAMPLE, self.proj)
        self.bin = os.path.join(self.tmp.name, "bin")
        os.makedirs(self.bin)
        fake = os.path.join(self.bin, "cremi")
        with open(fake, "w") as f:
            f.write("#!/bin/sh\necho 'fake cremi: no network in tests' >&2\nexit 1\n")
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        os.symlink(sys.executable, os.path.join(self.bin, "python3"))  # the README's `python3` = this interpreter
        self.env = {**os.environ, "PATH": self.bin + os.pathsep + "/usr/bin:/bin"}

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, rel, *args):
        return subprocess.run([sys.executable, "-I", os.path.join(SKILLS, rel), *args], capture_output=True, text=True,
                              env=self.env, cwd=REPO)

    def give_mara_a_sheet(self):
        p = os.path.join(self.proj, "assets", "assets.json")
        with open(p) as f:
            assets = json.load(f)
        assets["Mara"].update(url=SHEET_URL, status="rendered")
        with open(p, "w") as f:
            json.dump(assets, f)

    def images(self, *extra):
        return self.run_script("mv-image-prompt/scripts/build-image-prompts.py",
                               os.path.join(self.proj, "storyboard.json"), *extra)

    def test_storyboard_check_has_no_errors(self):
        r = self.run_script("mv-storyboard/scripts/check-storyboard.py", os.path.join(self.proj, "storyboard.json"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("## ERRORS (0)", r.stdout)

    def test_every_cut_is_on_a_downbeat(self):
        with open(os.path.join(EXAMPLE, "song.json")) as f:
            downbeats = set(json.load(f)["downbeats_ms"])
        with open(os.path.join(EXAMPLE, "storyboard.json")) as f:
            scenes = json.load(f)["scenes"]
        for s in scenes:
            for shot in s["shots"]:
                at = s["audio_start_ms"] + round(shot["start"] * 1000)
                self.assertIn(at, downbeats, f"{s['id']} cut at {at} ms")

    def test_scene_images_are_held_until_the_character_has_a_sheet(self):
        r = self.images("--all")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        written = sorted(os.path.basename(p) for p in glob.glob(os.path.join(self.proj, "prompts", "image", "S*.txt")))
        self.assertEqual(written, ["S01.txt", "S02.txt", "S03.txt"])
        self.assertIn("HELD", r.stdout)
        self.assertIn("build_sheet_prompt.py", r.stdout, "says how to make the sheet")
        self.assertNotIn("-- cremi image", r.stdout, "no paid scene command before the sheet exists")
        self.assertFalse(os.path.exists(os.path.join(self.proj, "prompts", "image", "jobs.jsonl")))
        with open(os.path.join(self.proj, "prompts", "image", "S01.txt")) as f:
            self.assertIn("Identity lock — Mara, apparent age mid 60s, short grey hair", f.read())

    def test_with_a_sheet_the_scene_command_sends_it_through_the_money_gate(self):
        self.give_mara_a_sheet()
        r = self.images("--scene", "S01")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("HELD", r.stdout)
        self.assertIn("cremi-spend.py . --id S01 -- cremi image", r.stdout)
        self.assertIn(f"--reference {SHEET_URL}", r.stdout)
        with open(os.path.join(self.proj, "prompts", "image", "S01.txt")) as f:
            self.assertIn("Image 1 is the character sheet for Mara", f.read())

    def test_allow_no_sheet_prints_the_command_with_a_warning(self):
        r = self.images("--scene", "S01", "--allow-no-sheet")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("-- cremi image", r.stdout)
        self.assertIn("NO SHEET", r.stdout)

    def test_sheet_prompt_builds_and_records_the_url_through_the_gate(self):
        r = self.run_script("mv-character-sheet/scripts/build_sheet_prompt.py", self.proj)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(self.proj, "assets", "characters", "mara", "prompt.txt")) as f:
            self.assertIn("Locked identity: apparent age mid 60s", f.read())
        with open(os.path.join(self.proj, "assets", "sheet-commands.sh")) as f:
            self.assertIn("--asset Mara --", f.read())

    def test_h3_prompts_are_in_the_word_range_once_the_sheet_exists(self):
        self.give_mara_a_sheet()
        r = self.run_script("mv-video-prompt/scripts/build-video-prompts.py", os.path.join(self.proj, "storyboard.json"),
                            "--all")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("suggested range", r.stdout)
        self.assertEqual(len(glob.glob(os.path.join(self.proj, "prompts", "video", "S*.minimax-h3.txt"))), 3)

    def test_video_prompts_build_for_a_text_model(self):
        r = self.run_script("mv-video-prompt/scripts/build-video-prompts.py", os.path.join(self.proj, "storyboard.json"),
                            "--all", "--model", "seedance-2.5")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("ERROR", r.stdout + r.stderr)
        written = glob.glob(os.path.join(self.proj, "prompts", "video", "S*.seedance-2.5.txt"))
        self.assertEqual(len(written), 3)

    def test_readme_free_steps_run_as_written_in_a_fresh_checkout(self):
        root = os.path.join(self.tmp.name, "clone")  # a clone has no mv/ folder
        os.makedirs(root)
        for name in (".claude", "scripts", "examples"):
            os.symlink(os.path.join(REPO, name), os.path.join(root, name))
        r = subprocess.run(["sh", "-e", "-c", free_steps_block()], cwd=root, env=self.env, capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        proj = os.path.join(root, "mv", "porch-light")
        for rel in ("storyboard-check.md", "prompts/image/S01.txt", "assets/characters/mara/prompt.txt",
                    "assets/sheet-commands.sh"):
            self.assertTrue(os.path.isfile(os.path.join(proj, rel)), rel)

    def test_example_has_no_cap_so_nothing_can_be_paid(self):
        self.assertFalse(os.path.exists(os.path.join(EXAMPLE, "project.json")))
        self.assertEqual(sorted(os.listdir(EXAMPLE)), ["README.md", "assets", "song.json", "storyboard.json"])


if __name__ == "__main__":
    unittest.main()
