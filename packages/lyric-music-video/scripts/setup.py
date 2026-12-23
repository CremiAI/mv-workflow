#!/usr/bin/env python3
"""One-command setup of the skill's Python packages (macOS + Windows). Run it with any python3.

  python3 scripts/setup.py                  # find Python 3.11-3.13, make the skill's env, install the pinned packages,
                                            #   then run the doctor (about 1 GB, 3-6 minutes the first time)
  python3 scripts/setup.py --with demucs    # also voice separation (optional, about 300 MB more)
  python3 scripts/setup.py --minimal        # only what the steps need (no beat snap)
  python3 scripts/setup.py --python /path/to/python3.12    # use this interpreter
  python3 scripts/setup.py doctor           # check everything, with a 1-second smoke test; installs nothing
  python3 scripts/setup.py where            # print the env's python

Windows: `py scripts\\setup.py` when python3 is not found. The env lives in ~/.lyric-music-video/env (LYRIC_MV_ENV
overrides it); the skill's scripts re-run themselves inside it (_env.py), so nothing else changes. Re-running setup
is safe: it only installs what changed. Nothing here touches Cremi or spends credits.
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _env  # noqa: E402

ROOT = os.path.dirname(HERE)
REQ, CONS = os.path.join(ROOT, "requirements.txt"), os.path.join(ROOT, "constraints.txt")
OK_VERSIONS = ((3, 12), (3, 13), (3, 11))          # preference order
MARKER = "lyric-mv-setup.json"


def requirements(extras):
    """(pinned lines to install, all extra names) from requirements.txt; extras are tagged `# extra: <name>`."""
    keep, names = [], set()
    with open(REQ, encoding="utf-8") as f:
        text = f.read().splitlines()
    for ln in text:
        body, _, tag = ln.partition("# extra:")
        body = body.strip()
        if not body or body.startswith("#"):
            continue
        name = tag.split()[0] if tag.strip() else None
        if name:
            names.add(name)
        if name is None or name in extras:
            keep.append(body)
    return keep, names


def probe(exe):
    """(major, minor) of a Python that can make a venv, or None."""
    try:
        r = subprocess.run([exe, "-c", "import sys, venv, ensurepip; print('%d %d' % sys.version_info[:2])"],
                           capture_output=True, text=True, timeout=30)
        return tuple(int(x) for x in r.stdout.split()) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def candidates():
    home, out = os.path.expanduser("~"), [sys.executable]
    for v in ("3.12", "3.13", "3.11"):
        out += [shutil.which(f"python{v}") or ""]
        if os.name == "nt":
            r = subprocess.run(["py", f"-{v}", "-c", "import sys; print(sys.executable)"], capture_output=True,
                               text=True) if shutil.which("py") else None
            out += [r.stdout.strip() if r and r.returncode == 0 else ""]
            nv = v.replace(".", "")
            out += [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Python", f"Python{nv}", "python.exe"),
                    os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), f"Python{nv}", "python.exe")]
        else:
            out += [f"/opt/homebrew/bin/python{v}", f"/usr/local/bin/python{v}", f"/opt/homebrew/opt/python@{v}/bin/python{v}",
                    f"/Library/Frameworks/Python.framework/Versions/{v}/bin/python{v}"]
            out += sorted(glob.glob(os.path.join(home, ".local/share/uv/python", f"cpython-{v}.*", "bin", f"python{v}")))
            out += sorted(glob.glob(os.path.join(home, ".pyenv/versions", f"{v}.*", "bin", "python")))
        if shutil.which("uv"):
            r = subprocess.run(["uv", "python", "find", v], capture_output=True, text=True)
            out += [r.stdout.strip() if r.returncode == 0 else ""]
    out += [shutil.which("python3") or "", shutil.which("python") or ""]
    seen, uniq = set(), []
    for p in out:
        if p and os.path.exists(p) and os.path.realpath(p) not in seen:
            seen.add(os.path.realpath(p)); uniq.append(p)
    return uniq


def pick_python(forced=None):
    found = []
    for exe in ([forced] if forced else candidates()):
        v = probe(exe)
        if v:
            found.append((v, exe))
    for want in OK_VERSIONS:
        for v, exe in found:
            if v == want and os.path.realpath(exe) != os.path.realpath(_env.env_python()):
                return exe, v
    seen = ", ".join(f"{a}.{b} ({e})" for (a, b), e in found) or "none"
    how = ("  winget install -e --id Python.Python.3.12      (or the installer from https://www.python.org/downloads/windows/)"
           if os.name == "nt" else
           "  brew install python@3.12      (Homebrew)\n"
           "  or the macOS installer for 3.12 from https://www.python.org/downloads/macos/")
    sys.exit("This skill needs Python 3.11, 3.12 or 3.13 (its audio packages have no build for newer or older ones).\n"
             f"Pythons found: {seen}.\nInstall Python 3.12, then run this again:\n{how}\n"
             + ("  or, with uv:  uv python install 3.12\n" if shutil.which("uv") else ""))


def make_env(base):
    d, py = _env.env_dir(), _env.env_python()
    if os.path.exists(py) and probe(py) in OK_VERSIONS:
        return py, False
    if os.path.exists(d):                             # broken or wrong version: keep it aside, never delete
        os.rename(d, f"{d}.old-{time.strftime('%Y%m%d-%H%M%S')}")
    os.makedirs(os.path.dirname(d), exist_ok=True)
    subprocess.run([base, "-m", "venv", d], check=True)
    return py, True


def pip(py, *args):
    subprocess.run([py, "-m", "pip", "--disable-pip-version-check", *args], check=True)


def main(a):
    if a and a[0] == "where":
        print(_env.env_python()); return 0
    if a and a[0] == "doctor":
        return subprocess.call([sys.executable, os.path.join(HERE, "doctor.py"), *a[1:]])
    _, names = requirements(set())
    extras = set() if "--minimal" in a else {"librosa"}
    if "--with" in a:
        extras |= {x.strip() for x in a[a.index("--with") + 1].split(",") if x.strip()}
    unknown = extras - names
    if unknown:
        sys.exit(f"unknown --with {', '.join(sorted(unknown))} (choose from: {', '.join(sorted(names))})")
    pins, _ = requirements(extras)
    base, v = pick_python(a[a.index("--python") + 1] if "--python" in a else None)
    print(f"1/4 Python {v[0]}.{v[1]}: {base}", flush=True)
    py, new = make_env(base)
    print(f"2/4 {'made' if new else 'reusing'} the skill's env: {_env.env_dir()}", flush=True)
    print(f"3/4 installing {len(pins)} pinned packages ({', '.join(sorted(extras)) or 'no extras'}); "
          "the first time downloads about 1 GB, 3-6 minutes", flush=True)
    pip(py, "install", "-q", "--upgrade", "pip")
    req = os.path.join(_env.env_dir(), "requirements-installed.txt")
    with open(req, "w", encoding="utf-8") as f:
        f.write("\n".join(pins) + "\n")
    pip(py, "install", "-r", req, *(["-c", CONS] if os.path.exists(CONS) else []))
    with open(os.path.join(_env.env_dir(), MARKER), "w", encoding="utf-8") as f:
        json.dump({"python": base, "version": "%d.%d" % v, "extras": sorted(extras), "pins": pins,
                   "requirements_sha1": hashlib.sha1(open(REQ, "rb").read()).hexdigest(),
                   "at": time.strftime("%Y-%m-%dT%H:%M:%S")}, f, indent=1)
    print("4/4 doctor (smoke test)", flush=True)
    return subprocess.call([py, os.path.join(HERE, "doctor.py")])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
