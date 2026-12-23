"""scripts/build-public-snapshot.py: one commit, neutral author, private paths dropped, refuses leaks and missing LICENSE.

stdlib + git only, 0 credits, never pushes: each test builds a throwaway git repo holding the two scripts.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "Dev", "GIT_AUTHOR_EMAIL": "dev@example.com",
           "GIT_COMMITTER_NAME": "Dev", "GIT_COMMITTER_EMAIL": "dev@example.com"}
TICKET = "runs in /" "Users/someone/x"  # a generic leak (a home folder) the public checker catches; split so this file stays clean


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, capture_output=True, text=True, check=True).stdout


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class Fixture(unittest.TestCase):
    """A throwaway private repo (src) and the folder for its public copy (out). No tests of its own."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src = os.path.join(self.tmp.name, "src")
        self.out = os.path.join(self.tmp.name, "public")
        for name in ("build-public-snapshot.py", "check-published.py"):
            dst = os.path.join(self.src, "scripts", name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy(os.path.join(REPO, "scripts", name), dst)
        write(os.path.join(self.src, "VERSION"), "9.9.9\n")
        write(os.path.join(self.src, "LICENSE"), "test licence\n")
        write(os.path.join(self.src, "README.md"), "# demo\n")
        write(os.path.join(self.src, "knowledge", "internal", "notes.md"), f"private row {TICKET}\n")
        write(os.path.join(self.src, "scripts", "kiem-skill.py"), "# pre-0.15 shim\n")
        lib = os.path.join(self.src, "packages", "dance-to-video", "library")
        rows = [{"id": "mk-1", "source": {"platform": "mixkit", "url": "https://mixkit.co/free-stock-video/a-1/"},
                 "files": {"depth": "mk-1.depth.mp4", "preview": "previews/mk-1.jpg"}},
                {"id": "wm-1", "source": {"platform": "wikimedia", "url": "https://commons.wikimedia.org/a"},
                 "files": {"preview": "previews/wm-1.jpg"}}]
        write(os.path.join(lib, "library.jsonl"), "".join(json.dumps(r) + "\n" for r in rows))
        write(os.path.join(lib, "previews", "mk-1.jpg"), "jpg")
        write(os.path.join(lib, "previews", "wm-1.jpg"), "jpg")
        git(self.src, "init", "-q", "-b", "main")

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self):
        git(self.src, "add", "-A")
        git(self.src, "commit", "-q", "-m", "wip")

    def build(self, *extra):
        return subprocess.run([sys.executable, "-I", os.path.join(self.src, "scripts", "build-public-snapshot.py"),
                               "--out", self.out, *extra], capture_output=True, text=True, env=GIT_ENV)


class Snapshot(Fixture):
    def test_clean_tree_gives_one_neutral_commit(self):
        self.commit()
        git(self.src, "commit", "-q", "--allow-empty", "-m", "second")
        r = self.build("--author", "Acme <noreply@example.com>")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.out, "knowledge", "internal")))
        self.assertFalse(os.path.exists(os.path.join(self.out, "scripts", "kiem-skill.py")), "pre-0.15 shim left out")
        self.assertTrue(os.path.isfile(os.path.join(self.out, "README.md")))
        log = git(self.out, "log", "--format=%an <%ae>|%cn <%ce>|%s|%ad").splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].startswith("Acme <noreply@example.com>|Acme <noreply@example.com>|Initial public release 9.9.9|"))
        self.assertTrue(log[0].endswith("+0000"), "commit date in UTC, no local time zone")
        self.assertEqual(git(self.out, "remote"), "", "never adds a remote")
        lib = os.path.join(self.out, "packages", "dance-to-video", "library")
        self.assertFalse(os.path.exists(os.path.join(lib, "previews", "mk-1.jpg")), "Mixkit preview left out")
        self.assertTrue(os.path.isfile(os.path.join(lib, "previews", "wm-1.jpg")))
        with open(os.path.join(lib, "library.jsonl"), encoding="utf-8") as f:
            mk, wm = (json.loads(x) for x in f)
        self.assertEqual(mk["files"], {"depth": "mk-1.depth.mp4"})
        self.assertEqual(mk["source"]["url"], "https://mixkit.co/free-stock-video/a-1/")
        self.assertEqual(wm["files"], {"preview": "previews/wm-1.jpg"})

    def test_ignored_but_tracked_file_is_kept(self):
        write(os.path.join(self.src, "docs", "notes.log"), "tracked on purpose\n")
        write(os.path.join(self.src, ".gitignore"), "*.log\n")
        git(self.src, "add", "-A", "-f")
        self.commit()
        r = self.build()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("docs/notes.log", git(self.out, "ls-files").splitlines())

    def test_leak_in_public_file_stops_before_commit(self):
        write(os.path.join(self.src, "README.md"), f"# demo\nsee {TICKET}\n")
        self.commit()
        r = self.build()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("local-path", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.out, ".git")))

    def test_missing_license_refused_unless_allowed(self):
        os.remove(os.path.join(self.src, "LICENSE"))
        self.commit()
        r = self.build()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("LICENSE", r.stderr)
        shutil.rmtree(self.out)
        r = self.build("--allow-no-license")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_out_inside_repo_refused(self):
        self.commit()
        self.out = os.path.join(self.src, "public")
        r = self.build()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("outside", r.stderr)


