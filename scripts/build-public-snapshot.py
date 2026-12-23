"""Build the public release from this private repo. $0, local only, never pushes.

First release — a fresh git repo with ONE commit and no history:
  python3 -I scripts/build-public-snapshot.py --out ../cremi-mv-workflow-public
  python3 -I scripts/build-public-snapshot.py --out DIR --ref main --author "Cremi AI <noreply@cremi.ai>"

Every later release — one new commit on a release branch of a clone of the public repo, ready for a PR there:
  git clone https://github.com/<org>/<public-repo> ../public-clone
  python3 -I scripts/build-public-snapshot.py --update ../public-clone            # branch release/v<VERSION>

Steps: export the tracked files of --ref (default HEAD; uncommitted changes are NOT included) → drop private-only
paths (knowledge/internal/) and the preview images of library entries whose licence forbids redistributing them as a
collection (Mixkit: the entry keeps its page link, `source.url`) → require a LICENSE file → run
scripts/check-published.py on the result (must exit 0) → commit by the neutral --author, with the user's global git
config ignored: `--out` = `git init` + one commit; `--update` = a new branch from the clone's current HEAD whose tree is
replaced by the export (`.git` kept), one commit, the files it removes listed. The private repo is the source of
truth: `--update` stops when files changed on the public repo after its last release commit (the newest commit by
--author), because the export would overwrite them; port those changes here, then rerun with `--ported`. Prints the
commands to publish; never creates a GitHub repo, never pushes.
"""
import argparse
import datetime
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# pre-0.15 Vietnamese script names: thin shims kept for internal users' habits; nobody outside ever typed them
LEGACY_SHIMS = ["scripts/cai-goi.py", "scripts/cai-toan-cuc.py", "scripts/cap-nhat.py", "scripts/kiem-bang-model.py",
                "scripts/kiem-published.py", "scripts/kiem-skill.py", ".claude/skills/mv-make/scripts/chi-cremi.py",
                ".claude/skills/mv-make/scripts/du-an.py", ".claude/skills/mv-render-cremi/scripts/nop-cremi.py"]
PRIVATE_ONLY = ["knowledge/internal", *LEGACY_SHIMS]  # never part of the public tree
DEFAULT_AUTHOR = "Cremi AI <noreply@cremi.ai>"
# dance library: these licences forbid redistributing items as a stock collection, so the public tree keeps the entry
# and its page link (source.url) but not its preview image
LIBRARY = os.path.join("packages", "dance-to-video", "library")
NO_PREVIEW_PLATFORMS = {"mixkit"}


def run(args, cwd, env=None, check=True):
    r = subprocess.run(args, cwd=cwd, env=env, capture_output=True)
    if check and r.returncode:
        sys.exit(f"failed: {' '.join(args)}\n{r.stderr.decode(errors='replace')}")
    return r


def parse_author(s):
    name, _, rest = s.partition("<")
    email = rest.rstrip(">").strip()
    if not name.strip() or "@" not in email:
        sys.exit(f"--author must look like 'Name <email>', got {s!r}")
    return name.strip(), email


def export(ref, out):
    tar = run(["git", "archive", "--format=tar", ref], cwd=ROOT).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        try:
            t.extractall(out, filter="data")
        except TypeError:  # Python without extraction filters (< 3.10.12); the archive comes from our own git
            t.extractall(out)
    for rel in PRIVATE_ONLY:
        p = os.path.join(out, rel)
        if os.path.isdir(p):
            shutil.rmtree(p)
        elif os.path.exists(p):
            os.remove(p)


def drop_restricted_previews(out):
    """Remove the preview image (file + `files.preview`) of every library entry from a NO_PREVIEW_PLATFORMS source."""
    path = os.path.join(out, LIBRARY, "library.jsonl")
    if not os.path.isfile(path):
        return 0
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(x) for x in f.read().split("\n") if x.strip()]
    dropped = 0
    for r in rows:
        files = r.get("files") or {}
        if (r.get("source") or {}).get("platform") in NO_PREVIEW_PLATFORMS and files.get("preview"):
            img = os.path.join(out, LIBRARY, files.pop("preview"))
            if os.path.isfile(img):
                os.remove(img)
            dropped += 1
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    return dropped


