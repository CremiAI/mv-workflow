"""Check whether a copy (the `published` branch, or a folder) leaks internal material. $0, read-only.

  python3 -I scripts/check-published.py                         # git-tracked (+ untracked) files of the working tree
  python3 -I scripts/check-published.py --ref origin/published  # read a branch/commit straight from git, no checkout
  python3 -I scripts/check-published.py <folder>                # any folder (release snapshot, ZIP copy): skips .git/__pycache__/mv/.venv

Prints `file:line [category] excerpt` for every leak, then a count per category. Exit 0 = clean, 1 = leaks, 2 = error.
Changes and deletes nothing: cleaning `published` is the job of the main -> published PR the maintainer approves.
Only this script and its own test are skipped (they contain the very patterns they look for).

Categories (nothing about Cremi internals or credentials may ship):
  internal-only     every file under knowledge/internal/ (kept on main, never published)
  credential        token-shaped strings (sk-…, ghp_…, JWT eyJ…, AKIA…, xoxb-…, AIza…, rpa_…) and KEY/TOKEN/SECRET/PASSWORD
                    names assigned a literal value (placeholders such as <token>, $VAR, ..., fake/example values are fine)
  internal-host     staging hosts, localhost:<port> outside tests/ (+ Cremi's own hosts, from the private file)
  backend-internal  private product code: backend/src, origin/main@<hash> (+ repo and module names, from the private file)
  email             e-mail addresses except example.com / .invalid / noreply placeholders and PUBLIC_ADDRESSES (role
                    addresses Cremi publishes itself, e.g. on cremi.ai/llms.txt)
  pricing-internal  gross/profit/net margin, COGS, revenue, gross profit, cost price (and the Vietnamese terms)
  local-path        home folders: macOS Users/<name>, Linux home/<name>, Windows C:\\Users\\<name> (name >= 2 chars,
                    <placeholder> skipped), ~/code/, /Volumes/, /private/tmp
  vault · kv-path   vault, kv/dev|prod|staging
  prod-id           UUIDs (except obvious fakes starting 00000000-); 8-char hex ids next to project/case/customer/prod/user/session
  private file      knowledge/internal/leak-patterns.json (never published): team names, internal bots, hosts, repos,
                    modules and ticket keys, as categories person · bot-name · ticket-id · internal-host · backend-internal
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the checker and its test contain the very patterns they look for
SKIP_FILES = {"scripts/check-published.py", "tests/test_check_published.py"}
SKIP_DIRS = {".git", "__pycache__", "mv", ".venv", "node_modules"}
INTERNAL_DIR = "knowledge/internal/"

TOKEN_SHAPES = re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}|\bgh[pousr]_[A-Za-z0-9]{20,}|\beyJ[A-Za-z0-9_-]{30,}"
                          r"|\bAKIA[0-9A-Z]{16}\b|\bxox[abprs]-[A-Za-z0-9-]{10,}|\bAIza[0-9A-Za-z_-]{30,}"
                          r"|\brpa?_[A-Za-z0-9]{20,}")
# NAME=value / NAME: "value" / "name": "value" where the name says it is a secret
SECRET_ASSIGN = re.compile(r"""(?:\b[A-Z][A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*\b["']?\]?"""
                           r"""|["'][A-Za-z0-9_.-]*(?i:key|token|secret|password|passwd)[A-Za-z0-9_.-]*["']\]?)"""
                           r"""\s*[:=]\s*(["']?)([^\s"',;)}\]]*)\1""")
PLACEHOLDER = re.compile(r"(?i)^(?:<.*|\$.*|\{.*|%.*|\.\.\.|…)$|fake|example|dummy|placeholder|changeme|redacted"
                         r"|your[-_]|xxx|not[-_]for|must[-_]not|^(?:none|null|true|false)$")


def credential(line):
    if TOKEN_SHAPES.search(line):
        return True
    for m in SECRET_ASSIGN.finditer(line):
        value = m.group(2)
        if len(value) >= 6 and re.search(r"\d", value) and not PLACEHOLDER.search(value):
            return True
    return False


EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})\b")
EMAIL_OK = re.compile(r"(?i)(?:^|\.)(?:example\.(?:com|org|net)|[a-z0-9-]*\.invalid|users\.noreply\.github\.com)$")
PUBLIC_ADDRESSES = {"support@cremi.ai"}  # role addresses already public on cremi.ai; never a person's address


def email(line):
    for m in EMAIL.finditer(line):
        user = m.group(0).split("@")[0]
        if user in ("git", "noreply") or user.startswith("noreply") or EMAIL_OK.search(m.group(1)) \
                or m.group(0).lower() in PUBLIC_ADDRESSES:
            continue
        return True
    return False


