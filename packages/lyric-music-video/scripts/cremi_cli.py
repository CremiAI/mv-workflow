"""Find and call the cremi CLI, and read a paid submit's answer so a timed-out submit is never sent twice. Stdlib only.

Used by make_clips.py, make_keyframes.py and doctor.py. The rule (from a real double-charge risk, test 2026-12-08):
a submit that got no clear answer may still have been charged, and Cremi keeps rendering it. So only two answers allow
another try: "Too many generations" (the server refused before charging) and "Could not connect" (the CLI never
reached the server, exit code 3). Everything else that is not a task id / URL / server error is UNKNOWN: stop, compare
the balance, tell the user. Cremi saves every finished generation in the user's Cremi Assets.
"""
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

OK, RETRY, REJECTED, UNKNOWN = "ok", "retry", "rejected", "unknown"
TASK_RE = re.compile(r"Task ID:\s*([A-Za-z0-9-]{8,})")
CHARGED_RE = re.compile(r"Credits charged:\s*(\d+)")
MEDIA_RE = {"video": re.compile(r"https://\S+?\.(?:mp4|mov|webm)\b"),
            "image": re.compile(r"https://\S+?\.(?:png|jpe?g|webp)\b")}


def find():
    """argv that starts the cremi CLI, or None. PATH first (npm / install.sh), then ~/.cremi/bin/cremi.
    Windows: npm installs cremi.cmd, and cmd.exe mangles quotes in a JSON prompt, so node + the package's JS is used."""
    exe = shutil.which("cremi")
    if not exe:
        home = os.path.join(os.path.expanduser("~"), ".cremi", "bin")
        exe = next((p for p in (os.path.join(home, "cremi"), os.path.join(home, "cremi.cmd")) if os.path.isfile(p)), None)
    if not exe:
        return None
    if os.name == "nt" and exe.lower().endswith((".cmd", ".bat", ".ps1")):
        pkg = Path(exe).parent / "node_modules" / "@cremi_ai" / "cli"
        try:
            b = json.loads((pkg / "package.json").read_text(encoding="utf-8"))["bin"]
            js = pkg / (b["cremi"] if isinstance(b, dict) else b)
            node = shutil.which("node") or str(Path(exe).parent / "node.exe")
            if js.is_file() and Path(node).is_file():
                return [node, str(js)]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return [exe]


def _env():
    extra = [os.path.join(os.path.expanduser("~"), ".cremi", d) for d in (os.path.join("node", "bin"), "bin")]
    path = os.pathsep.join([d for d in extra if os.path.isdir(d)] + [os.environ.get("PATH", "")])
    return dict(os.environ, PATH=path)


def call(args, timeout=360):
    """Run `cremi --json --quiet <args>`. -> {"exit", "json" (dict or None), "text", "stderr", "timed_out"}."""
    exe = find()
    if not exe:
        return {"exit": 127, "json": None, "text": "", "stderr": "cremi CLI not found", "timed_out": False}
    try:
        r = subprocess.run(exe + ["--json", "--quiet", *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=_env(), timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"exit": None, "json": None, "text": "", "stderr": f"no answer within {timeout} s", "timed_out": True}
    try:
        j = json.loads(r.stdout) if r.stdout.strip() else None
    except ValueError:
        j = None
    text = "\n".join((j or {}).get("texts") or []) if isinstance(j, dict) else r.stdout
    return {"exit": r.returncode, "json": j if isinstance(j, dict) else None, "text": text,
            "stderr": r.stderr.strip(), "timed_out": False}


def run_tool(tool, params, timeout=330):
    """`cremi run <tool> --args <json>`; the CLI's own wait is kept 30 s under ours so it answers first."""
    return call(["run", tool, "--args", json.dumps(params), "--timeout", str(max(30, int(timeout) - 30))], timeout)


def balance():
    """Credits balance of the signed-in account (get_account: read-only, free), or None."""
    r = run_tool("get_account", {}, 90)
    for t in ((r["json"] or {}).get("texts") or []):
        try:
            b = json.loads(t).get("credits_balance")
            return float(b) if b is not None else None
        except (ValueError, AttributeError):
            continue
    return None


def classify(r, kind="video"):
    """(OK|RETRY|REJECTED|UNKNOWN, info) for the answer to a paid submit. info: task, url, charged, why."""
    info = {"task": None, "url": None, "charged": None, "why": ""}
    if r["timed_out"]:
        return UNKNOWN, dict(info, why=r["stderr"])
    j, text = r["json"], r["text"]
    if j is not None:
        if j.get("ok"):
            m, u, c = TASK_RE.search(text), MEDIA_RE[kind].search(text), CHARGED_RE.search(text)
            info.update(task=m.group(1) if m else None, url=u.group(0) if u else None,
                        charged=int(c.group(1)) if c else None)
            if info["task"] or info["url"]:
                return OK, info
            if "quote" in text.lower():
                return REJECTED, dict(info, why="got a price quote instead of a render: " + text[:160])
            return UNKNOWN, dict(info, why="answer had no task id: " + text[:160])
        err = str(j.get("error") or text)
        if "Too many generations" in err:
            return RETRY, dict(info, why=err[:160])
        return REJECTED, dict(info, why=err[:300])
    if r["exit"] == 3 or "Could not connect to" in r["stderr"]:
        return RETRY, dict(info, why=r["stderr"][:160])      # the CLI never reached the tool: nothing was sent
    if r["exit"] in (2, 127):
        return REJECTED, dict(info, why=r["stderr"][:300] + (" (run: cremi login)" if r["exit"] == 2 else ""))
    return UNKNOWN, dict(info, why=(r["stderr"] or r["text"] or f"exit {r['exit']}")[:300])


def after_unknown(before, cost, wait=20):
    """Balance check after an UNKNOWN submit -> (after, taken, verdict). verdict: charged | not_charged | unknown."""
    time.sleep(wait)
    after = balance()
    if before is None or after is None:
        return after, None, "unknown"
    taken = round(before - after, 2)
    return after, taken, ("charged" if taken >= 0.8 * cost else "not_charged" if taken <= 0 else "unknown")