def git_env(name, email):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")  # no local time zone
    return {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_DATE": now, "GIT_COMMITTER_DATE": now,
            "GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": email, "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": email}


def build_tree(ref, dest, allow_no_license):
    """Export → drops → LICENSE → leak check, into the empty folder `dest`. Returns (version, file count, dropped)."""
    export(ref, dest)
    dropped = drop_restricted_previews(dest)
    if not any(os.path.isfile(os.path.join(dest, f)) for f in ("LICENSE", "LICENSE.md", "LICENSE.txt")):
        msg = "no LICENSE file in the export: choose a licence and commit it before publishing"
        if not allow_no_license:
            sys.exit(msg)
        print("warning:", msg, file=sys.stderr)
    check = run([sys.executable, "-I", os.path.join(dest, "scripts", "check-published.py"), dest], cwd=dest, check=False)
    if check.returncode:
        sys.stdout.write(check.stdout.decode(errors="replace"))
        sys.exit(f"leak check failed (exit {check.returncode}); nothing was committed. Fix the files on {ref} and rerun.")
    version = open(os.path.join(dest, "VERSION"), encoding="utf-8").read().strip()
    return version, sum(len(fs) for _, _, fs in os.walk(dest)), dropped


def commit_all(repo, env, message, expected):
    # -f: every exported file is tracked on the ref, so no ignore rule (the repo's or ~/.config/git/ignore) may drop one
    run(["git", "-c", "core.excludesFile=" + os.devnull, "add", "-A", "-f"], cwd=repo, env=env)
    run(["git", "commit", "-q", "-m", message], cwd=repo, env=env)
    files = run(["git", "ls-files"], cwd=repo, env=env).stdout.decode().count("\n")
    if files != expected:
        sys.exit(f"committed {files} files but exported {expected}: check {repo} before publishing")
    return files


def fresh(o, name, email):
    out = os.path.abspath(o.out)
    if os.path.exists(out) and os.listdir(out):
        sys.exit(f"{out} exists and is not empty")
    os.makedirs(out, exist_ok=True)
    version, exported, dropped = build_tree(o.ref, out, o.allow_no_license)
    env = git_env(name, email)
    run(["git", "init", "-q", "-b", "main"], cwd=out, env=env)
    files = commit_all(out, env, o.message or f"Initial public release {version}", exported)
    print(f"public snapshot ready: {out}  ({files} files, 1 commit by {name} <{email}>, version {version}; "
          f"{dropped} restricted library previews left out)")
    print("leak check: clean. Review it, then publish (not done by this script):")
    print("  gh repo create <org>/<name> --private --source . --remote origin   # review on GitHub first")
    print("  git push -u origin main")
    print("  gh repo edit <org>/<name> --visibility public --accept-visibility-change-consequences")


def last_release(clone, email, env):
    """Newest commit in the clone's history authored by the release identity (only release commits use it)."""
    for line in run(["git", "log", "--format=%H %ae", "HEAD"], cwd=clone, env=env).stdout.decode().splitlines():
        sha, _, author = line.partition(" ")
        if author == email:
            return sha
    return None


