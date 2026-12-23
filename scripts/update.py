"""Update the workflow repo = pull the repo. $0.

  python3 -I scripts/update.py            # git pull --ff-only, print old -> new VERSION + the new CHANGELOG entries
  python3 -I scripts/update.py --check    # only fetch + print what is new, change no file

- Uncommitted edits in git-tracked files => stop, exit 3, no pull (never overwrite your edits). `mv/` does not count
  (gitignored).
- Already up to date => "nothing new", exit 0.
- Diverged branch (cannot fast-forward) => stop, exit 4, print what to do; never rebases/merges by itself.
- ZIP download (no .git) => exit 2, reminds you to download a new archive.
GitHub Desktop: Fetch then Pull does the same; afterwards run this with `--check` to read the changelog.
The old flag `--kiem` still works and prints a deprecation notice.
"""
import argparse
import os
import re
import subprocess
import sys
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:  # this file is copied alone into a temp repo by the tests: work without the helper
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from _legacy_names import translate_argv
except ImportError:
    def translate_argv(argv, *_a, **_k):
        return list(argv)


def git(*a, check=True):
    r = subprocess.run(["git", "-C", ROOT, *a], capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode:
        sys.exit(f"git {' '.join(a)} failed: {(r.stderr or r.stdout).strip()[:300]}")
    return r


def read_at_ref(ref, path):
    r = git("show", f"{ref}:{path}", check=False)
    return r.stdout if r.returncode == 0 else ""


def new_entries(new_changelog, old_version):
    """The `## <version> …` entries above the old version's entry (CHANGELOG lists the newest first)."""
    out = []
    for block in re.split(r"(?m)^(?=## )", new_changelog):
        m = re.match(r"## ([0-9][^\s]*)", block)
        if not m:
            continue
        if m.group(1) == old_version:
            break
        out.append(block.rstrip())
    return out


def main():
    argv = translate_argv(sys.argv[1:], "update.py", flags={"--kiem": "--check"})
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="only show what is new, do not pull")
    o = ap.parse_args(argv)
    if not os.path.exists(os.path.join(ROOT, ".git")):
        print("This copy has no git (archive download) — update by downloading a new archive from the repo page.")
        sys.exit(2)
    if not o.check:
        dirty = git("status", "--porcelain", "--untracked-files=no").stdout.strip()
        if dirty:
            print("STOP: uncommitted edits — not pulling, so they are not overwritten:\n" + dirty)
            print("To keep them: commit to a branch with your name. To drop them: ask a developer first.")
            sys.exit(3)
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    upstream = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}", check=False)
    if upstream.returncode:
        print(f"Branch `{branch}` does not track a branch on GitHub — no idea where to pull from.")
        sys.exit(4)
    upstream = upstream.stdout.strip()
    git("fetch", "--quiet")
    v_old = (read_at_ref("HEAD", "VERSION") or "?").strip()
    v_new = (read_at_ref(upstream, "VERSION") or "?").strip()
    behind = int(git("rev-list", "--count", f"HEAD..{upstream}").stdout.strip() or 0)
    ahead = int(git("rev-list", "--count", f"{upstream}..HEAD").stdout.strip() or 0)
    if behind == 0:
        print(f"nothing new — `{branch}` is at {v_old}, matches {upstream}")
        return
    if ahead:
        print(f"STOP: `{branch}` has {ahead} commits not on {upstream} and {upstream} has {behind} new commits — "
              "cannot fast-forward. Ask a developer to combine them (rebase/merge); do not sort it out by hand.")
        sys.exit(4)
    entries = new_entries(read_at_ref(upstream, "CHANGELOG.md"), v_old)
    if o.check:
        print(f"new version available: {v_old} -> {v_new} ({behind} commits). Run again without --check to pull.")
    else:
        git("pull", "--ff-only", "--quiet")
        print(f"updated `{branch}`: {v_old} -> {v_new} ({behind} commits)")
    print("\n\n".join(entries) if entries else "(no new CHANGELOG entry — small change without a version bump)")


if __name__ == "__main__":
    main()
