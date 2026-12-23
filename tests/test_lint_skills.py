"""scripts/lint-skills.py: the real repo is clean; a skill without the gate sentence / without the repo check / with a
wrong name / missing from AGENTS.md => exit 1.

Run: python3 -m unittest discover -s tests -v   (stdlib, 0 credits)
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINT = os.path.join(REPO, "scripts", "lint-skills.py")
GATE = "Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/)."


def run_lint(*a):
    return subprocess.run([sys.executable, "-I", LINT, *a], capture_output=True, text=True, encoding="utf-8")


class LintSkills(unittest.TestCase):
    def test_real_repo_is_clean(self):
        r = run_lint()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def fixture(self, desc, name="mv-x", agents="`mv-x`", body="> **Repo check first.** Clone it.\n\n## Example\n\nSay x.\n"):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(os.path.join(d, ".claude", "skills", "mv-x"))
        with open(os.path.join(d, ".claude", "skills", "mv-x", "SKILL.md"), "w", encoding="utf-8") as f:
            f.write(f"---\nname: {name}\ndescription: {desc}\n---\n\n# x\n\n{body}")
        with open(os.path.join(d, "AGENTS.md"), "w", encoding="utf-8") as f:
            f.write(agents + "\n")
        return os.path.join(d, ".claude", "skills")

    def test_with_gate_passes(self):
        r = run_lint(self.fixture(GATE + " Make an MV."))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("1 skills · 0 errors", r.stdout)

    def test_missing_gate_fails(self):
        r = run_lint(self.fixture("Make an MV from a song."))
        self.assertEqual(r.returncode, 1)
        self.assertIn("gate sentence", r.stdout)

    def test_old_vietnamese_gate_fails(self):
        r = run_lint(self.fixture("Chỉ dùng khi đang làm việc trong repo cremi-mv-workflow. Làm MV."))
        self.assertEqual(r.returncode, 1)
        self.assertIn("gate sentence", r.stdout)

    def test_missing_repo_check_fails(self):
        r = run_lint(self.fixture(GATE + " Make an MV.", body="Run the steps.\n"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("Repo check first", r.stdout)

    def test_missing_example_fails(self):
        r = run_lint(self.fixture(GATE + " Make an MV.", body="> **Repo check first.** Clone it.\n"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("## Example", r.stdout)

    def test_wrong_name_fails(self):
        r = run_lint(self.fixture(GATE, name="other"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("!= folder name", r.stdout)

    def test_missing_from_agents_fails(self):
        r = run_lint(self.fixture(GATE, agents="empty"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("AGENTS.md", r.stdout)


if __name__ == "__main__":
    unittest.main()
