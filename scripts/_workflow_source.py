"""Provenance of the running workflow copy: branch, VERSION, commit, uncommitted edits or not. $0, read-only.

Shared by `mv-make/scripts/project.py` (writes into project.json) and `mv-edit/scripts/assemble-mv.py` (writes into
the exported file). Never raises: no git or a folder that is not a repo (ZIP download) => `branch: "zip"`; a `.git`
but git does not run => `branch: null`. VERSION missing => `version: null`.
"""
import datetime
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREFIX = "cremi-mv-workflow"


def _git(root, *a):
    try:
        r = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def source_info(root=ROOT):
    """{branch, version, commit, dirty} of the workflow repo at `root`."""
    try:
        version = open(os.path.join(root, "VERSION"), encoding="utf-8").read().strip() or None
    except OSError:
        version = None
    if not os.path.exists(os.path.join(root, ".git")):
        return {"branch": "zip", "version": version, "commit": None, "dirty": None}
    commit = _git(root, "rev-parse", "--short=12", "HEAD")
    if commit is None:  # a .git, but git is missing / broken / the repo has no commit yet
        return {"branch": None, "version": version, "commit": None, "dirty": None}
    branch = _git(root, "branch", "--show-current") or "detached"
    st = _git(root, "status", "--porcelain")
    return {"branch": branch, "version": version, "commit": commit, "dirty": None if st is None else bool(st)}


def log_entry(step, info=None):
    """One workflow_log entry: {at, step, branch, version, commit, dirty}."""
    return {"at": datetime.datetime.now().isoformat(timespec="seconds"), "step": step, **(info or source_info())}


def source_string(info):
    """String written into the `comment` metadata of the mp4: `cremi-mv-workflow <branch> <version> <commit>`."""
    c = info.get("commit") or "-"
    if info.get("dirty"):
        c += "-dirty"
    return f"{PREFIX} {info.get('branch') or '-'} {info.get('version') or '-'} {c}"


def parse_source_string(s):
    """Inverse of `source_string`; None when the string is not from the workflow."""
    p = (s or "").split()
    if len(p) != 4 or p[0] != PREFIX:
        return None
    br, ver, c = (None if x == "-" else x for x in p[1:])
    dirty = None
    if c:
        dirty = c.endswith("-dirty")
        c = c[:-6] if dirty else c
    return {"branch": br, "version": ver, "commit": c, "dirty": dirty}
