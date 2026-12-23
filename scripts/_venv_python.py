"""Which Python builds the repo's .venv, and how doctor gets one when the machine has none. $0, local.

The song-analysis stack in requirements.txt (numpy <2.3, torch, mediapipe, beat_this) installs on CPython 3.10–3.13.
`python3` can be newer than that: on 2026-12-22 Homebrew's python3 was 3.15, numpy had no wheel for it and its source
build failed, so `doctor --install --yes` left .venv without numpy/torch. doctor therefore never builds .venv with
whatever `python3` is: it picks an installed 3.13 → 3.10, and if there is none it installs Python 3.13 first (uv,
Homebrew or winget — the machine's own installer) and picks again.
"""
import os
import shutil
import subprocess
import sys

VENV_OK = ((3, 13), (3, 12), (3, 11), (3, 10))  # preference order; the requirements are known to work on 3.12 and 3.13
FETCH = "3.13"
WIN = os.name == "nt"
BREW_PREFIXES = ("/opt/homebrew/opt", "/usr/local/opt")  # Homebrew's versioned pythons, even when not linked on PATH


def version_of(exe):
    """(major, minor) of a Python executable, or None when it does not run."""
    try:
        p = subprocess.run([exe, "-I", "-c", "import sys;print(*sys.version_info[:2])"], capture_output=True,
                           text=True, timeout=30)
        major, minor = p.stdout.split()[:2]
        return int(major), int(minor)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def _candidates():
    seen = []
    for major, minor in VENV_OK:
        for exe in [shutil.which(f"python{major}.{minor}")] + \
                [f"{d}/python@{major}.{minor}/bin/python{major}.{minor}" for d in BREW_PREFIXES]:
            if exe and os.path.isfile(exe):
                seen.append(exe)
        if WIN and shutil.which("py"):  # the Python launcher knows every installed version
            try:
                p = subprocess.run(["py", f"-{major}.{minor}", "-c", "import sys;print(sys.executable)"],
                                   capture_output=True, text=True, timeout=30)
                if p.returncode == 0 and p.stdout.strip():
                    seen.append(p.stdout.strip())
            except (OSError, subprocess.SubprocessError):
                pass
        if shutil.which("uv"):  # a Python that uv installed (uv python install) is not on PATH
            try:
                p = subprocess.run(["uv", "python", "find", f"{major}.{minor}"], capture_output=True, text=True,
                                   timeout=30)
                if p.returncode == 0 and p.stdout.strip():
                    seen.append(p.stdout.strip().splitlines()[-1])
            except (OSError, subprocess.SubprocessError):
                pass
    seen += [sys.executable, shutil.which("python3") or ""]
    return [x for x in seen if x]


def find_base():
    """Path of the best installed Python for .venv (3.13 first), or None."""
    found = {}
    for exe in _candidates():
        v = version_of(exe)
        if v in VENV_OK and v not in found:
            found[v] = exe
    return next((found[v] for v in VENV_OK if v in found), None)


def fetch_step(installer):
    """(description, argv) that installs Python 3.13 with this machine's installer, or None."""
    if shutil.which("uv"):
        return (f"install Python {FETCH} (uv)", ["uv", "python", "install", FETCH])
    if installer == "brew":
        return (f"install Python {FETCH} (Homebrew; python3 itself stays as it is)", ["brew", "install",
                                                                                     f"python@{FETCH}"])
    if installer == "winget":
        return (f"install Python {FETCH} (winget)", ["winget", "install", "-e", "--id", f"Python.Python.{FETCH}",
                                                    "--accept-package-agreements", "--accept-source-agreements"])
    return None


def create_step(venv, replace=False):
    """A doctor step (a callable with a `command` label) that picks the Python AT RUN TIME — after a fetch step — and
    builds .venv with it. replace=True first deletes a .venv built with an unsupported Python (it holds only packages
    that pip can install again)."""
    def run():
        base = find_base()
        if base is None:
            print(f"     -> no Python {' / '.join('%d.%d' % v for v in VENV_OK)} found: install Python {FETCH} "
                  "(Mac: brew install python@3.13 · Windows: winget install -e --id Python.Python.3.13) and run again")
            return 1
        if replace and os.path.isdir(venv):
            shutil.rmtree(venv)
        print(f"     -> building .venv with {base}")
        return subprocess.run([base, "-m", "venv", str(venv)]).returncode
    base = find_base()
    run.command = (f"{base} -m venv {venv}" if base else f"(Python {FETCH} once installed) -m venv {venv}") + \
        (" (replaces the old .venv)" if replace else "")
    return ("rebuild .venv with a supported Python" if replace else "create .venv", run)


def describe(v):
    return "%d.%d" % v if v else "?"
