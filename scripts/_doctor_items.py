"""The items doctor.py checks. Each item: group, name, ok, an install hint for both Mac and Windows, and the install
steps for this machine."""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import urllib.request
from pathlib import Path

import _doctor_platform as M
import _venv_python as VP
from _cremi_argv import cremi_argv

REQUIRED, STEP1, OPTIONAL = ("Required", "Step 1 song analysis (if missing, the script falls back or stops at that step)",
                             "Optional")
STEP1_PACKAGES = {"torch", "torchaudio", "beat_this"}
INSTALLER = M.installer()
VENV_PYTHON = str(M.VENV_PY)
REQUIREMENTS = str(M.ROOT / "requirements.txt")
PIP_ALL = ("install every Python package into .venv (torch ~2 GB)", [VENV_PYTHON, "-m", "pip", "install", "-r",
                                                                      REQUIREMENTS])


def _package_name(line):
    return re.split(r"[<>=!~ @\[;]", line)[0].strip().lower()


def _core_lines():
    """requirements.txt lines of the core packages (no torch/beat_this) — so `--required-only` does not pull ~2 GB of
    torch."""
    lines = [d.split(" #")[0].strip() for d in Path(REQUIREMENTS).read_text(encoding="utf-8").splitlines()]
    return [d for d in lines if d and not d.startswith("#") and _package_name(d) not in STEP1_PACKAGES]


PIP_CORE = ("install the core packages into .venv (numpy, opencv, librosa…)",
            [VENV_PYTHON, "-m", "pip", "install", *_core_lines()])
WHISPER_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3.bin"

# runs inside .venv: version of every package in requirements.txt + whether it satisfies its constraint
_CHECK_PACKAGES = r"""
import json, re, sys, importlib.metadata as md
try:
    from packaging.requirements import Requirement
except ImportError:
    try:
        from pip._vendor.packaging.requirements import Requirement
    except ImportError:
        Requirement = None
out = {}
for line in open(sys.argv[1], encoding="utf-8"):
    line = line.split(" #")[0].strip()
    if not line or line.startswith("#"):
        continue
    r = Requirement(line) if Requirement else None
    name = r.name if r else re.split(r"[<>=!~ @\[;]", line)[0]
    try:
        v = md.version(name)
    except md.PackageNotFoundError:
        out[name] = None
        continue
    ok = True
    if r is not None and not r.url:
        ok = r.specifier.contains(v, prereleases=True)
    out[name] = [v, ok]
print(json.dumps(out))
"""


def item(group, name, ok, hint="", steps=()):
    return {"group": group, "name": name, "ok": bool(ok), "hint": hint, "steps": [s for s in steps if s and s[1]]}


def system_package(name, mac=None, winget=None, choco=None):
    """One install step of a system package for this machine's installer + a hint string for both systems."""
    cmds, hint = M.package_commands(mac, winget, choco)
    return hint, [(name, cmds.get(INSTALLER) if INSTALLER else None)]


