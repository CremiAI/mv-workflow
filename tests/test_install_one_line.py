"""install.sh / install.ps1: the one-line installer parses its options, refuses to overwrite a folder that is not a
clone, and never runs the global Cremi installs. The real install on fresh runners is .github/workflows/install.yml.
stdlib only, 0 credits, no network."""
import os
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SH = os.path.join(REPO, "install.sh")
PS1 = os.path.join(REPO, "install.ps1")


@unittest.skipUnless(shutil.which("bash") and os.name != "nt", "bash on macOS/Linux")
class InstallSh(unittest.TestCase):
    def run_sh(self, *args, **env):
        return subprocess.run(["bash", SH, *args], capture_output=True, text=True, env=dict(os.environ, **env),
                              stdin=subprocess.DEVNULL, timeout=60)

    def test_help_and_unknown_option(self):
        self.assertEqual(self.run_sh("--help").returncode, 0)
        r = self.run_sh("--nope")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("unknown option", r.stderr)

    @unittest.skipUnless(os.uname().sysname == "Darwin" and shutil.which("xcode-select"), "macOS tools check")
    def test_refuses_a_folder_that_is_not_a_clone(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "mine.txt"), "w") as f:
                f.write("keep me\n")
            r = self.run_sh("--dir", d, "--no-login")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("is not a clone", r.stderr)
            self.assertEqual(os.listdir(d), ["mine.txt"])


class NoGlobalWrites(unittest.TestCase):
    def test_never_runs_the_global_cremi_installs(self):
        for path in (SH, PS1):
            with open(path, encoding="utf-8") as f:
                code = "\n".join(l for l in f.read().splitlines() if not l.lstrip().startswith("#"))
            for forbidden in ("mcp install", "skill install", "generate_", "cremi image", "cremi video"):
                self.assertNotIn(forbidden, code, (path, forbidden))

    def test_ps1_is_ascii(self):  # Windows PowerShell 5.1 reads a .ps1 without BOM in the ANSI code page
        with open(PS1, "rb") as f:
            f.read().decode("ascii")


if __name__ == "__main__":
    unittest.main()