class Update(Fixture):
    """--update CLONE: the release after the first one is a commit on a branch of the public clone."""

    def update(self, *extra):
        return subprocess.run([sys.executable, "-I", os.path.join(self.src, "scripts", "build-public-snapshot.py"),
                               "--update", self.out, *extra], capture_output=True, text=True, env=GIT_ENV)

    def first_release(self, *extra):
        self.commit()
        r = self.build(*extra)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_new_release_is_one_commit_on_a_release_branch(self):
        self.first_release("--author", "Acme <noreply@example.com>")
        write(os.path.join(self.src, "VERSION"), "9.9.10\n")
        write(os.path.join(self.src, "README.md"), "# demo v2\n")
        write(os.path.join(self.src, "docs", "new.md"), "new page\n")
        git(self.src, "rm", "-q", os.path.join("packages", "dance-to-video", "library", "previews", "wm-1.jpg"))
        self.commit()
        r = self.update("--author", "Acme <noreply@example.com>")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(git(self.out, "rev-parse", "--abbrev-ref", "HEAD").strip(), "release/v9.9.10")
        log = git(self.out, "log", "--format=%an <%ae>|%s|%ad").splitlines()
        self.assertEqual(len(log), 2)
        self.assertTrue(log[0].startswith("Acme <noreply@example.com>|Release 9.9.10|"))
        self.assertTrue(log[0].endswith("+0000"))
        self.assertEqual(len(git(self.out, "log", "--format=%H", "main").splitlines()), 1, "main is not touched")
        with open(os.path.join(self.out, "README.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "# demo v2\n")
        tracked = git(self.out, "ls-files").splitlines()
        self.assertIn("docs/new.md", tracked)
        self.assertNotIn("packages/dance-to-video/library/previews/wm-1.jpg", tracked)
        self.assertFalse(any(t.startswith("knowledge/internal") for t in tracked))
        self.assertFalse(os.path.exists(os.path.join(self.out, "packages", "dance-to-video", "library", "previews",
                                                     "mk-1.jpg")), "Mixkit preview still left out")
        self.assertIn("1 removed", r.stdout)
        self.assertIn("previews/wm-1.jpg", r.stdout)
        self.assertIn("git push -u origin release/v9.9.10", r.stdout)
        self.assertEqual(git(self.out, "remote"), "")

    def test_nothing_changed_makes_no_branch(self):
        self.first_release()
        r = self.update()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("nothing to release", r.stdout)
        self.assertEqual(git(self.out, "branch", "--format=%(refname:short)").split(), ["main"])
        self.assertEqual(git(self.out, "status", "--porcelain"), "")

    def test_dirty_clone_refused(self):
        self.first_release()
        write(os.path.join(self.out, "stray.txt"), "local edit\n")
        r = self.update()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("uncommitted", r.stderr)

    def test_leak_stops_before_touching_the_clone(self):
        self.first_release()
        write(os.path.join(self.src, "README.md"), f"# demo\nsee {TICKET}\n")
        self.commit()
        r = self.update()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("local-path", r.stdout)
        self.assertEqual(git(self.out, "branch", "--format=%(refname:short)").split(), ["main"])
        with open(os.path.join(self.out, "README.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "# demo\n")

    def test_change_merged_on_public_repo_must_be_ported_first(self):
        self.first_release()
        write(os.path.join(self.out, "README.md"), "# demo, fixed by a contributor\n")
        git(self.out, "commit", "-qam", "docs: contributor fix")
        write(os.path.join(self.src, "VERSION"), "9.9.10\n")
        self.commit()
        r = self.update()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("README.md", r.stdout)
        self.assertIn("--ported", r.stderr)
        self.assertEqual(git(self.out, "branch", "--format=%(refname:short)").split(), ["main"])
        write(os.path.join(self.src, "README.md"), "# demo, fixed by a contributor\n")  # ported
        self.commit()
        r = self.update("--ported")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_clone_without_a_release_commit_refused(self):
        self.commit()
        os.makedirs(self.out)
        write(os.path.join(self.out, "README.md"), "other repo\n")
        git(self.out, "init", "-q", "-b", "main")
        git(self.out, "add", "-A")
        git(self.out, "commit", "-qm", "unrelated")
        r = self.update()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not a clone of the public repo", r.stderr)

    def test_existing_branch_refused(self):
        self.first_release()
        write(os.path.join(self.src, "README.md"), "# demo v2\n")
        self.commit()
        git(self.out, "branch", "release/v9.9.9")
        r = self.update()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("already exists", r.stderr)


if __name__ == "__main__":
    unittest.main()
