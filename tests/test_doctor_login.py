"""`doctor.py --login`: browser login with `cremi login` (CLI >=0.8), never touches a token.

Run: python3 -m unittest discover -s tests -v   (stdlib, 0 credits, no network — a fake `cremi` first on PATH records
argv + whether CREMI_API_KEY was present; Windows adds a `cremi.cmd` shim)
"""
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCTOR = os.path.join(REPO, "scripts", "doctor.py")
sys.path.insert(0, os.path.join(REPO, "scripts"))

# FAKE_VER: fake version · FAKE_LOGIN: ok | start-error | denied | network · LOGGED_IN_FILE exists => `cremi doctor`
# reports Connected: yes
FAKE = textwrap.dedent("""\
    #!/usr/bin/env python3
    import json, os, sys
    a = sys.argv[1:]
    with open(os.environ["CREMI_LOG"], "a") as f:
        f.write(json.dumps({"argv": a, "has_api_key": "CREMI_API_KEY" in os.environ,
                            "stdin_tty": sys.stdin.isatty()}) + "\\n")
    logged_in = os.environ["LOGGED_IN_FILE"]
    if a == ["--version"]:
        print(os.environ.get("FAKE_VER", "0.8.0"))
    elif a[:1] == ["doctor"]:
        print("Connected  : " + ("yes" if os.path.exists(logged_in) else "no"))
    elif a[:1] == ["login"]:
        mode = os.environ.get("FAKE_LOGIN", "ok")
        if mode == "start-error":
            sys.stderr.write("Error: Could not start browser login (HTTP 401). Use `cremi login --api-key <token>` instead.\\n")
            sys.exit(4)
        sys.stderr.write("To sign in, open this link:\\n  https://cremi.ai/cli/approve?code=ABCD-2345\\n"
                         "and check it shows the code  ABCD-2345\\n\\nWaiting for approval…\\n")
        if mode == "denied":
            sys.stderr.write("Error: Login was denied in the browser.\\n")
            sys.exit(2)
        if mode == "network":
            sys.exit(3)
        open(logged_in, "w").close()
        print("Logged in (token ************6789). Saved to x")
    """)


class Login(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        b = os.path.join(d, "bin")
        os.makedirs(b)
        fake = os.path.join(b, "cremi")
        with open(fake, "w") as f:
            f.write(FAKE)
        os.chmod(fake, 0o755)
        if os.name == "nt":
            with open(fake + ".cmd", "w") as f:
                f.write(f'@"{sys.executable}" "{fake}" %*\n')
        self.log = os.path.join(d, "calls.jsonl")
        self.logged_in = os.path.join(d, "logged-in")
        self.env = dict(os.environ, PATH=b + os.pathsep + os.environ.get("PATH", ""), CREMI_LOG=self.log,
                        LOGGED_IN_FILE=self.logged_in, CREMI_API_KEY="must-not-reach-login")

    def tearDown(self):
        self.tmp.cleanup()

    def run_doctor(self, *flags, login_flag="--login", **env):
        return subprocess.run([sys.executable, DOCTOR, login_flag, *flags], env=dict(self.env, **env),
                              capture_output=True, text=True, encoding="utf-8", timeout=120)

    def login_calls(self):
        with open(self.log) as f:
            return [c for c in map(json.loads, f) if c["argv"][:1] == ["login"]]

    def test_login_then_checks_with_doctor(self):
        p = self.run_doctor()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("WAITING FOR APPROVAL", p.stdout)
        self.assertIn("cli/approve?code=ABCD-2345", p.stdout)  # the CLI's link is shown to the user
        self.assertIn("LOGGED IN", p.stdout)
        (c,) = self.login_calls()
        self.assertEqual(c["argv"], ["login"])
        self.assertFalse(c["has_api_key"], "CREMI_API_KEY makes the CLI skip the browser — must be removed first")
        self.assertFalse(c["stdin_tty"])

    def test_no_browser_only_prints_link(self):
        p = self.run_doctor("--no-browser")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.login_calls()[0]["argv"], ["login", "--no-browser"])
        self.assertIn("computer or phone", p.stdout)

    def test_old_flags_still_work(self):
        p = self.run_doctor("--khong-trinh-duyet", login_flag="--dang-nhap")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.login_calls()[0]["argv"], ["login", "--no-browser"])
        self.assertIn("'--dang-nhap' is deprecated, use '--login'", p.stderr)
        self.assertIn("'--khong-trinh-duyet' is deprecated, use '--no-browser'", p.stderr)

    def test_already_logged_in_skips_login(self):
        open(self.logged_in, "w").close()
        p = self.run_doctor()
        self.assertEqual(p.returncode, 0)
        self.assertEqual(self.login_calls(), [])

    def test_logged_in_check_runs_without_api_key(self):
        # `cremi doctor` must check the SAVED login: CREMI_API_KEY overrides the config, so it is removed for the check
        open(self.logged_in, "w").close()
        p = self.run_doctor()
        self.assertEqual(p.returncode, 0)
        self.assertIn("CREMI_API_KEY is set", p.stdout)
        with open(self.log) as f:
            doctor_calls = [c for c in map(json.loads, f) if c["argv"][:1] == ["doctor"]]
        self.assertTrue(doctor_calls)
        self.assertFalse(any(c["has_api_key"] for c in doctor_calls))

    def test_cli_06_logged_in_passes(self):
        open(self.logged_in, "w").close()
        p = self.run_doctor(FAKE_VER="0.6.1")
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertEqual(self.login_calls(), [])

    def test_server_unreachable(self):
        p = self.run_doctor(FAKE_LOGIN="network")
        self.assertEqual(p.returncode, 1)
        self.assertIn("could not reach the Cremi server", p.stdout)

    def test_cli_06_refused(self):
        p = self.run_doctor(FAKE_VER="0.6.1")
        self.assertEqual(p.returncode, 1)
        self.assertIn("needs >=0.8.0", p.stdout)
        self.assertEqual(self.login_calls(), [])

    def test_site_without_device_flow(self):
        p = self.run_doctor(FAKE_LOGIN="start-error")
        self.assertEqual(p.returncode, 1)
        self.assertIn("does not accept browser login yet", p.stdout)
        self.assertIn("Do not switch to copying a token", p.stdout)
        self.assertNotIn("--api-key", p.stdout)  # the CLI's copy-a-token hint is filtered out

    def test_denied(self):
        p = self.run_doctor(FAKE_LOGIN="denied")
        self.assertEqual(p.returncode, 1)
        self.assertIn("login did not finish", p.stdout)

    def test_no_save_token_flag(self):
        p = subprocess.run([sys.executable, DOCTOR, "--luu-token"], env=self.env, capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)


class CremiVersion(unittest.TestCase):
    def test_version_numbers(self):
        from _doctor_items import CREMI_MIN, cremi_version
        self.assertLess(cremi_version("0.6.1"), CREMI_MIN)
        self.assertLess(cremi_version("0.7.4"), CREMI_MIN)
        self.assertGreaterEqual(cremi_version("0.8.0\n"), CREMI_MIN)
        self.assertGreaterEqual(cremi_version("cremi 0.10.2"), CREMI_MIN)
        self.assertIsNone(cremi_version("command not found"))


if __name__ == "__main__":
    unittest.main()
