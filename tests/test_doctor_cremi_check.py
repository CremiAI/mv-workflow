"""`doctor.py` cremi item: a logged-in 0.6.x machine still passes, CREMI_API_KEY gets a warning, installing cremi on
Mac/Linux goes through the official `install.sh` (no TTY => no automatic login / mcp install), falling back to npm.

Run: python3 -m unittest discover -s tests -v   (stdlib, 0 credits, no network — fake cremi/curl/npm first on PATH)
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _doctor_items as D  # noqa: E402
from test_doctor_login import FAKE  # noqa: E402

FAKE_CURL = """#!/bin/sh
echo "$@" >> "$CURL_LOG"
[ "$CURL_MODE" = broken ] && exit 22
cat <<'SH'
echo "pkg=$CREMI_CLI_PKG"
if [ -t 1 ]; then echo HAS-TTY; else echo NO-TTY; fi
echo "  cremi login --api-key <token from Cremi > AI Agents>"
SH
"""
FAKE_NPM = """#!/bin/sh
echo "$@" >> "$NPM_LOG"
"""


class CheckCremi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        b = os.path.join(d, "bin")
        os.makedirs(b)
        for name, body in (("cremi", FAKE), ("curl", FAKE_CURL), ("npm", FAKE_NPM)):
            f = os.path.join(b, name)
            with open(f, "w") as fh:
                fh.write(body)
            os.chmod(f, 0o755)
        self.logged_in = os.path.join(d, "logged-in")
        self.log = {k: os.path.join(d, k + ".log") for k in ("cremi", "curl", "npm")}
        env = {"PATH": b + os.pathsep + os.environ.get("PATH", ""), "CREMI_LOG": self.log["cremi"],
               "CURL_LOG": self.log["curl"], "NPM_LOG": self.log["npm"], "LOGGED_IN_FILE": self.logged_in}
        self.env = mock.patch.dict(os.environ, env)
        self.env.start()
        os.environ.pop("CREMI_API_KEY", None)

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def check(self):
        with mock.patch.object(D, "npm_has_pinned", return_value=True):
            return D.check_cremi()

    def test_06_logged_in_passes(self):
        open(self.logged_in, "w").close()
        os.environ["FAKE_VER"] = "0.6.1"
        items = self.check()
        self.assertTrue(all(it["ok"] for it in items if it["group"] == D.REQUIRED), items)
        self.assertIn("upgrade to 0.8", items[0]["name"])

    def test_06_not_logged_in_is_missing(self):
        os.environ["FAKE_VER"] = "0.6.1"
        items = self.check()
        self.assertFalse(items[0]["ok"])
        self.assertEqual(items[0]["steps"], [D.NPM_CREMI])

    def test_api_key_warned_and_not_used_for_the_check(self):
        os.environ["CREMI_API_KEY"] = "fake-key"
        items = self.check()
        self.assertTrue(any("CREMI_API_KEY" in it["name"] and it["group"] == D.OPTIONAL for it in items))
        with open(self.log["cremi"]) as f:
            calls = [c for c in map(json.loads, f) if c["argv"][:1] == ["doctor"]]
        self.assertFalse(any(c["has_api_key"] for c in calls))

    @unittest.skipIf(os.name == "nt", "Windows installs with npm")
    def test_official_install_no_tty_pins_minor_filters_token(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = D._install_cremi_official()
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn("pkg=@cremi_ai/cli@0.8", out.getvalue())
        self.assertIn("NO-TTY", out.getvalue())  # no TTY => install.sh does not log in or run mcp install
        self.assertNotIn("--api-key", out.getvalue())
        self.assertFalse(os.path.exists(self.log["npm"]))

    @unittest.skipIf(os.name == "nt", "Windows installs with npm")
    def test_install_sh_broken_falls_back_to_npm(self):
        os.environ["CURL_MODE"] = "broken"
        with contextlib.redirect_stdout(io.StringIO()):
            D._install_cremi_official()
        with open(self.log["npm"]) as f:
            self.assertEqual(f.read().split(), ["install", "-g", "@cremi_ai/cli@0.8"])

    @unittest.skipIf(os.name == "nt", "Windows installs with npm")
    def test_install_sh_ok_but_old_version_still_first_falls_back_to_npm(self):
        os.environ["FAKE_VER"] = "0.6.1"  # an older cremi earlier in PATH hides the one just installed
        with contextlib.redirect_stdout(io.StringIO()):
            D._install_cremi_official()
        self.assertTrue(os.path.exists(self.log["npm"]))


if __name__ == "__main__":
    unittest.main()
