"""scripts/_venv_python.py + doctor: .venv is built with Python 3.10–3.13, never with a newer python3 (3.15 broke the
install on 2026-12-22); with none installed, doctor installs Python 3.13 first; a .venv built with 3.15 is rebuilt.

Fake pythons are sh scripts on a private PATH, so this runs on macOS/Linux only. stdlib, no network, 0 credits.
"""
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))

import _venv_python as VP  # noqa: E402
import _doctor_items as D  # noqa: E402 — imported before any test narrows PATH (it extends PATH at import)

FAKE = """#!/bin/sh
# fake Python {v}: answers the version probe; `-m venv DIR` makes DIR/bin/python that reports the same version
if [ "$1" = "-m" ] && [ "$2" = "venv" ]; then
  /bin/mkdir -p "$3/bin"; /bin/cp "$0" "$3/bin/python"; exit 0
fi
echo "{major} {minor}"
"""


class Fixture(unittest.TestCase):
    """A private PATH holding only the fake pythons this test writes; Homebrew's own pythons are hidden."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        env = mock.patch.dict(os.environ, {"PATH": self.bin})
        env.start()
        self.addCleanup(env.stop)
        for p in (mock.patch.object(VP, "BREW_PREFIXES", ()), mock.patch.object(VP.sys, "executable",
                                                                                 os.path.join(self.bin, "python3"))):
            p.start()
            self.addCleanup(p.stop)

    def fake(self, name, version):
        major, minor = version.split(".")
        path = os.path.join(self.bin, name)
        with open(path, "w") as f:
            f.write(FAKE.format(v=version, major=major, minor=minor))
        os.chmod(path, 0o755)
        return path


@unittest.skipIf(os.name == "nt", "fake pythons are sh scripts")
class VenvPython(Fixture):
    def test_newest_supported_wins_and_python3_315_is_never_used(self):
        self.fake("python3", "3.15")
        self.fake("python3.12", "3.12")
        best = self.fake("python3.13", "3.13")
        self.assertEqual(VP.find_base(), best)

    def test_only_315_means_no_base_and_a_fetch_step(self):
        self.fake("python3", "3.15")
        self.assertIsNone(VP.find_base())
        self.assertEqual(VP.fetch_step("brew")[1], ["brew", "install", "python@3.13"])
        self.assertEqual(VP.fetch_step("winget")[1][:5], ["winget", "install", "-e", "--id", "Python.Python.3.13"])
        self.fake("uv", "0.0")
        self.assertEqual(VP.fetch_step("brew")[1], ["uv", "python", "install", "3.13"], "uv first when present")

    def test_create_step_picks_python_at_run_time(self):
        self.fake("python3", "3.15")
        venv = os.path.join(self.tmp, ".venv")
        desc, run = VP.create_step(venv)
        self.assertIn("once installed", run.command)
        self.fake("python3.13", "3.13")  # the fetch step ran in between
        self.assertEqual(run(), 0)
        self.assertEqual(VP.version_of(os.path.join(venv, "bin", "python")), (3, 13))

    def test_replace_rebuilds_a_315_venv(self):
        venv = os.path.join(self.tmp, ".venv")
        os.makedirs(os.path.join(venv, "bin"))
        old = self.fake("python3", "3.15")
        shutil.copy(old, os.path.join(venv, "bin", "python"))
        self.fake("python3.13", "3.13")
        desc, run = VP.create_step(venv, replace=True)
        self.assertIn("rebuild", desc)
        self.assertEqual(run(), 0)
        self.assertEqual(VP.version_of(os.path.join(venv, "bin", "python")), (3, 13))


@unittest.skipIf(os.name == "nt", "fake pythons are sh scripts")
class DoctorPlan(Fixture):
    def items(self, venv_exists, installer="brew"):
        venv = os.path.join(self.tmp, ".venv")
        if venv_exists:
            os.makedirs(os.path.join(venv, "bin"))
            shutil.copy(os.path.join(self.bin, "python3"), os.path.join(venv, "bin", "python"))
        with mock.patch.object(D.M, "VENV", venv), \
                mock.patch.object(D.M, "VENV_PY", type(D.M.VENV_PY)(os.path.join(venv, "bin", "python"))), \
                mock.patch.object(D, "VENV_PYTHON", os.path.join(venv, "bin", "python")), \
                mock.patch.object(D, "INSTALLER", installer), \
                mock.patch.object(D.M, "run", lambda argv, timeout=None: (0, '{"numpy": null}')
                                  if argv[0].endswith("bin/python") else (0, "3 15 0 utf-8")):
            return D.check_python()[0]

    def test_missing_venv_with_only_315_installs_313_first(self):
        self.fake("python3", "3.15")
        venv_item = next(x for x in self.items(False) if x["name"].startswith(".venv missing"))
        descs = [d for d, _ in venv_item["steps"]]
        self.assertEqual(descs[0], "install Python 3.13 (Homebrew; python3 itself stays as it is)")
        self.assertEqual(descs[1], "create .venv")

    def test_venv_built_with_315_is_rebuilt(self):
        self.fake("python3", "3.15")
        self.fake("python3.13", "3.13")
        names = [x["name"] for x in self.items(True)]
        self.assertTrue(any("built with Python 3.15" in n for n in names), names)


if __name__ == "__main__":
    unittest.main()
