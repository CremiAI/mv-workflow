#!/usr/bin/env python3
"""Ask ChatGPT (through the Codex CLI signed in on THIS machine) for creative text. Never images, never credits.

  python3 codex_bridge.py            # prints whether Codex is usable here, and why not

Used by creative.py for: the 3 concepts, the keyframe contact-sheet critique, lyric font/style ideas. Each person
uses the ChatGPT account signed in on their own computer (`codex login`). Not installed, not signed in, too old,
timed out or any error: ask() returns None and the caller falls back to Claude, silently.

Safety, enforced on every call (Claude keeps every Cremi call and all the editing):
  --ignore-user-config      no MCP servers from ~/.codex/config.toml, so a Cremi MCP set up there is never loaded
                            (Codex older than this flag: every configured MCP server is switched off by name; if
                            that list cannot be read, Codex is not used at all)
  features off              image generation, shell, plugins, apps, browser, computer use, sub-agents
  --sandbox read-only       even if it tried to run something, no writes and no network
  --ephemeral               nothing saved in the Codex history
Set LMV_NO_CODEX=1 to always use Claude.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

OFF = ("image_generation", "shell_tool", "unified_exec", "plugins", "apps", "browser_use", "computer_use",
       "multi_agent", "multi_agent_v2", "code_mode_host", "view_image", "tool_suggest", "skill_search", "goals",
       "web_search_request", "in_app_browser")
_STATE = {}


def _run(args, timeout=30, **kw):
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, **kw)


def status():
    """(usable, reason, base command list). Cached per process."""
    if "s" in _STATE:
        return _STATE["s"]
    exe = shutil.which("codex")
    if os.environ.get("LMV_NO_CODEX"):
        r = (False, "LMV_NO_CODEX is set", None)
    elif not exe:
        r = (False, "Codex CLI not installed", None)
    else:
        try:
            login = _run([exe, "login", "status"])
            help_ = _run([exe, "exec", "--help"]).stdout
            if login.returncode != 0:
                r = (False, "Codex is not signed in (run: codex login)", None)
            else:
                base = [exe, "exec", "--skip-git-repo-check", "--ephemeral", "--sandbox", "read-only", "--color", "never"]
                for f in OFF:
                    base += ["-c", f"features.{f}=false"]
                base += ["-c", 'web_search="disabled"']
                if "--ignore-user-config" in help_:
                    base.append("--ignore-user-config")
                else:
                    names = [m["name"] for m in json.loads(_run([exe, "mcp", "list", "--json"]).stdout or "[]")]
                    if any("." in n for n in names):
                        raise ValueError("MCP server name with a dot cannot be switched off")
                    for n in names:
                        base += ["-c", f"mcp_servers.{n}.enabled=false"]
                r = (True, (login.stdout or login.stderr).strip().splitlines()[0][:80], base)
        except Exception as e:                       # unreadable MCP list, timeouts, odd versions: do not use it
            r = (False, f"Codex check failed ({type(e).__name__})", None)
    _STATE["s"] = r
    return r


def ask(prompt, images=(), schema=None, timeout=300):
    """Final answer text from Codex, or None (caller then uses Claude). `schema`: JSON Schema dict for the answer."""
    ok, _, base = status()
    if not ok:
        return None
    with tempfile.TemporaryDirectory(prefix="lmv-codex-") as tmp:
        out = os.path.join(tmp, "answer.txt")
        cmd = base + ["-C", tmp, "-o", out]
        if schema:
            sp = os.path.join(tmp, "schema.json")
            with open(sp, "w", encoding="utf-8") as f:
                json.dump(schema, f)
            cmd += ["--output-schema", sp]
        for im in images:
            cmd += ["-i", os.path.abspath(im)]
        cmd.append("-")
        guard = ("You are a creative assistant. Answer with text only. Do not run commands, do not call tools, "
                 "do not generate images or videos.\n\n")
        try:
            r = subprocess.run(cmd, input=guard + prompt, capture_output=True, text=True, timeout=timeout, cwd=tmp)
            text = ""
            if os.path.exists(out):
                with open(out, encoding="utf-8") as f:
                    text = f.read().strip()
        except Exception:
            return None
        return text if r.returncode == 0 and text else None


def ask_json(prompt, schema, **kw):
    """Parsed JSON answer, or None."""
    text = ask(prompt, schema=schema, **kw)
    if not text:
        return None
    try:
        return json.loads(text[text.find("{"): text.rfind("}") + 1])
    except ValueError:
        return None


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _env  # noqa: E402  (v2.1: run inside the skill's env made by setup.py)
    _env.ensure()
    ok, why, _ = status()
    print(("Codex usable: " if ok else "Codex not used: ") + why)
    sys.exit(0 if ok else 2)
