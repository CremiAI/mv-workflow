"""Provenance of every MV: project.json knows the branch/version/commit, warns on a branch change, a ZIP copy does not
crash, an exported file carries its source and can be read back, and `mv/` is not in git so switching branches does not
lose a project.

Run: python3 -m unittest discover -s tests -v   (stdlib + git + ffmpeg, 0 credits; synthetic testsrc clip)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = os.path.join(".claude", "skills", "mv-make", "scripts", "project.py")
ASSEMBLE = os.path.join(".claude", "skills", "mv-edit", "scripts", "assemble-mv.py")
COPY = [PROJECT, ASSEMBLE, os.path.join("scripts", "_workflow_source.py"), os.path.join("scripts", "_legacy_names.py"),
        os.path.join("scripts", "_project_migration.py"), "VERSION", ".gitignore"]
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
HAS_GIT = shutil.which("git") is not None
HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
BRANCH = "my-branch"


def read(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


class WorkflowSource(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "wf")
        for p in COPY:  # minimal copy of the repo: same layout, the real .gitignore
            os.makedirs(os.path.dirname(os.path.join(self.root, p)) or self.root, exist_ok=True)
            shutil.copy2(os.path.join(REPO, p), os.path.join(self.root, p))
        self.env = dict(os.environ, **GIT_ENV)
        with open(os.path.join(REPO, "VERSION")) as f:
            self.version = f.read().strip()

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *a):
        return subprocess.run(["git", "-C", self.root, *a], env=self.env, capture_output=True, text=True, check=True).stdout

    def repo(self):
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-qm", "init")

    def run_py(self, script, *a, env=None):
        return subprocess.run([sys.executable, "-I", os.path.join(self.root, script), *a], cwd=self.root,
                              env=env or self.env, capture_output=True, text=True)

    def create(self, slug="test", env=None):
        p = self.run_py(PROJECT, "create", f"mv/{slug}", env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        return read(os.path.join(self.root, "mv", slug, "project.json"))

    # --- a. create writes the workflow block ---
    @unittest.skipUnless(HAS_GIT, "needs git")
    def test_create_records_branch_version_commit(self):
        self.repo()
        d = self.create()
        w = d["workflow"]
        self.assertEqual(w["branch"], "main")
        self.assertEqual(w["version"], self.version)
        self.assertEqual(w["commit"], self.git("rev-parse", "--short=12", "HEAD").strip())
        self.assertIs(w["dirty"], False, "mv/ is gitignored ⇒ creating a project does not dirty the repo")
        self.assertEqual(d["workflow_log"][0]["step"], "create")
        self.assertIn("at", d["workflow_log"][0])
        self.assertEqual((d["template"], d["mv_type"], d["credit_cap"], d["cap_history"]), ("A", "no_lipsync", None, []))
        self.assertIn("created_at", d)

    @unittest.skipUnless(HAS_GIT, "needs git")
    def test_dirty_when_a_skill_is_edited(self):
        self.repo()
        with open(os.path.join(self.root, "VERSION"), "a") as f:
            f.write("\n")
        self.assertIs(self.create()["workflow"]["dirty"], True)

    # --- b. an update through project.py appends a log entry ---
    @unittest.skipUnless(HAS_GIT, "needs git")
    def test_cap_appends_log_entry(self):
        self.repo()
        self.create()
        p = self.run_py(PROJECT, "cap", "mv/test", "500")
        self.assertEqual(p.returncode, 0, p.stderr)
        log = read(os.path.join(self.root, "mv", "test", "project.json"))["workflow_log"]
        self.assertEqual([x["step"] for x in log], ["create", "cap"])
        self.assertEqual(log[1]["branch"], "main")

    # --- c. status prints the branch, warns on a branch change ---
    @unittest.skipUnless(HAS_GIT, "needs git")
    def test_status_warns_on_branch_change(self):
        self.repo()
        self.create()
        p = self.run_py(PROJECT, "status", "mv/test")
        self.assertIn("branch main", p.stdout)
        self.assertNotIn("Branch changed", p.stdout)
        n = len(read(os.path.join(self.root, "mv", "test", "project.json"))["workflow_log"])
        self.assertEqual(n, 1, "status writes no log entry when the source did not change")
        self.git("switch", "-qc", BRANCH)
        p = self.run_py(PROJECT, "status", "mv/test")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Branch changed", p.stdout)
        self.assertIn(BRANCH, p.stdout)
        log = read(os.path.join(self.root, "mv", "test", "project.json"))["workflow_log"]
        self.assertEqual(log[-1]["branch"], BRANCH)
        self.assertTrue(log[-1]["step"].startswith("status"))

    # --- d. no git / ZIP copy ---
    def test_zip_copy_does_not_crash(self):
        w = self.create()["workflow"]  # the temp folder is not a repo
        self.assertEqual(w, {"branch": "zip", "version": self.version, "commit": None, "dirty": None})
        p = self.run_py(PROJECT, "status", "mv/test")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("branch zip", p.stdout)

    @unittest.skipUnless(HAS_GIT, "needs git")
    def test_git_dir_but_no_git_command(self):
        self.repo()
        empty = os.path.join(self.tmp.name, "empty-bin")
        os.makedirs(empty)
        w = self.create(env=dict(self.env, PATH=empty))["workflow"]
        self.assertIsNone(w["branch"])
        self.assertEqual(w["version"], self.version)

    def test_old_project_without_source(self):
        os.makedirs(os.path.join(self.root, "mv", "old"))
        with open(os.path.join(self.root, "mv", "old", "project.json"), "w") as f:
            json.dump({"slug": "old", "credit_cap": None}, f)
        p = self.run_py(PROJECT, "status", "mv/old")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("has no record of the workflow version", p.stdout)

    # --- e. mv/ is gitignored: switching branches does not lose a project ---
    @unittest.skipUnless(HAS_GIT, "needs git")
    def test_mv_gitignored_survives_branch_switch(self):
        self.repo()
        self.git("switch", "-qc", "published")
        with open(os.path.join(self.root, "README.md"), "w") as f:
            f.write("published\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "published only")
        self.git("switch", "-q", "main")
        self.create()
        os.makedirs(os.path.join(self.root, "mv", "test", "clips"), exist_ok=True)
        with open(os.path.join(self.root, "mv", "test", "clips", "S01.mp4"), "wb") as f:
            f.write(b"x" * 64)
        self.assertEqual(self.git("status", "--porcelain"), "", "mv/ must not show in git status")
        self.assertIn("mv/test/project.json", self.git("check-ignore", "mv/test/project.json"))
        for b in ("published", "main", "published"):
            self.git("switch", "-q", b)
            self.assertTrue(os.path.exists(os.path.join(self.root, "mv", "test", "project.json")), b)
            self.assertTrue(os.path.exists(os.path.join(self.root, "mv", "test", "clips", "S01.mp4")), b)
        self.assertNotIn("mv/", self.git("clean", "-nd"), "git clean (without -x) must not touch mv/")

    def test_real_gitignore_excludes_mv(self):
        with open(os.path.join(REPO, ".gitignore")) as f:
            self.assertIn("mv/", [x.strip() for x in f])

    # --- 4. mv-edit export: metadata + edl.json + read back ---
    @unittest.skipUnless(HAS_GIT and HAS_FFMPEG, "needs git + ffmpeg")
    def test_export_records_source_and_reads_back(self):
        self.repo()
        self.git("switch", "-qc", BRANCH)
        self.create()
        D = os.path.join(self.root, "mv", "test")
        src = os.path.join(D, "edit", "grade.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24:duration=1",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-shortest", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", src], check=True)
        with open(os.path.join(D, "edit", "edl.json"), "w") as f:
            json.dump({"fps": 24, "audio": "audio/test.mp3", "segments": [], "transitions": []}, f)
        dst = os.path.join(D, "edit", "mv.mp4")
        p = self.run_py(ASSEMBLE, "export", src, dst)
        self.assertEqual(p.returncode, 0, p.stderr)
        commit = self.git("rev-parse", "--short=12", "HEAD").strip()
        c = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=comment", "-of",
                            "default=nw=1:nk=1", dst], capture_output=True, text=True).stdout.strip()
        self.assertEqual(c, f"cremi-mv-workflow {BRANCH} {self.version} {commit}")
        p = self.run_py(PROJECT, "source", dst, "--json")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), {"branch": BRANCH, "version": self.version, "commit": commit,
                                                "dirty": False})
        edl = read(os.path.join(D, "edit", "edl.json"))
        self.assertEqual(edl["workflow"]["branch"], BRANCH)
        self.assertEqual(edl["workflow"]["export"], "edit/mv.mp4")
        log = read(os.path.join(D, "project.json"))["workflow_log"]
        self.assertEqual(log[-1]["step"], "mv-edit export")
        # the vertical Shorts cut carries the source too
        vertical = os.path.join(D, "edit", "shorts", "v1.mp4")
        p = self.run_py(ASSEMBLE, "vertical", dst, vertical, "--t0", "0", "--t1", "1")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(BRANCH, self.run_py(PROJECT, "source", vertical).stdout)
        # a file the workflow did not export ⇒ exit 1, no crash
        p = self.run_py(PROJECT, "source", src)
        self.assertEqual(p.returncode, 1)
        self.assertIn("no workflow source", p.stdout)


if __name__ == "__main__":
    unittest.main()
