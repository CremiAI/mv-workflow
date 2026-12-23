"""Opt-in global install of one skill (install-global.py) and update = pull the repo (update.py).
stdlib + git, 0 credits, temporary HOME.

Run: python3 -m unittest discover -s tests -v
"""
import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALL = os.path.join(REPO, "scripts", "install-global.py")
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
_spec = importlib.util.spec_from_file_location("lint_skills", os.path.join(REPO, "scripts", "lint-skills.py"))
LINT = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(LINT)


def snapshot(root):
    """{relative path: hash} of the whole tree (empty folders included) — to compare before/after."""
    out = {}
    for d, ds, fs in os.walk(root):
        for fn in fs:
            p = os.path.join(d, fn)
            with open(p, "rb") as f:
                out[os.path.relpath(p, root)] = hashlib.sha256(f.read()).hexdigest()
        for dn in ds:
            out.setdefault(os.path.relpath(os.path.join(d, dn), root) + "/", "dir")
    return out


def write(p, s, mode="w"):
    with open(p, mode, encoding="utf-8") as f:
        f.write(s)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


class GlobalInstall(unittest.TestCase):
    script = INSTALL

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "CODEX_HOME")}
        self.env.update(HOME=self.home, USERPROFILE=self.home)
        own = os.path.join(self.home, ".claude", "skills", "my-own")
        os.makedirs(own)
        write(os.path.join(own, "SKILL.md"), "---\nname: my-own\ndescription: x\n---\n")

    def tearDown(self):
        shutil.rmtree(self.home, ignore_errors=True)

    def run_it(self, *a):
        return subprocess.run([sys.executable, "-I", self.script, *a], capture_output=True, text=True,
                              encoding="utf-8", env=self.env)

    def test_install_one_then_remove_restores_home(self):
        before = snapshot(self.home)
        r = self.run_it("install", "mv-storyboard")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        listed = sorted(os.listdir(os.path.join(self.home, ".claude", "skills")))
        self.assertEqual(listed, ["cremi-mv-storyboard", "my-own"])  # exactly 1 new entry, cremi- prefix
        target = os.path.join(self.home, ".claude", "skills", "cremi-mv-storyboard")
        self.assertIn("\nname: cremi-mv-storyboard\n", read(os.path.join(target, "SKILL.md")))
        self.assertTrue(os.path.isfile(os.path.join(target, ".cremi-install.json")))
        self.assertIn("cremi-mv-storyboard", self.run_it("list").stdout)
        self.assertEqual(self.run_it("install", "mv-storyboard").returncode, 3)  # already there => no overwrite
        r = self.run_it("remove", "mv-storyboard")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(snapshot(self.home), before)

    def test_never_overwrites_a_skill_with_the_same_name(self):
        target = os.path.join(self.home, ".claude", "skills", "cremi-mv-edit")
        os.makedirs(target)
        write(os.path.join(target, "SKILL.md"), "the user's own")
        before = snapshot(self.home)
        self.assertEqual(self.run_it("install", "mv-edit").returncode, 3)
        self.assertEqual(self.run_it("remove", "mv-edit").returncode, 4)  # no record => nothing deleted
        self.assertEqual(snapshot(self.home), before)

    def test_remove_stops_when_the_user_edited_a_file(self):
        self.assertEqual(self.run_it("install", "mv-clip-qa", "--agent", "codex").returncode, 0)
        p = os.path.join(self.home, ".codex", "skills", "cremi-mv-clip-qa", "SKILL.md")
        write(p, "\nmy note\n", "a")
        self.assertEqual(self.run_it("remove", "mv-clip-qa", "--agent", "codex").returncode, 4)
        self.assertTrue(os.path.exists(p))

    def test_no_install_everything_command(self):
        self.assertNotRegex(read(INSTALL), r"--all|--tat-ca|cai-het|install-all")
        self.assertNotEqual(self.run_it("install", "all").returncode, 0)

    def test_old_subcommands_still_work(self):
        before = snapshot(self.home)
        r = self.run_it("cai", "mv-storyboard")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("'cai' is deprecated, use 'install'", r.stderr)
        self.assertIn("cremi-mv-storyboard", self.run_it("ds").stdout)
        r = self.run_it("go", "mv-storyboard")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(snapshot(self.home), before)

    def test_old_record_name_is_still_removable(self):
        self.assertEqual(self.run_it("install", "mv-storyboard").returncode, 0)
        target = os.path.join(self.home, ".claude", "skills", "cremi-mv-storyboard")
        os.replace(os.path.join(target, ".cremi-install.json"), os.path.join(target, ".cremi-cai.json"))
        self.assertIn("cremi-mv-storyboard", self.run_it("list").stdout)
        r = self.run_it("remove", "mv-storyboard")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(target))


