"""Machine check for the MV workflow (0 credits), runs on macOS and Windows. Never prints a token.

  python3 scripts/doctor.py                              check, print what is missing; exit 1 when a REQUIRED item is missing
  python3 scripts/doctor.py --install                    print the plan to install what is missing (installs nothing yet)
  python3 scripts/doctor.py --install --yes              install what is missing (only after the user agreed)
  python3 scripts/doctor.py --install --yes --required-only  install the required items only
  python3 scripts/doctor.py --minimal                    only for the mv-short-studio shortcut path: .venv becomes optional
                                                         (that path's scripts run on plain python3, no torch needed)
  python3 scripts/doctor.py --login                      `cremi login` (>=0.8): opens the browser, WAITS for you to click
                                                         Allow, then checks with `cremi doctor` (up to ~11 min => run it in
                                                         the background)
  python3 scripts/doctor.py --login --no-browser         ONLY when this machine cannot open a browser: prints a link to
                                                         open on another computer/phone that is signed in to Cremi

Windows without python3: run `powershell -ExecutionPolicy Bypass -File scripts\\doctor.ps1` (same flags).
When Claude runs it for the user: check -> show the list + ask ONCE -> `--install --yes`.
Old flags (`--cai`, `--dong-y`, `--chi-bat-buoc`, `--dang-nhap`, `--khong-trinh-duyet`, `--rut-gon`) still work and
print a deprecation notice.
"""
import argparse
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _doctor_platform as M  # noqa: E402
from _doctor_tools import check_optional, check_step1, check_system  # noqa: E402
from _doctor_items import (CREMI_MIN, INSTALLER, OPTIONAL, REQUIRED, STEP1, check_cremi, check_packages,  # noqa: E402
                           check_python, cremi_version, env_without_key, is_logged_in)
from _cremi_argv import cremi_argv  # noqa: E402
from _legacy_names import translate_argv  # noqa: E402

LEGACY_FLAGS = {"--cai": "--install", "--dong-y": "--yes", "--chi-bat-buoc": "--required-only", "--dang-nhap": "--login",
                "--khong-trinh-duyet": "--no-browser", "--rut-gon": "--minimal"}

# lifetime of the server's login code (`expires_in`, 600 s) + 30 s slack; the whole command still runs longer than the
# 10-minute cap of a foreground Bash call => run it in the background. Raise this if the server raises its lifetime.
MAX_WAIT_S = 630


def show(argv):
    if callable(argv):
        return getattr(argv, "command", "(doctor downloads it with Python)")
    return subprocess.list2cmdline(argv) if M.WIN else shlex.join(map(str, argv))


def login(no_browser=False):
    """`cremi login` (0.7+): device flow — the CLI prints a link + code, opens the browser, waits for you to click Allow
    (the code lives 10 minutes). The token never passes through a person, the chat or the clipboard; the CLI writes
    ~/.config/cremi/config.json itself (mode 600)."""
    if not shutil.which("cremi"):
        print("cremi is not installed — run `python3 scripts/doctor.py --install` first")
        return 1
    env = env_without_key()  # CREMI_API_KEY makes the CLI skip the browser, and hides the saved login when checking
    if os.environ.get("CREMI_API_KEY"):
        print("note: CREMI_API_KEY is set — it overrides the saved login in every cremi command; ignoring it for login")
    if is_logged_in(env):
        print("cremi is already logged in and connected — no need to log in again")
        return 0
    _, v = M.run(cremi_argv() + ["--version"])
    ver = cremi_version(v)
    if ver is None or ver < CREMI_MIN:
        print(f"cremi {v.strip() or '?'} is too old — needs >=0.8.0: `python3 scripts/doctor.py --install`")
        return 1
    if no_browser:
        print("WAITING FOR APPROVAL: open the link printed below on a computer or phone that is signed in to Cremi, "
              "check the code on the page matches the code printed below, then click Allow. The code expires in "
              "10 minutes.", flush=True)
    else:
        print("WAITING FOR APPROVAL: the CLI opens the Cremi «Connect Cremi CLI» page in the browser (if it cannot, it "
              "prints «open this link» — open that link). Check the code on the page matches the code printed below, "
              "then click Allow (sign in to Cremi first if needed). The code expires in 10 minutes.", flush=True)
    argv = cremi_argv() + ["login"] + (["--no-browser"] if no_browser else [])
    lines = []
    try:  # the CLI prints the link + code on stderr: echo each line at once. The token is never printed (CLI masks it)
        p = subprocess.Popen(argv, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                             encoding="utf-8", errors="replace")
    except OSError as e:
        print(f"could not run cremi: {e}")
        return 1
    timer = threading.Timer(MAX_WAIT_S, p.kill)  # the CLI gives up after 10 minutes itself; this guards against a hang
    timer.daemon = True
    timer.start()
    try:
        for line in p.stderr:
            # the CLI suggests `--api-key <token>` when browser login cannot start: copying tokens is against the rules
            line = re.sub(r"\s*Use `cremi login --api-key <token>` instead\.", "", line)
            print(line, end="", flush=True)
            lines.append(line)
        rc = p.wait()
    finally:
        timer.cancel()
        if p.poll() is None:
            p.kill()
    if rc != 0:
        if "Could not start browser login" in "".join(lines):
            print("the Cremi site does not accept browser login yet (the CLI needs the site's /cli/approve page). "
                  "Do not switch to copying a token: tell the repo maintainer, run --login again once the site has it")
        elif rc == 3:  # the CLI's EXIT.NETWORK: could not reach the server at start
            print("could not reach the Cremi server (exit 3) — check the network and run --login again")
        else:  # 2 = denied / code expired / already used; other = killed by the guard or an unknown error
            print(f"login did not finish (exit {rc}) — denied, code expired, or over {MAX_WAIT_S // 60} minutes: "
                  "run --login again")
        return 1
    if not is_logged_in(env):
        print("cremi login reported success but `cremi doctor` is not Connected: yes — run `cremi doctor` and read the "
              "Problem line")
        return 1
    print("LOGGED IN: `cremi doctor` -> Connected: yes")
    return 0