def torch_hub():
    h = os.environ.get("TORCH_HOME") or os.path.join(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache", "torch")
    return Path(h) / "hub"


def download_whisper():
    d = Path.home() / ".cache" / "hyperframes" / "whisper" / "models"
    d.mkdir(parents=True, exist_ok=True)
    part, target = d / "ggml-large-v3.bin.part", d / "ggml-large-v3.bin"
    with urllib.request.urlopen(WHISPER_URL, timeout=60) as r, open(part, "wb") as f:
        expected = int(r.headers.get("Content-Length") or 0)
        shutil.copyfileobj(r, f, 1 << 20)
    if expected and part.stat().st_size != expected:  # cut off midway: never let a truncated file pass the next check
        raise OSError(f"incomplete download: {part.stat().st_size}/{expected} bytes, kept {part.name} — run again")
    part.replace(target)
    return 0


CREMI_MIN = (0, 8, 0)  # 0.8.0: `cremi models`, `cremi whoami`; `cremi login` signs in through the browser (since 0.7)
CREMI_OLD_LOGGED_IN = (0, 6, 0)  # a 0.6.x machine with a saved login still works; only remind to upgrade
CREMI_PACKAGE = "@cremi_ai/cli@0.8"  # = 0.8.x; no "^": cmd.exe on Windows may swallow the ^ character
CREMI_OFFICIAL_INSTALL = "curl -fsSL https://cremi.ai/install.sh | sh"  # official install path (cremi.ai/llms.txt)


def _install_cremi_official():
    """Mac/Linux: run the official install.sh, pinned to 0.8.x with CREMI_CLI_PKG. stdout is a PIPE => `[ -t 1 ]` is
    false => the script STOPS after installing the CLI: no automatic `cremi login`, no `cremi mcp install` /
    `cremi skill install` (they write to ~/.claude, ~/.codex, ~/.cursor — against the repo rules). Fails => fall back
    to `npm install -g`."""
    env = dict(os.environ, CREMI_CLI_PKG=CREMI_PACKAGE)
    env.pop("CREMI_API_KEY", None)
    try:  # download, then run (= `curl | sh`, but a curl failure is not swallowed by sh's exit code)
        rc, sh = M.run(["curl", "-fsSL", CREMI_OFFICIAL_INSTALL.split()[2]], timeout=60, stdout_only=True)
        out = "" if rc == 0 else f"curl exit {rc}\n"
        if rc == 0:  # own process group: on timeout kill the child npm too, never hang on the pipe
            p = subprocess.Popen(["sh", "-s"], stdin=subprocess.PIPE, env=env, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                 start_new_session=True)
            try:
                out, _ = p.communicate(sh, timeout=600)
                rc = p.returncode
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.communicate()
                rc, out = 1, "install.sh took over 600 s — stopped\n"
    except OSError as e:
        rc, out = 1, f"{type(e).__name__}: {e}\n"
    for line in out.splitlines():
        if "<token" not in line and "--api-key" not in line:  # the copy-a-token hint of older CLIs: drop it
            print(f"     | {line}")
    own_bin = os.path.expanduser("~/.cremi/bin")  # install.sh installs here when the npm prefix is not writable
    if os.path.isfile(os.path.join(own_bin, "cremi")):  # put it BEFORE an older cremi (brew, /usr/local) in PATH
        os.environ["PATH"] = own_bin + os.pathsep + os.environ.get("PATH", "")
    ver = cremi_version(M.run(cremi_argv() + ["--version"])[1]) if shutil.which("cremi") else None
    if rc == 0 and ver is not None and ver >= CREMI_MIN:
        return 0
    print(f"     -> install.sh did not finish (exit {rc}) — falling back to: npm install -g {CREMI_PACKAGE}")
    return subprocess.run([shutil.which("npm") or "npm", "install", "-g", CREMI_PACKAGE]).returncode


_install_cremi_official.command = (CREMI_OFFICIAL_INSTALL
                                   + f"   (CREMI_CLI_PKG={CREMI_PACKAGE}; fails => npm install -g {CREMI_PACKAGE})")
NPM_CREMI = ("cremi CLI 0.8 (browser login, model list)",
             ["npm", "install", "-g", CREMI_PACKAGE] if M.WIN else _install_cremi_official)


def cremi_version(text):
    """'cremi 0.8.0' -> (0, 8, 0); unreadable => None."""
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(x) for x in m.groups()) if m else None


def npm_has_pinned():
    """Does npm have a release of the pinned minor (CREMI_PACKAGE) yet (0 credits, reads the registry only). None = could not ask npm."""
    if not shutil.which("npm"):
        return None
    rc, s = M.run(["npm", "view", CREMI_PACKAGE, "version"], timeout=60)
    if rc == 0 and re.search(r"\b" + re.escape(CREMI_PACKAGE.rsplit("@", 1)[1]) + r"\.\d+", s):
        return True
    return False if ("E404" in s or "No match found" in s) else None


def env_without_key():
    """Environment without CREMI_API_KEY: checks the SAVED login (that variable overrides the `cremi login` config)."""
    return {k: v for k, v in os.environ.items() if k != "CREMI_API_KEY"}


def is_logged_in(env=None):
    _, d = M.run(cremi_argv() + ["doctor"], timeout=90, env=env)
    return re.search(r"Connected\s*:\s*yes", d) is not None


def check_cremi():
    out, cr = [], shutil.which("cremi")
    node_hint, node_steps = system_package("node + npm", "node", "OpenJS.NodeJS.LTS", "nodejs-lts")
    hint = (f"Mac: {CREMI_OFFICIAL_INSTALL} (fallback: npm install -g {CREMI_PACKAGE}) · "
            f"Windows: npm install -g {CREMI_PACKAGE}")
    if not cr:
        if shutil.which("npm"):
            return [item(REQUIRED, "cremi CLI not installed", False, hint, [NPM_CREMI])]
        return [item(REQUIRED, "node + npm (for the cremi CLI)", False, node_hint, node_steps),
                item(REQUIRED, "cremi CLI not installed", False, f"after node — {hint}", [NPM_CREMI])]
    _, v = M.run(cremi_argv() + ["--version"])
    ver = cremi_version(v)
    name = "cremi " + (".".join(map(str, ver)) if ver else "?")
    logged_in = is_logged_in(env_without_key())  # the SAVED login; CREMI_API_KEY gets its own warning below
    if ver is not None and ver >= CREMI_MIN:
        out.append(item(REQUIRED, name, True))
    elif logged_in and ver is not None and ver >= CREMI_OLD_LOGGED_IN:
        # logged in (token saved earlier): rendering works, no forced upgrade
        out.append(item(REQUIRED, f"{name} (logged in; upgrade to 0.8 when convenient: npm install -g {CREMI_PACKAGE})",
                        True))
    else:
        has_pin = npm_has_pinned()
        note = f" — npm does NOT have {CREMI_PACKAGE} yet (not published), wait and run again" if has_pin is False else ""
        out.append(item(REQUIRED, f"{name} < 0.8 (needs the browser login and `cremi models`){note}", False, hint, [NPM_CREMI]))
        return out
    out.append(item(REQUIRED, "cremi logged in and connected" if logged_in else
                    "cremi not logged in — run: python3 scripts/doctor.py --login (opens the browser, click Allow)",
                    logged_in))
    if os.environ.get("CREMI_API_KEY"):
        out.append(item(OPTIONAL, "CREMI_API_KEY is set: it overrides the saved `cremi login` login "
                        "(an expired old key => cremi errors even though you are logged in)", False,
                        "remove that variable from your shell / config to use the browser login"))
    return out


