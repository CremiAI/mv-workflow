"""doctor.py check-only mode: missing ffmpeg => exit 1 (full path and --minimal); --minimal does not require .venv.

Run: python3 -m unittest discover -s tests -v   (stdlib, no network — check_all is replaced by a fixed list)
"""
import contextlib
import io
import os
import sys
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))

import doctor  # noqa: E402
from _doctor_items import REQUIRED, item  # noqa: E402
import _doctor_tools as T  # noqa: E402


def run_doctor(items, *argv):
    with mock.patch.object(doctor, "check_all", lambda: [dict(x) for x in items]), \
            mock.patch.object(sys, "argv", ["doctor.py", *argv]), contextlib.redirect_stdout(io.StringIO()) as out, \
            contextlib.redirect_stderr(io.StringIO()):
        return doctor.main(), out.getvalue()


class Minimal(unittest.TestCase):
    VENV = item(REQUIRED, ".venv missing", False, "python3 -m venv .venv")
    FF = item(REQUIRED, "ffmpeg", False, "brew install ffmpeg")
    CREMI = item(REQUIRED, "cremi logged in and connected", True)

    def test_missing_ffmpeg_always_fails(self):
        self.assertEqual(run_doctor([self.CREMI, self.FF])[0], 1)
        self.assertEqual(run_doctor([self.CREMI, self.FF], "--minimal")[0], 1)

    def test_minimal_does_not_require_venv(self):
        self.assertEqual(run_doctor([self.CREMI, self.VENV])[0], 1)
        rc, out = run_doctor([self.CREMI, self.VENV], "--minimal")
        self.assertEqual(rc, 0, out)
        self.assertIn("not needed for the shortcut path", out)
        self.assertIn("RESULT: all required items present", out)

    def test_old_flag_still_works(self):
        rc, out = run_doctor([self.CREMI, self.VENV], "--rut-gon")
        self.assertEqual(rc, 0, out)

    def test_check_system_catches_missing_ffmpeg(self):
        real = T.shutil.which
        with mock.patch.object(T.shutil, "which", lambda t: None if t in ("ffmpeg", "ffprobe") else real(t)):
            ff = [x for x in T.check_system() if x["name"] in ("ffmpeg", "ffprobe")]
        self.assertEqual(len(ff), 2)
        self.assertTrue(all(not x["ok"] and x["group"] == REQUIRED for x in ff))


if __name__ == "__main__":
    unittest.main()
