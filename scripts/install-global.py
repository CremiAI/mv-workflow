"""GLOBAL install / removal of one repo skill — opt-in, one skill at a time. $0, writes only under the agent's skill folder.

  python3 -I scripts/install-global.py install <skill> [--agent claude|codex]   # copy to <skill folder>/cremi-<skill>/
  python3 -I scripts/install-global.py remove  <skill> [--agent claude|codex]   # remove exactly the installed copy
  python3 -I scripts/install-global.py list    [--agent claude|codex]           # what is installed, from which version

By default the repo installs NOTHING globally; only this command writes outside the repo, and only when you name a
skill. There is no "install everything" command. Skill folder: claude = `$CLAUDE_CONFIG_DIR/skills` (default
`~/.claude/skills`), codex = `$CODEX_HOME/skills` (default `~/.codex/skills`).

- The target name carries a `cremi-` prefix (`cremi-mv-storyboard`) so it never clashes with a skill of yours of the
  same name; `name:` in SKILL.md is changed to match. Target already exists (whoever made it) => stop, exit 3, no
  overwrite.
- The record `.cremi-install.json` in the installed folder holds version, commit and a hash of every file. `remove`
  deletes only files listed in the record whose hash still matches; a file you edited => stop, exit 4, nothing
  deleted. A folder without a record was not installed by this command => exit 4.
- The copy does NOT update itself (to update: `remove`, pull the repo, `install` again), has no credit-cap hook, and
  the commands in its SKILL.md still assume they run from the repo root — the top of SKILL.md names the source repo and
  says to prefer the repo's own skill inside the repo (both load there).
Old names (`cai`, `ds`, `go`) still work and print a deprecation notice.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _legacy_names import translate_argv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORD = ".cremi-install.json"
OLD_RECORD = ".cremi-cai.json"  # name used before 0.15.0; `remove` and `list` still read it
PREFIX = "cremi-"
LEGACY_SUBCOMMANDS = {"cai": "install", "ds": "list", "go": "remove"}


def agent_skills_dir(agent):
    if agent == "codex":
        return os.path.join(os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex"), "skills")
    return os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"), "skills")


def file_hash(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def read_text(p, default=""):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return default


def record_path(target):
    """Path of the install record in target (the pre-0.15 name when only that one exists)."""
    new, old = os.path.join(target, RECORD), os.path.join(target, OLD_RECORD)
    return old if not os.path.isfile(new) and os.path.isfile(old) else new


def install(o):
    source = os.path.join(ROOT, ".claude", "skills", o.skill)
    if not os.path.isfile(os.path.join(source, "SKILL.md")):
        have = sorted(d for d in os.listdir(os.path.join(ROOT, ".claude", "skills")) if not d.startswith("."))
        sys.exit(f"no skill '{o.skill}'. Available: {', '.join(have)}")
    target = os.path.join(agent_skills_dir(o.agent), PREFIX + o.skill)
    if os.path.lexists(target):
        print(f"STOP: {target} already exists — not overwriting. Remove the old copy with `remove {o.skill}` "
              "(if this command installed it), then install again.")
        sys.exit(3)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    sk = os.path.join(target, "SKILL.md")
    s = read_text(sk) + "\n"
    s = s.replace(f"\nname: {o.skill}\n", f"\nname: {PREFIX}{o.skill}\n", 1)
    ver = read_text(os.path.join(ROOT, "VERSION"), "?")
    note = (f"\n> Global install of `{o.skill}` from cremi-mv-workflow {ver} (repo: `{ROOT}`). Commands in this file "
            f"run from the ROOT of that repo (`cd` there first; the repo check below then passes); this copy does not "
            f"update itself and has no credit-cap hook. Inside that repo, use its own `{o.skill}` skill, not this copy.\n")
    end = s.find("\n---\n", 4)
    s = s[:end + 5] + note + s[end + 5:] if end > 0 else note + s
    with open(sk, "w", encoding="utf-8") as f:
        f.write(s)
    files = {}
    for d, _ds, fs in os.walk(target):
        for fn in fs:
            p = os.path.join(d, fn)
            files[os.path.relpath(p, target).replace(os.sep, "/")] = file_hash(p)
    try:
        import _workflow_source as ws
        commit = ws.source_info().get("commit")
    except Exception:  # noqa: BLE001 — installs without git too (ZIP download)
        commit = None
    with open(os.path.join(target, RECORD), "w", encoding="utf-8") as f:
        json.dump({"skill": o.skill, "version": ver, "commit": commit, "repo": ROOT, "files": files}, f, indent=1,
                  ensure_ascii=False)
    print(f"installed {o.skill} -> {target} ({len(files)} files, version {ver})")


def remove(o):
    target = os.path.join(agent_skills_dir(o.agent), PREFIX + o.skill)
    record = record_path(target)
    if not os.path.isdir(target):
        print(f"no {target} — nothing to remove")
        return
    try:
        with open(record, encoding="utf-8") as f:
            files = json.load(f)["files"]
    except (OSError, ValueError, KeyError):
        print(f"STOP: {target} has no {RECORD} record — this command did not install it, not deleting.")
        sys.exit(4)
    present = {}
    for d, _ds, fs in os.walk(target):
        for fn in fs:
            p = os.path.join(d, fn)
            r = os.path.relpath(p, target).replace(os.sep, "/")
            if r not in (RECORD, OLD_RECORD):
                present[r] = p
    changed = [r for r, p in present.items() if files.get(r) != file_hash(p)]
    if changed:
        print(f"STOP: files edited or added after install: {', '.join(sorted(changed))} — nothing deleted. Copy what "
              "you want to keep somewhere else, then delete the folder by hand.")
        sys.exit(4)
    for p in present.values():
        os.remove(p)
    os.remove(record)
    for d, _ds, _fs in sorted(os.walk(target), key=lambda x: -len(x[0])):
        try:
            os.rmdir(d)
        except OSError:
            pass
    print(f"removed {target} ({len(present)} files)")


def list_installed(o):
    base = agent_skills_dir(o.agent)
    found = []
    for d in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        p = record_path(os.path.join(base, d))
        if d.startswith(PREFIX) and os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                s = json.load(f)
            found.append(f"{d}  version {s.get('version')}  commit {s.get('commit')}")
    print("\n".join(found) if found else f"no skill from this repo is installed in {base}")
    if found:
        print(f"the repo is now at version {read_text(os.path.join(ROOT, 'VERSION'), '?')} — for an older copy, "
              "`remove` then `install` again")


def main():
    argv = translate_argv(sys.argv[1:], "install-global.py", subcommands=LEGACY_SUBCOMMANDS)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    for name, f in (("install", install), ("remove", remove)):
        p = sub.add_parser(name)
        p.add_argument("skill", help="exactly ONE skill name from .claude/skills/ (there is no 'all')")
        p.add_argument("--agent", choices=("claude", "codex"), default="claude")
        p.set_defaults(f=f)
    p = sub.add_parser("list")
    p.add_argument("--agent", choices=("claude", "codex"), default="claude")
    p.set_defaults(f=list_installed)
    o = ap.parse_args(argv)
    if getattr(o, "skill", "") and ("/" in o.skill or "\\" in o.skill or o.skill in (".", "..")):
        sys.exit("invalid skill name")
    o.f(o)


if __name__ == "__main__":
    main()