def check_python():
    out = []
    v = sys.version_info
    out.append(item(REQUIRED, f"python {v.major}.{v.minor} running doctor" + ("" if v >= (3, 10) else " < 3.10"),
                    v >= (3, 10), *system_package("python >= 3.10", "python@3.12", "9NQ7512CXL7T")))
    # SKILL.md calls `python3 -I …`: that command must work and read/write UTF-8 (non-ASCII text in json, md, stdout)
    rc, s = M.run(["python3", "-I", "-c", "import sys,locale;print(sys.version_info[0],sys.version_info[1],"
                   "sys.flags.utf8_mode,locale.getpreferredencoding(False))"], timeout=30)
    p = s.split()
    ok3 = rc == 0 and len(p) >= 4 and p[0].isdigit() and (int(p[0]), int(p[1])) >= (3, 10)
    out.append(item(REQUIRED, "python3 command (skills call `python3 -I …`)" + ("" if ok3 else " does not run"), ok3,
                    "Mac: brew install python@3.12 · Windows: winget install -e --id 9NQ7512CXL7T (Python install "
                    "manager, provides python3) then `py install 3.12`; turn off the Microsoft Store python3 alias if "
                    "it opens the Store"))
    if ok3 and M.WIN:
        utf = p[2] == "1" or p[3].lower().replace("-", "") in ("utf8", "cp65001")
        out.append(item(REQUIRED, "python3 reads/writes UTF-8" + ("" if utf else f" (currently {p[3]})"), utf,
                        "Windows: Settings -> Time & language -> Language & region -> Administrative language settings "
                        "-> Change system locale -> tick «Beta: Use Unicode UTF-8» -> restart; or use Python >= 3.15"))
    # .venv is never built with whatever python3 is: the song-analysis stack installs on 3.10–3.13 only (_venv_python)
    base = VP.find_base()
    fetch = [] if base else [s for s in [VP.fetch_step(INSTALLER)] if s]
    ok_range = f"{VP.describe(VP.VENV_OK[-1])}–{VP.describe(VP.VENV_OK[0])}"
    if not M.VENV_PY.exists():
        out.append(item(REQUIRED, ".venv missing" + ("" if base else f" (and no Python {ok_range} on this machine)"),
                        False, f"doctor builds it with Python {ok_range}"
                        + (f" ({base})" if base else f" after installing Python {VP.FETCH}")
                        + ", then pip install -r requirements.txt",
                        fetch + [VP.create_step(M.VENV), PIP_CORE]))
        out.append(item(STEP1, ".venv lacks the song-analysis packages (torch, torchaudio, beat_this)", False,
                        "pip install -r requirements.txt", [PIP_ALL]))
        return out, None
    rc, s = M.run([VENV_PYTHON, "-I", "-c", _CHECK_PACKAGES, REQUIREMENTS], timeout=120)
    try:
        packages = json.loads(s.strip().splitlines()[-1])
    except (ValueError, IndexError):
        out.append(item(REQUIRED, ".venv broken (python inside .venv does not run)", False,
                        "delete the .venv folder and run doctor again", fetch + [VP.create_step(M.VENV, replace=True)]))
        return out, None
    venv_v = VP.version_of(VENV_PYTHON)
    if venv_v not in VP.VENV_OK and any(not x or not x[1] for x in packages.values()):
        # built with an unsupported Python (e.g. python3 = 3.15): pip cannot fill it, so rebuild instead of retrying
        out.append(item(REQUIRED, f".venv was built with Python {VP.describe(venv_v)}: its packages install on "
                        f"{ok_range} only", False, f"doctor rebuilds .venv with Python {ok_range}",
                        fetch + [VP.create_step(M.VENV, replace=True), PIP_CORE]))
        out.append(item(STEP1, ".venv lacks the song-analysis packages (rebuilt above)", False,
                        "pip install -r requirements.txt", [PIP_ALL]))
        return out, None
    return out, packages


def check_packages(packages):
    out = []
    groups = {REQUIRED: [], STEP1: []}
    for name, v in packages.items():
        groups[STEP1 if name.lower() in STEP1_PACKAGES else REQUIRED].append((name, v))
    for g, found in groups.items():
        if not found:
            continue
        missing = [f"{n}" + (f" {v[0]} outside its constraint" if v else "") for n, v in found if not v or not v[1]]
        label = {REQUIRED: "core packages", STEP1: "song-analysis packages"}[g]
        if missing:
            out.append(item(g, f".venv lacks {label}: {', '.join(missing)}", False, "pip install -r requirements.txt",
                            [PIP_CORE if g == REQUIRED else PIP_ALL]))
        else:
            out.append(item(g, f".venv {label}: " + " ".join(f"{n} {v[0]}" for n, v in found), True))
    return out
