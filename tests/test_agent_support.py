"""Codex and other agents: pointer skills in .agents/skills stay in sync with .claude/skills, Codex gets the same money
hook and sandbox network (.codex/), packages get a pointer when enabled, and every clip (H3 included) renders
through the Cremi CLI.

Measured on Codex CLI 0.179 (2026-12-22): .agents/skills loads, a .codex/hooks.json PreToolUse hook gets
{"tool_input": {"command": …}} and exit 2 blocks the call, and without network_access every `cremi` call fails.
stdlib only, 0 credits.
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SYNC = load("sync_agent_skills", os.path.join(REPO, "scripts", "sync-agent-skills.py"))
PK = load("packages_script", os.path.join(REPO, "scripts", "packages.py"))
sys.path.insert(0, os.path.join(REPO, ".claude", "skills", "mv-render-cremi", "scripts"))
import _common as C  # noqa: E402


def put(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


class PointerSkills(unittest.TestCase):
    def test_every_skill_has_a_pointer_in_sync(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(REPO, "scripts", "sync-agent-skills.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_pointer_keeps_name_and_description_and_sends_to_the_real_skill(self):
        for name in os.listdir(os.path.join(REPO, ".claude", "skills")):
            real = os.path.join(REPO, ".claude", "skills", name, "SKILL.md")
            if not os.path.isfile(real):
                continue
            with open(os.path.join(REPO, ".agents", "skills", name, "SKILL.md"), encoding="utf-8") as f:
                ptr = f.read()
            self.assertEqual(SYNC.frontmatter(real), SYNC.frontmatter(os.path.join(REPO, ".agents", "skills", name,
                                                                                    "SKILL.md")))
            self.assertIn(f"read `.claude/skills/{name}/SKILL.md`", ptr)

    def test_sync_writes_removes_only_its_own_pointers(self):
        with tempfile.TemporaryDirectory() as root:
            put(os.path.join(root, ".claude", "skills", "a", "SKILL.md"), "---\nname: a\ndescription: does a\n---\nbody\n")
            put(os.path.join(root, ".agents", "skills", "mine", "SKILL.md"), "---\nname: mine\n---\nhand-written\n")
            SYNC.sync(root, quiet=True)
            self.assertTrue(os.path.isfile(os.path.join(root, ".agents", "skills", "a", "SKILL.md")))
            self.assertEqual(SYNC.plan(root), ({}, []))
            shutil.rmtree(os.path.join(root, ".claude", "skills", "a"))
            SYNC.sync(root, quiet=True)
            self.assertFalse(os.path.exists(os.path.join(root, ".agents", "skills", "a")))
            self.assertTrue(os.path.isfile(os.path.join(root, ".agents", "skills", "mine", "SKILL.md")), "not ours")

    def test_enabling_a_package_adds_its_pointer_and_disabling_removes_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.join(tmp, "wf")
            put(os.path.join(root, "packages", "pkg-a", "SKILL.md"), "---\nname: pkg-a\ndescription: does pkg\n---\n")
            put(os.path.join(root, "packages", "pkg-a", "VERSION"), "0.1.0\n")
            put(os.path.join(root, ".gitignore"), "/.claude/skills/pkg-a\n/.agents/skills/pkg-a\n")
            os.makedirs(os.path.join(root, ".claude", "skills"))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(PK.main(["enable", "pkg-a", "--root", root]), 0)
                self.assertTrue(os.path.isfile(os.path.join(root, ".agents", "skills", "pkg-a", "SKILL.md")))
                self.assertEqual(PK.main(["disable", "pkg-a", "--root", root]), 0)
            self.assertFalse(os.path.exists(os.path.join(root, ".agents", "skills", "pkg-a")))

    def test_every_package_pointer_is_gitignored(self):
        with open(os.path.join(REPO, ".gitignore"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        for p in PK.list_packages(REPO):
            self.assertIn(f"/.agents/skills/{p}", lines)


class CodexProjectConfig(unittest.TestCase):
    def test_sandbox_gets_network_for_the_cremi_cli(self):
        with open(os.path.join(REPO, ".codex", "config.toml"), encoding="utf-8") as f:
            text = f.read()
        try:
            import tomllib
            self.assertTrue(tomllib.loads(text)["sandbox_workspace_write"]["network_access"])
        except ImportError:  # Python < 3.11
            self.assertRegex(text, r"\[sandbox_workspace_write\]\s*\nnetwork_access = true")

    @unittest.skipIf(os.name == "nt", "the hook command is run through sh here")
    def test_codex_hook_runs_the_money_hook_from_any_folder(self):
        with open(os.path.join(REPO, ".codex", "hooks.json"), encoding="utf-8") as f:
            group = json.load(f)["hooks"]["PreToolUse"][0]
        self.assertEqual(group["matcher"], "Bash")
        cmd = group["hooks"][0]["command"]
        sub = os.path.join(REPO, ".claude", "skills")  # a session opened in a subfolder still finds the hook
        paid = "cremi --json run generate_video prompt=x model=minimax-h3"
        for command, code in (("ls", 0), (paid, 2), (paid + " quote_only=true", 0)):
            r = subprocess.run(["sh", "-c", cmd], cwd=sub, input=json.dumps({"tool_input": {"command": command}}),
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, code, command + r.stderr)


class DefaultLane(unittest.TestCase):
    def test_every_model_goes_to_cremi(self):
        for model in ("minimax-h3", "seedance-2.5", "kling-3.0-standard"):
            self.assertEqual(C.norm({"id": "S01", "model": model}, REPO)["lane"], "cremi")


class Docs(unittest.TestCase):
    def test_every_skill_tells_a_newcomer_to_open_claude_code_or_codex(self):
        for name in os.listdir(os.path.join(REPO, ".claude", "skills")):
            p = os.path.join(REPO, ".claude", "skills", name, "SKILL.md")
            if os.path.isfile(p):
                with open(p, encoding="utf-8") as f:
                    self.assertIn("open Claude Code or Codex in it", f.read(), name)

    def test_readme_installs_the_cremi_cli_first(self):
        with open(os.path.join(REPO, "README.md"), encoding="utf-8") as f:
            text = f.read()
        install = text[text.index("## Install"):]
        self.assertLess(install.index("npm install -g @cremi_ai/cli"), install.index("git clone"))
        self.assertTrue(re.search(r"Codex.*trust the folder", text, re.S))


if __name__ == "__main__":
    unittest.main()