# (category, regex or function(line), applies to path) — path predicate None = every file
RULES = [
    ("credential", credential, None),
    ("internal-host", re.compile(r"(?i)\bstaging\.[a-z0-9-]+\.[a-z]|[a-z0-9]-staging\b"), None),
    ("internal-host", re.compile(r"\b(?:localhost|127\.0\.0\.1):\d{2,5}\b"), lambda p: not p.startswith("tests/")),
    ("backend-internal", re.compile(r"\bbackend/src\b|origin/main\s*@?\s*[0-9a-f]{7,40}\b|@origin/main\b"), None),
    ("email", email, None),
    ("pricing-internal", re.compile(r"(?i)\b(?:gross|profit|operating|net|contribution|unit)\s+margins?\b|\bCOGS\b|\brevenue\b|gross profit|cost price"
                                    r"|giá vốn|biên lợi nhuận|doanh thu"), None),
    ("local-path", re.compile(r"/Us" r"ers/(?!<)[A-Za-z0-9._-]{2,}|/home/(?!<)[A-Za-z0-9._-]{2,}"
                              r"|[A-Za-z]:(?:\\\\|\\|/)Users(?:\\\\|\\|/)(?!<)[A-Za-z0-9._-]{2,}"
                              r"|~/code/|/Volumes/[A-Za-z]|/private/tmp"), None),
    ("vault", re.compile(r"(?i)vault"), None),
    ("kv-path", re.compile(r"\bkv/(?:dev|prod|staging)\b"), None),
    ("prod-id", re.compile(r"\b(?!00000000-)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
                           r"|(?i:\b(?:project|prj|dự án|ca|khách|case|customer|prod|user|session)\b)[^\n]{0,24}?"
                           r"\b(?=[0-9a-f]{0,7}[0-9])(?=[0-9a-f]{0,7}[a-f])[0-9a-f]{8}\b"), None),
]
# Names that only mean something inside Cremi — team members, internal bots, internal hosts, repos, modules and ticket
# keys — live in a private file that never ships (knowledge/internal/), so the public copy of this checker does not
# publish the very names it looks for. Without the file (a public clone) only the generic rules above run.
PRIVATE_RULES = os.path.join(ROOT, "knowledge", "internal", "leak-patterns.json")


def private_rules(path=PRIVATE_RULES):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return [(r["category"], re.compile(r["regex"]), None) for r in data.get("rules", [])]


RULES += private_rules()
CATEGORIES = ["internal-only"] + list(dict.fromkeys(c for c, _, _ in RULES))


def git(*a, cwd):
    r = subprocess.run(["git", *a], cwd=cwd, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors="replace").strip() or f"git {' '.join(a)} failed")
    return r.stdout


def files_at_ref(root, ref):
    for p in git("ls-tree", "-r", "-z", "--name-only", ref, cwd=root).decode().split("\0"):
        if p:
            yield p, lambda p=p: git("show", f"{ref}:{p}", cwd=root)


def files_in_folder(root):
    try:
        names = git("ls-files", "-z", "-co", "--exclude-standard", cwd=root).decode().split("\0")
        names = [p for p in names if p and os.path.isfile(os.path.join(root, p))]
    except (OSError, RuntimeError):  # no git / not a repo (release snapshot, ZIP copy)
        names = []
        for d, ds, fs in os.walk(root):
            ds[:] = [x for x in ds if x not in SKIP_DIRS]
            names += [os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/") for f in fs]
    for p in sorted(names):
        yield p, lambda p=p: open(os.path.join(root, p), "rb").read()


def scan(files):
    hits = []
    for p, read in files:
        if p in SKIP_FILES or "__pycache__/" in p:
            continue
        if p.startswith(INTERNAL_DIR):
            hits.append((p, 1, ["internal-only"], "(knowledge/internal/ must never be published)"))
        data = read()
        if b"\0" in data[:8192]:
            continue
        rules = [(c, rx) for c, rx, applies in RULES if applies is None or applies(p)]
        for i, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            cats = []
            for c, rx in rules:
                if c not in cats and (rx(line) if callable(rx) else rx.search(line)):
                    cats.append(c)
            if cats:
                hits.append((p, i, cats, line.strip()[:110]))
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check whether the published copy leaks internal material")
    ap.add_argument("folder", nargs="?", default=ROOT)
    ap.add_argument("--ref", help="branch/commit to read straight from git (e.g. origin/published)")
    o = ap.parse_args(argv)
    try:
        hits = scan(files_at_ref(o.folder, o.ref) if o.ref else files_in_folder(o.folder))
    except (OSError, RuntimeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    for p, i, cats, s in hits:
        print(f"{p}:{i} [{','.join(cats)}] {s}")
    counts = Counter(c for *_, cats, _s in hits for c in cats)
    target = o.ref or o.folder
    if not hits:
        print(f"clean: {target} has no internal leaks")
        return 0
    print(f"\n{len(hits)} leaking lines in {len({h[0] for h in hits})} files ({target}):")
    for c in CATEGORIES:
        if counts[c]:
            print(f"  {c:17} {counts[c]}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
