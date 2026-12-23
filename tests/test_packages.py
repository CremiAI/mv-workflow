"""Optional packages do not change the skill list until enabled; packages.py enables/disables them (link and copy),
refuses to touch foreign folders, and refuses to enable a package that is not gitignored.

Run: python3 -m unittest discover -s tests -v   (standard library + git, 0 credits)
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAS_GIT = shutil.which("git") is not None
spec = importlib.util.spec_from_file_location("packages_script", os.path.join(REPO, "scripts", "packages.py"))
PK = importlib.util.module_from_spec(spec)
spec.loader.exec_module(PK)


def put(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def loaded_skills(root):
    """Skill names Claude Code sees when a session opens at root: .claude/skills/<name>/SKILL.md (following links)."""
    d = os.path.join(root, ".claude", "skills")
    return sorted(x for x in os.listdir(d) if os.path.exists(os.path.join(d, x, "SKILL.md")))


class BeforeEnabling(unittest.TestCase):
    def test_packages_are_outside_the_folder_claude_scans(self):
        packages = PK.list_packages(REPO)
        self.assertIn("sketch-to-video", packages)
        for root, dirs, _ in os.walk(os.path.join(REPO, "packages")):
            self.assertNotIn(".claude", dirs, f"{root}: a .claude nested in packages/ would be scanned by Claude Code")

    @unittest.skipUnless(HAS_GIT, "needs git")
    def test_git_tracked_skills_contain_no_package(self):
        """A clean clone has only the git-tracked skills; no package among them."""
        out = subprocess.run(["git", "-C", REPO, "ls-files", ".claude/skills"], capture_output=True, text=True).stdout
        tracked = sorted({p.split("/")[2] for p in out.split() if p.endswith("/SKILL.md")})
        self.assertTrue(tracked)
        for p in PK.list_packages(REPO):
            self.assertNotIn(p, tracked)

    def test_every_package_has_a_gitignore_line_and_version(self):
        for p in PK.list_packages(REPO):
            self.assertTrue(PK.is_gitignored(REPO, p), f"/.claude/skills/{p} missing from .gitignore")
            self.assertIsNotNone(PK.version(os.path.join(REPO, "packages", p)), f"packages/{p}/VERSION")

    def test_package_skill_md_has_the_right_name(self):
        for p in PK.list_packages(REPO):
            with open(os.path.join(REPO, "packages", p, "SKILL.md"), encoding="utf-8") as f:
                self.assertIn(f"name: {p}\n", f.read(400))


class EnableDisable(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "wf")
        os.makedirs(os.path.join(self.root, ".claude", "skills", "mv-make"))
        put(os.path.join(self.root, ".claude", "skills", "mv-make", "SKILL.md"), "name: mv-make\n")
        g = os.path.join(self.root, "packages", "pkg-test")
        os.makedirs(os.path.join(g, "scripts"))
        put(os.path.join(g, "SKILL.md"), "---\nname: pkg-test\n---\n")
        put(os.path.join(g, "VERSION"), "0.1.0\n")
        os.makedirs(os.path.join(self.root, "packages", "_shared"))
        put(os.path.join(self.root, ".gitignore"), "/.claude/skills/pkg-test\n")
        if HAS_GIT:
            subprocess.run(["git", "init", "-q", self.root], check=True)
        self.before = loaded_skills(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def run_pk(self, *a):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = PK.main([*a, "--root", self.root])
        self.stderr = err.getvalue()
        return rc

    def test_list_skips_shared(self):
        self.assertEqual(PK.list_packages(self.root), ["pkg-test"])

    def test_enable_disable_linked(self):
        self.assertEqual(self.before, ["mv-make"])
        self.assertEqual(self.run_pk("enable", "pkg-test"), 0)
        self.assertEqual(loaded_skills(self.root), ["mv-make", "pkg-test"])
        self.assertIn(PK.status(self.root, "pkg-test"), ("linked", "copied"))  # Windows without rights => copy
        if HAS_GIT:  # the enabled copy does not end up in git
            st = subprocess.run(["git", "-C", self.root, "status", "--porcelain", "--untracked-files=all"],
                                capture_output=True, text=True).stdout
            self.assertNotIn(".claude/skills/pkg-test", st)
        self.assertEqual(self.run_pk("disable", "pkg-test"), 0)
        self.assertEqual(loaded_skills(self.root), self.before)
        self.assertTrue(os.path.exists(os.path.join(self.root, "packages", "pkg-test", "SKILL.md")))  # source intact

    def test_enable_copy_has_marker_and_reports_stale(self):
        self.assertEqual(self.run_pk("enable", "pkg-test", "--copy"), 0)
        self.assertEqual(PK.status(self.root, "pkg-test"), "copied")
        with open(os.path.join(self.root, ".claude", "skills", "pkg-test", ".package.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"package": "pkg-test", "version": "0.1.0", "source": "packages/pkg-test"})
        put(os.path.join(self.root, "packages", "pkg-test", "VERSION"), "0.2.0\n")
        self.assertEqual(PK.status(self.root, "pkg-test"), "copied-stale")
        self.assertEqual(self.run_pk("enable", "pkg-test", "--copy"), 0)  # copy again
        self.assertEqual(PK.status(self.root, "pkg-test"), "copied")
        self.assertEqual(self.run_pk("disable", "pkg-test"), 0)
        self.assertEqual(loaded_skills(self.root), self.before)

    def test_old_marker_still_recognised(self):
        dst = os.path.join(self.root, ".claude", "skills", "pkg-test")
        shutil.copytree(os.path.join(self.root, "packages", "pkg-test"), dst)
        with open(os.path.join(dst, ".cai-goi.json"), "w", encoding="utf-8") as f:
            json.dump({"goi": "pkg-test", "version": "0.1.0", "nguon": "goi/pkg-test"}, f)
        self.assertEqual(PK.status(self.root, "pkg-test"), "copied")
        self.assertEqual(self.run_pk("disable", "pkg-test"), 0)
        self.assertFalse(os.path.exists(dst))

    def test_old_subcommands_and_flag_still_work(self):
        self.assertEqual(self.run_pk("bat", "pkg-test", "--chep"), 0)
        self.assertIn("'bat' is deprecated, use 'enable'", self.stderr)
        self.assertIn("'--chep' is deprecated, use '--copy'", self.stderr)
        self.assertEqual(PK.status(self.root, "pkg-test"), "copied")
        self.assertEqual(self.run_pk("ds"), 0)
        self.assertEqual(self.run_pk("go", "pkg-test"), 0)
        self.assertEqual(PK.status(self.root, "pkg-test"), "off")

    def test_refuses_foreign_folder(self):
        foreign = os.path.join(self.root, ".claude", "skills", "pkg-test")
        os.makedirs(foreign)
        put(os.path.join(foreign, "users-own-file.txt"), "x")
        self.assertEqual(self.run_pk("enable", "pkg-test"), 2)
        self.assertEqual(self.run_pk("disable", "pkg-test"), 2)
        self.assertTrue(os.path.exists(os.path.join(foreign, "users-own-file.txt")))

    def test_refuses_when_not_gitignored(self):
        put(os.path.join(self.root, ".gitignore"), "mv/\n")
        self.assertEqual(self.run_pk("enable", "pkg-test"), 2)
        self.assertEqual(loaded_skills(self.root), self.before)

    def test_unknown_package(self):
        self.assertEqual(self.run_pk("enable", "does-not-exist"), 1)


if __name__ == "__main__":
    unittest.main()
