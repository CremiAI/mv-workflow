"""OS-dependent part of doctor.py: PATH, running commands, installers (brew / winget / choco)."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

WIN = os.name == "nt"
MAC = sys.platform == "darwin"
ROOT = Path(__file__).resolve().parent.parent
VENV = ROOT / ".venv"
VENV_PY = VENV / ("Scripts/python.exe" if WIN else "bin/python")


def extend_path():
    """Claude Desktop may start with a short PATH; on Windows, a session that predates a winget install does not see
    the new PATH yet. Add the install folders that really exist on this machine to THIS PROCESS's PATH so the checks
    are right. Returns the list of folders added."""
    current = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    added = []
    if MAC:
        cand = ["/opt/homebrew/bin", "/usr/local/bin"]
    elif WIN:
        cand = []
        try:
            import winreg
            for hive, key in ((winreg.HKEY_CURRENT_USER, "Environment"),
                              (winreg.HKEY_LOCAL_MACHINE,
                               r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
                try:
                    with winreg.OpenKey(hive, key) as k:
                        cand += os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]).split(os.pathsep)
                except OSError:
                    pass
        except ImportError:
            pass
        e = os.environ.get
        cand += [os.path.join(e("LOCALAPPDATA", ""), r"Microsoft\WinGet\Links"),
                 os.path.join(e("APPDATA", ""), "npm"), os.path.join(e("ProgramFiles", ""), "nodejs"),
                 os.path.join(e("ProgramFiles", ""), r"Git\cmd"), os.path.join(e("LOCALAPPDATA", ""), r"Python\bin")]
    else:
        cand = []
    if not WIN:
        cand.append(os.path.expanduser("~/.cremi/bin"))  # where install.sh installs when the npm prefix is not writable
    low = {c.lower().rstrip("\\/") for c in current}
    for c in cand:
        if c and os.path.isdir(c) and c.lower().rstrip("\\/") not in low:
            added.append(c)
            low.add(c.lower().rstrip("\\/"))
    if added:
        os.environ["PATH"] = os.pathsep.join(current + added)
    return added


def have(name):
    return shutil.which(name)


def run(argv, timeout=60, env=None, stdout_only=False):
    """Run it; return (exit code, stdout+stderr — or stdout only). Command not found => (127, '')."""
    exe = shutil.which(str(argv[0])) or str(argv[0])
    try:
        p = subprocess.run([exe, *map(str, argv[1:])], capture_output=True, text=True, timeout=timeout,
                           env=env, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        return p.returncode, (p.stdout or "") + ("" if stdout_only else (p.stderr or ""))
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


def installer():
    """'brew' | 'winget' | 'choco' | None — the installer `--install --yes` uses on this machine."""
    if MAC:
        return "brew" if have("brew") else None
    if WIN:
        return "winget" if have("winget") else ("choco" if have("choco") else None)
    return None


WINGET = ["winget", "install", "-e", "--accept-source-agreements", "--accept-package-agreements", "--id"]


def package_commands(mac=None, winget=None, choco=None):
    """Install command of one system package per installer (argv lists), and a hint string for both systems."""
    cmds = {"brew": ["brew", "install", mac] if mac else None,
            "winget": WINGET + [winget] if winget else None,
            "choco": ["choco", "install", "-y", choco] if choco else None}
    win = " or ".join(x for x in (f"winget install -e --id {winget}" if winget else "",
                                  f"choco install -y {choco}" if choco else "") if x)
    hint = f"Mac: brew install {mac}" if mac else "Mac: —"
    hint += f" · Windows (PowerShell): {win or '— (see docs/windows.md)'}"
    return cmds, hint


# runs at import: every later `which` (including the installer choice) sees the extended PATH
ADDED_PATH = extend_path()
