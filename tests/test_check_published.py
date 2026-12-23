"""scripts/check-published.py catches every category of internal leak, prints file:line, exits != 0; a clean copy
exits 0 (placeholders, public knowledge/, env variable examples); it can read a git branch directly.

Run: python3 -m unittest discover -s tests -v   (stdlib, 0 credits)
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK = os.path.join(REPO, "scripts", "check-published.py")
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

# token-shaped strings are built at run time so this file never contains one literally
LEAKS = {  # line -> category that must be caught. Vietnamese lines are test data: older files may use that wording.
    "key " + "sk-" + "ant-" + "abc123def456ghi789jkl012": "credential",
    "gh" + "p_" + "A1b2C3d4" * 5: "credential",
    "aws " + "AK" + "IA" + "ABCDEFGHIJKLMNOP": "credential",
    "jwt " + "ey" + "J" + "hbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9xyz": "credential",
    "export FOO_" + "TOKEN=abc123": "credential",
    '"api_' + 'key": "abc123xyz"': "credential",
    "open https://staging.example-app.io/login": "internal-host",
    "server on local" + "host:8188": "internal-host",
    "see backend/src/compose/service.py": "backend-internal",
    "render.py @origin/main 5e67dd3b8": "backend-internal",
    "mail someone@cremi" + ".ai": "email",
    "gross margin 40%": "pricing-internal",
    "COGS per clip": "pricing-internal",
    "doanh thu tháng 11": "pricing-internal",
    "runs in /" "Users/someone/code/x": "local-path",
    r"C:\Users\someone\AppData": "local-path",
    "vault kv get -field=X": "vault",
    "path kv/dev/studio": "kv-path",
    "project prod prod-798c4be9 broke": "prod-id",
    "customer case 7a1f2c3d refund": "prod-id",
    "id prod-2249695c-1111-2222-3333-444455556666": "prod-id",
}
# Cremi-specific names (team, bots, hosts, repos, ticket keys) and their examples live in the private pattern file,
# which never ships: in the internal repo they are tested too, in a public clone only the generic rules above.
PRIVATE = os.path.join(REPO, "knowledge", "internal", "leak-patterns.json")
if os.path.exists(PRIVATE):
    with open(PRIVATE, encoding="utf-8") as _f:
        for _rule in json.load(_f)["rules"]:
            LEAKS.update({example: _rule["category"] for example in _rule.get("examples", [])})
CLEAN = ["python3 scripts/doctor.py", 'TASK = "00000000-0000-4000-8000-000000000001"', "/opt/homebrew/bin/ffmpeg", "/" "Users/<name>/mv", "commit @a02fc3e89",
         "spend log spend-log.jsonl", "sổ chi spend-log.jsonl", "C:\\Users\\a\\AppData", "ffmpeg -crf 18",
         "FOO_TOKEN=<token>", "FOO_TOKEN=$FOO_TOKEN", 'export FOO_TOKEN="${FOO_TOKEN}"', '"api_key": "..."',
         "FOO_TOKEN=", 'CREMI_API_KEY="fake-key-for-tests-123"', 'os.environ.get("CREMI_API_KEY")',
         "export CREMI_MV_DIR=$HOME/<your-folder>", "rules MQ1-30 and SP-16 from the recipe book",
         "Benchmark the DEC-06 rule", "noreply@example.com", "t@example.invalid", "write to support@cremi" ".ai", "git@github.com:org/repo",
         "html,body{margin:0}", '"margin_chars": 150', "the staging area of git", "max_tokens = 4096"]


class CheckPublished(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, p, s):
        p = os.path.join(self.d, p)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(s)

    def check(self, *a):
        return subprocess.run([sys.executable, "-I", CHECK, *a], capture_output=True, text=True, encoding="utf-8",
                              env=dict(os.environ, **GIT_ENV))

    def test_clean_exits_0(self):
        self.write("README.md", "\n".join(CLEAN) + "\n")
        p = self.check(self.d)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertIn("clean", p.stdout)

    def test_catches_each_category_with_file_and_line(self):
        self.write("a/b.md", "clean first line\n" + "\n".join(LEAKS) + "\n")
        p = self.check(self.d)
        self.assertEqual(p.returncode, 1, p.stdout)
        for i, (line, category) in enumerate(LEAKS.items(), 2):
            hit = next((x for x in p.stdout.splitlines() if x.startswith(f"a/b.md:{i} ")), "")
            self.assertIn(category, hit, line)
        self.assertNotIn("a/b.md:1 ", p.stdout)

    def test_localhost_port_is_fine_in_tests(self):
        self.write("tests/test_x.py", 'URL = "http://local' 'host:8188"\n')
        self.assertEqual(self.check(self.d).returncode, 0)

    def test_public_knowledge_ships(self):
        self.write("knowledge/recipe-book.md", "MQ1-30 recipe book row\n")
        self.write("knowledge/cremi-cli-0.8.0/tools.json", "{}\n")
        p = self.check(self.d)
        self.assertEqual(p.returncode, 0, p.stdout)

    def test_knowledge_internal_never_ships(self):
        self.write("knowledge/internal/notes.md", "a clean line\n")
        p = self.check(self.d)
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("knowledge/internal/notes.md:1 [internal-only]", p.stdout)

    def test_skips_pycache_and_mv(self):
        self.write("__pycache__/x.md", "vault\n")
        self.write("mv/test/brief.md", "vault\n")
        self.assertEqual(self.check(self.d).returncode, 0)

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_reads_a_git_branch_directly(self):
        g = lambda *a: subprocess.run(["git", "-C", self.d, *a], env=dict(os.environ, **GIT_ENV),  # noqa: E731
                                      check=True, capture_output=True)
        g("init", "-q", "-b", "main")
        self.write("README.md", "clean\n")
        g("add", "-A"); g("commit", "-qm", "a")
        g("switch", "-qc", "published")
        self.write("README.md", "vault kv/dev/studio\n")
        g("commit", "-qam", "b")
        g("switch", "-q", "main")
        self.assertEqual(self.check(self.d).returncode, 0, "main working tree is clean")
        p = self.check(self.d, "--ref", "published")
        self.assertEqual(p.returncode, 1)
        self.assertIn("README.md:1 [vault,kv-path]", p.stdout)
        self.assertEqual(self.check(self.d, "--ref", "does-not-exist").returncode, 2)


if __name__ == "__main__":
    unittest.main()