class GlobalInstallKeepsGate(unittest.TestCase):
    """The installed copy keeps the gate sentence lint-skills.py checks, renames `name:` and names the source repo.
    Runs on a temporary repo so it does not depend on the wording of the real skills."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.repo = os.path.join(self.tmp, "wf")
        os.makedirs(os.path.join(self.repo, "scripts"))
        for f in ("install-global.py", "_legacy_names.py", "_workflow_source.py"):
            shutil.copy(os.path.join(REPO, "scripts", f), os.path.join(self.repo, "scripts"))
        os.makedirs(os.path.join(self.repo, ".claude", "skills", "mv-x", "scripts"))
        self.desc = LINT.GATE + " (Cremi MV workflow, projects in mv/<slug>/). Make an MV."
        write(os.path.join(self.repo, ".claude", "skills", "mv-x", "SKILL.md"),
              f"---\nname: mv-x\ndescription: {self.desc}\n---\n\n# mv-x\n\nRun `python3 -I scripts/doctor.py`.\n")
        write(os.path.join(self.repo, ".claude", "skills", "mv-x", "scripts", "a.py"), "print(1)\n")
        write(os.path.join(self.repo, "VERSION"), "9.9.9\n")
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_CONFIG_DIR", "CODEX_HOME")}
        self.env.update(HOME=self.home, USERPROFILE=self.home)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_installed_copy_keeps_gate_sentence(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(self.repo, "scripts", "install-global.py"), "install",
                            "mv-x"], capture_output=True, text=True, encoding="utf-8", env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        sk = read(os.path.join(self.home, ".claude", "skills", "cremi-mv-x", "SKILL.md"))
        head = LINT.read_frontmatter(os.path.join(self.home, ".claude", "skills", "cremi-mv-x", "SKILL.md"))
        self.assertEqual(head["name"], "cremi-mv-x")
        self.assertEqual(head["description"], self.desc)
        self.assertTrue(head["description"].startswith(LINT.GATE))
        self.assertIn(f"Global install of `mv-x` from cremi-mv-workflow 9.9.9 (repo: `{self.repo}`)", sk)
        self.assertIn("Run `python3 -I scripts/doctor.py`.", sk)  # commands untouched: they run from the repo root


class Update(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.env = dict(os.environ, **GIT_ENV)
        self.origin = os.path.join(self.d, "origin")
        self.clone = os.path.join(self.d, "clone")
        os.makedirs(os.path.join(self.origin, "scripts"))
        shutil.copy(os.path.join(REPO, "scripts", "update.py"), os.path.join(self.origin, "scripts"))
        self.put("VERSION", "0.1.0\n")
        self.put("CHANGELOG.md", "# Changelog\n\n## 0.1.0 — a\n\n- first\n")
        self.g(self.origin, "init", "-q", "-b", "main")
        self.g(self.origin, "add", "-A")
        self.g(self.origin, "commit", "-qm", "c1")
        self.g(self.d, "clone", "-q", self.origin, self.clone)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def put(self, f, s):
        write(os.path.join(self.origin, f), s)

    def g(self, cwd, *a):
        subprocess.run(["git", *a], cwd=cwd, env=self.env, check=True, capture_output=True)

    def run_it(self, *a):
        return subprocess.run([sys.executable, "-I", os.path.join(self.clone, "scripts", "update.py"), *a],
                              capture_output=True, text=True, encoding="utf-8", env=self.env)

    def test_up_to_date(self):
        r = self.run_it()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("nothing new", r.stdout)

    def test_new_version_prints_changelog(self):
        self.put("VERSION", "0.2.0\n")
        self.put("CHANGELOG.md", "# Changelog\n\n## 0.2.0 — b\n\n- add the studio\n\n## 0.1.0 — a\n\n- first\n")
        self.g(self.origin, "commit", "-qam", "c2")
        r = self.run_it("--check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("0.1.0 -> 0.2.0", r.stdout)
        self.assertEqual(read(os.path.join(self.clone, "VERSION")).strip(), "0.1.0")  # --check changes nothing
        r = self.run_it()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("0.1.0 -> 0.2.0", r.stdout)
        self.assertIn("add the studio", r.stdout)
        self.assertNotIn("- first", r.stdout)
        self.assertEqual(read(os.path.join(self.clone, "VERSION")).strip(), "0.2.0")

    def test_uncommitted_edit_stops(self):
        self.put("VERSION", "0.2.0\n")
        self.g(self.origin, "commit", "-qam", "c2")
        write(os.path.join(self.clone, "CHANGELOG.md"), "hand edit\n", "a")
        r = self.run_it()
        self.assertEqual(r.returncode, 3)
        self.assertEqual(read(os.path.join(self.clone, "VERSION")).strip(), "0.1.0")
        self.assertIn("hand edit", read(os.path.join(self.clone, "CHANGELOG.md")))


if __name__ == "__main__":
    unittest.main()
