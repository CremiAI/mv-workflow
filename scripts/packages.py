"""Enable / disable OPTIONAL skill packages from `packages/` on this machine only. $0, no network, no global config.

  python3 -I scripts/packages.py list                          # list packages + status
  python3 -I scripts/packages.py enable <package> [--copy]     # enable: link packages/<package> into .claude/skills/<package>
  python3 -I scripts/packages.py disable <package>             # disable: remove .claude/skills/<package> (packages/<package> stays)

Why: everything in `.claude/skills/` loads for EVERYONE who opens the repo. Optional packages live in
`packages/<package>/` (Claude Code does not scan that folder), so the skill list does not change until you enable one.
Enabling creates a local `.claude/skills/<package>` that is gitignored (`.gitignore` has a `/.claude/skills/<package>`
line; the script refuses to enable a package without that line, so the enabled copy cannot slip into a commit).

How it links (picked per machine): relative symlink (macOS / Linux / Windows with Developer Mode) -> junction
(Windows, no admin rights needed) -> a copy marked with `.package.json` (`--copy` forces this). A copy does not update
itself: `list` reports when the package VERSION has moved on; run `enable` again to copy it fresh. Open a new Claude
Code session after enabling/disabling.
Exit: 0 done · 1 usage error · 2 refused (the target is not an enabled copy made by this script, or not gitignored).
Old names (`ds`, `bat`, `go`, `--chep`) still work and print a deprecation notice.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _legacy_names import translate_argv  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKER = ".package.json"
OLD_MARKER = ".cai-goi.json"  # name used before 0.15.0; still recognised
LEGACY_SUBCOMMANDS = {"ds": "list", "bat": "enable", "go": "disable"}
LEGACY_FLAGS = {"--chep": "--copy"}


def list_packages(root):
    d = os.path.join(root, "packages")
    if not os.path.isdir(d):
        return []
    return sorted(x for x in os.listdir(d)
                  if not x.startswith(("_", ".")) and os.path.exists(os.path.join(d, x, "SKILL.md")))


def version(p):
    try:
        with open(os.path.join(p, "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return None


def is_junction(p):
    f = getattr(os.path, "isjunction", None)  # Python >= 3.12
    return bool(f and f(p))


def read_marker(dst):
    """The copy marker as {package, version, source}; reads the pre-0.15 `.cai-goi.json` too. None when absent."""
    for name in (MARKER, OLD_MARKER):
        try:
            with open(os.path.join(dst, name), encoding="utf-8") as f:
                m = json.load(f)
        except (OSError, ValueError):
            continue
        if not isinstance(m, dict):
            return None
        return {"package": m.get("package", m.get("goi")), "version": m.get("version"),
                "source": m.get("source", m.get("nguon"))}
    return None


def status(root, name):
    """'off' | 'linked' | 'copied' | 'copied-stale' | 'foreign' (target exists but is not this script's enabled copy)."""
    dst = os.path.join(root, ".claude", "skills", name)
    src = os.path.join(root, "packages", name)
    if os.path.islink(dst) or is_junction(dst):
        return "linked" if os.path.realpath(dst) == os.path.realpath(src) else "foreign"
    if not os.path.exists(dst):
        return "off"
    marker = read_marker(dst)
    if marker is None or marker["package"] != name:
        return "foreign"
    return "copied" if marker["version"] == version(src) else "copied-stale"


def is_gitignored(root, name):
    rel = f".claude/skills/{name}"
    try:
        r = subprocess.run(["git", "-C", root, "check-ignore", "-q", "--no-index", rel], capture_output=True)
        if r.returncode in (0, 1):
            return r.returncode == 0
    except OSError:
        pass
    try:  # no git (ZIP download): read .gitignore directly
        with open(os.path.join(root, ".gitignore"), encoding="utf-8") as f:
            return any(line.strip().rstrip("/") in (rel, "/" + rel) for line in f)
    except OSError:
        return False


def _link(src, dst, copy):
    """Link src -> dst. Returns the method used."""
    if not copy:
        try:
            os.symlink(os.path.relpath(src, os.path.dirname(dst)), dst, target_is_directory=True)
            return "linked"
        except (OSError, NotImplementedError):
            pass
        if os.name == "nt":
            r = subprocess.run(["cmd", "/c", "mklink", "/J", dst, src], capture_output=True)
            if r.returncode == 0:
                return "junction"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    name = os.path.basename(dst)
    with open(os.path.join(dst, MARKER), "w", encoding="utf-8") as f:
        json.dump({"package": name, "version": version(src), "source": f"packages/{name}"}, f)
    return "copied"


def enable(root, name, copy=False):
    src = os.path.join(root, "packages", name)
    dst = os.path.join(root, ".claude", "skills", name)
    if name not in list_packages(root):
        print(f"no package '{name}'. Available: {', '.join(list_packages(root)) or '(none)'}", file=sys.stderr)
        return 1
    if not is_gitignored(root, name):
        print(f"REFUSED: .gitignore has no `/.claude/skills/{name}` line — the enabled copy would end up in a commit.",
              file=sys.stderr)
        return 2
    st = status(root, name)
    if st == "foreign":
        print(f"REFUSED: .claude/skills/{name} already exists and was not enabled by packages.py — leaving it alone.",
              file=sys.stderr)
        return 2
    if st == "linked" and not copy:
        print(f"{name}: already enabled (linked).")
        return 0
    if st != "off":
        disable(root, name, quiet=True)
    method = _link(src, dst, copy)
    agent_pointers(root)
    print(f"{name}: enabled ({method}) -> .claude/skills/{name} (+ a pointer in .agents/skills/{name} for Codex). "
          "Open a NEW Claude Code or Codex session in the repo to load it.")
    return 0


def disable(root, name, quiet=False):
    dst = os.path.join(root, ".claude", "skills", name)
    st = status(root, name)
    if st == "off":
        if not quiet:
            print(f"{name}: not enabled, nothing to disable.")
        return 0
    if st == "foreign":
        print(f"REFUSED: .claude/skills/{name} was not enabled by packages.py — not deleting it.", file=sys.stderr)
        return 2
    if os.path.islink(dst):
        os.unlink(dst)            # removes only the link; packages/<package> is untouched
    elif is_junction(dst):
        os.rmdir(dst)             # rmdir on a junction removes only the junction
    else:
        shutil.rmtree(dst)        # a marked copy; the source stays in packages/<package>, enable again to restore it
    agent_pointers(root)
    if not quiet:
        print(f"{name}: disabled. packages/{name} is unchanged; enable again: python3 -I scripts/packages.py enable {name}")
    return 0


def agent_pointers(root):
    """Refresh .agents/skills/ (pointer skills for Codex and other agents) after a package link changed."""
    try:
        spec = importlib.util.spec_from_file_location("sync_agent_skills",
                                                      os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                                   "sync-agent-skills.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.sync(root, quiet=True)
    except (OSError, AttributeError) as exc:  # pointers are a convenience for Codex; the package itself is enabled
        print(f"note: .agents/skills not refreshed ({exc}); run python3 -I scripts/sync-agent-skills.py",
              file=sys.stderr)


def main(argv=None):
    argv = translate_argv(sys.argv[1:] if argv is None else list(argv), "packages.py",
                          subcommands=LEGACY_SUBCOMMANDS, flags=LEGACY_FLAGS)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["list", "enable", "disable"])
    ap.add_argument("package", nargs="?")
    ap.add_argument("--copy", action="store_true", help="copy instead of linking")
    ap.add_argument("--root", default=ROOT, help=argparse.SUPPRESS)  # for tests
    o = ap.parse_args(argv)
    if o.command == "list":
        for name in list_packages(o.root):
            print(f"{name:24} {status(o.root, name):12} v{version(os.path.join(o.root, 'packages', name))}")
        return 0
    if not o.package:
        ap.error("missing package name")
    return enable(o.root, o.package, o.copy) if o.command == "enable" else disable(o.root, o.package)


if __name__ == "__main__":
    sys.exit(main())