def update(o, name, email):
    clone = os.path.abspath(o.update)
    if not os.path.isdir(os.path.join(clone, ".git")):
        sys.exit(f"{clone} is not a git clone of the public repo (no .git folder)")
    env = git_env(name, email)
    if run(["git", "status", "--porcelain"], cwd=clone, env=env).stdout.strip():
        sys.exit(f"{clone} has uncommitted changes: commit or discard them first")
    start = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=clone, env=env).stdout.decode().strip()
    last = last_release(clone, email, env)
    if last is None:
        sys.exit(f"no commit by {name} <{email}> in {clone}: not a clone of the public repo? (first release: --out)")
    public_only = run(["git", "diff", "--name-only", last, "HEAD"], cwd=clone, env=env).stdout.decode().split()
    if public_only and not o.ported:
        print(f"changed on the public repo since the last release ({last[:9]}), the export would overwrite them:")
        for f in public_only[:30]:
            print("  " + f)
        sys.exit("port those changes into this repo first, then rerun with --ported")
    with tempfile.TemporaryDirectory(prefix="public-release-") as tmp:
        tree = os.path.join(tmp, "tree")
        os.makedirs(tree)
        version, exported, dropped = build_tree(o.ref, tree, o.allow_no_license)
        branch = o.branch or f"release/v{version}"
        if run(["git", "rev-parse", "--verify", "-q", "refs/heads/" + branch], cwd=clone, env=env, check=False).returncode == 0:
            sys.exit(f"branch {branch} already exists in {clone}: delete it or pass --branch")
        before = set(run(["git", "ls-files"], cwd=clone, env=env).stdout.decode().splitlines())
        run(["git", "checkout", "-q", "-b", branch], cwd=clone, env=env)
        for entry in os.listdir(clone):  # replace the whole tree; keep only the clone's .git
            if entry == ".git":
                continue
            p = os.path.join(clone, entry)
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
        shutil.copytree(tree, clone, symlinks=True, dirs_exist_ok=True)
    run(["git", "-c", "core.excludesFile=" + os.devnull, "add", "-A", "-f"], cwd=clone, env=env)
    if run(["git", "diff", "--cached", "--quiet"], cwd=clone, env=env, check=False).returncode == 0:
        run(["git", "checkout", "-q", start], cwd=clone, env=env)
        run(["git", "branch", "-q", "-D", branch], cwd=clone, env=env)
        print(f"nothing to release: the public tree already matches {o.ref} (version {version}); no branch made")
        return
    files = commit_all(clone, env, o.message or f"Release {version}", exported)
    after = set(run(["git", "ls-files"], cwd=clone, env=env).stdout.decode().splitlines())
    stat = run(["git", "diff", "--shortstat", "HEAD~1", "HEAD"], cwd=clone, env=env).stdout.decode().strip()
    removed = sorted(before - after)
    print(f"release commit ready: {clone} branch {branch}  ({files} files, by {name} <{email}>, version {version}; "
          f"{dropped} restricted library previews left out)")
    print(f"  {stat}; {len(after - before)} files added, {len(removed)} removed")
    if removed:
        print("  removed:")
        for f in removed[:30]:
            print("    " + f)
        if len(removed) > 30:
            print(f"    … and {len(removed) - 30} more (git diff --stat {start} {branch})")
    print("leak check: clean. Review it, then publish (not done by this script):")
    print(f"  git push -u origin {branch}")
    print(f"  gh pr create --base {start} --head {branch} --title 'Release {version}'")
    print(f"  # after merge: git tag -a v{version} -m 'v{version}' && git push origin v{version}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--out", help="first release: new folder for the public repo (must not exist or be empty)")
    where.add_argument("--update", metavar="CLONE", help="later release: a clean clone of the public repo")
    ap.add_argument("--branch", default=None, help="--update only: release branch (default release/v<VERSION>)")
    ap.add_argument("--ported", action="store_true",
                    help="--update only: changes made on the public repo since the last release are already in --ref")
    ap.add_argument("--ref", default="HEAD", help="branch / commit to export (default HEAD)")
    ap.add_argument("--author", default=DEFAULT_AUTHOR, help=f"commit identity (default {DEFAULT_AUTHOR!r})")
    ap.add_argument("--message", default=None,
                    help="commit message (default: 'Initial public release <VERSION>' / 'Release <VERSION>')")
    ap.add_argument("--allow-no-license", action="store_true", help="build even without a LICENSE file (do not publish)")
    o = ap.parse_args()
    target = os.path.abspath(o.out or o.update)
    if target == ROOT or target.startswith(ROOT + os.sep):
        sys.exit("--out / --update must be outside this repo")
    name, email = parse_author(o.author)
    (fresh if o.out else update)(o, name, email)


if __name__ == "__main__":
    main()