def plan(items, required_only):
    steps, seen = [], set()
    for it in items:
        if it["ok"] or (required_only and it["group"] != REQUIRED):
            continue
        for desc, argv in it["steps"]:
            k = desc if callable(argv) else show(argv)
            if k not in seen:
                seen.add(k)
                steps.append((desc, argv))
    return steps


def run_step(desc, argv):
    try:
        if callable(argv):
            return argv()
        exe = shutil.which(str(argv[0])) or str(argv[0])
        return subprocess.run([exe, *map(str, argv[1:])]).returncode
    except Exception as e:  # noqa: BLE001 — one broken step must not stop the whole plan
        print(f"     -> {type(e).__name__}: {e}")
        return 1


def check_all():
    py_items, packages = check_python()
    return (check_cremi() + check_system() + py_items + (check_packages(packages) if packages else [])
            + check_step1() + check_optional())


def minimal(items, on):
    """--minimal: mv-short-studio needs only python3 + ffmpeg + cremi => every .venv item drops to optional."""
    for it in items if on else []:
        if it["group"] == REQUIRED and ".venv" in it["name"]:
            it.update(group=OPTIONAL, name=it["name"] + " (not needed for the shortcut path)")
    return items


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    argv = translate_argv(sys.argv[1:], "doctor.py", flags=LEGACY_FLAGS)
    ap = argparse.ArgumentParser(add_help=True, description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--yes", action="store_true")
    ap.add_argument("--required-only", action="store_true")
    ap.add_argument("--login", action="store_true")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--minimal", action="store_true")
    o = ap.parse_args(argv)
    added = M.ADDED_PATH
    if o.login:
        return login(o.no_browser)
    os_name = {"Darwin": "macOS " + platform.mac_ver()[0], "Windows": "Windows " + platform.release()}.get(
        platform.system(), platform.system())
    print(f"System: {os_name} {platform.machine()} · installer: {INSTALLER or 'none'}")
    if added:
        print("  this session's PATH was missing (added for the check): " + os.pathsep.join(added))
        print("  => in Claude Desktop: if a command is still not found after installing, quit the app completely and"
              " reopen it (a terminal session needs no restart)")
    items = minimal(check_all(), o.minimal)
    for group in (REQUIRED, STEP1, OPTIONAL):
        print(f"== {group}")
        for it in (x for x in items if x["group"] == group):
            label = "ok     " if it["ok"] else ("MISSING" if group == REQUIRED else "opt    ")
            print(f"  {label} {it['name']}")
            if not it["ok"] and it["hint"]:
                print(f"           install: {it['hint']}")
    if o.install:
        print("\n== Install plan" + (" (required only)" if o.required_only else ""))
        steps = plan(items, o.required_only)
        for n, (desc, argv) in enumerate(steps, 1):
            print(f"  {n}. {desc}\n     $ {show(argv)}")
            if o.yes:
                if run_step(desc, argv) != 0:
                    print("     -> failed, skipped")
                M.extend_path()  # later steps (e.g. npm after winget installed node) see the command just installed
        if not steps:
            print("  nothing to install automatically")
        elif not o.yes:
            print("  (nothing installed yet — ask the user, then run again with --install --yes)")
        if not INSTALLER:
            print("  no installer: Mac => install Homebrew from https://brew.sh · Windows => install «App Installer» "
                  "(winget) from the Microsoft Store, or Chocolatey")
        if o.yes and M.WIN:
            print("  Windows: after installing, quit Claude Desktop completely and reopen it so the new PATH applies, "
                  "then check again")
    if o.install and o.yes and steps:  # the RESULT must be the state AFTER installing, not at the first check
        items = minimal(check_all(), o.minimal)
        left = [x["name"] for x in items if not x["ok"] and x["group"] == REQUIRED]
        print("\n== Check again after installing"
              + ("".join(f"\n  MISSING {t}" for t in left) if left else "\n  all required items present"))
    print()
    if any(not x["ok"] and x["group"] == REQUIRED for x in items):
        print("RESULT: required items missing (MISSING lines)")
        return 1
    print("RESULT: all required items present")
    return 0


if __name__ == "__main__":
    sys.exit(main())
