"""Repo PreToolUse hook (Bash, PowerShell): block `cremi image|video` and `cremi run generate_image|generate_video` typed
directly. Paid commands must go through the money gate `.claude/skills/mv-make/scripts/cremi-spend.py` (or mv-render-cremi's
`cremi-submit.py`), which checks the cap in `mv/<slug>/project.json` before spending. The deprecated gate names
`chi-cremi.py` / `nop-cremi.py` (shims of the same scripts) are accepted too. Quotes (`--quote`, `quote_only=true`) and
`--help` pass, also when the prompt comes from a file (`cremi video "$(cat p.txt)" … --quote`). Exit 2 = Claude Code
blocks the command and reads the reason from stderr.

Only the program a sub-command actually runs is checked, after shell keywords (`do`, `then`, `{`, `(`…), `VAR=x` and
wrappers (`time`, `nohup`, `sudo`, `xargs`, `timeout`…); `bash -c "…"` is checked recursively. A gate script running
`cremi …` after its `--` is a python program, so it passes; `echo cremi image` passes too.
"""
import json
import re
import shlex
import sys

GATES = ("cremi-spend.py", "cremi-submit.py", "chi-cremi.py", "nop-cremi.py")  # documentation: they run python, not cremi
KEYWORDS = {"do", "then", "else", "elif", "if", "while", "until", "!", "{", "(", "}", ")"}
WRAPPERS = {"env", "command", "exec", "npx", "time", "nohup", "sudo", "nice", "xargs", "timeout", "stdbuf", "builtin"}
WRAPPER_OPTS_WITH_VALUE = {"-u", "-g", "-n", "-I", "-P", "-L", "-d", "-k", "-s", "-E"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "pwsh", "powershell"}
PAID_SUBCOMMANDS = {"image", "video"}
PAID_TOOLS = {"generate_image", "generate_video"}


SUBST = re.compile(r"\$\(([^()`]*)\)|`([^`]*)`")  # innermost $(…) / `…`


def lift_substitutions(cmd):
    """Replace each $(…) and `…` with a plain word and return (outer command, [inner commands]). The outer command keeps
    its own flags together — `cremi video "$(cat p.txt)" … --quote` is ONE command with --quote (it was split at `$(`
    and blocked before 2026-12-22) — and every inner command is still checked on its own."""
    inner = []
    while True:
        m = SUBST.search(cmd)
        if not m:
            return cmd, inner
        inner.append(m.group(1) if m.group(1) is not None else m.group(2))
        cmd = cmd[:m.start()] + "SUBSTITUTED" + cmd[m.end():]


def split_commands(cmd):
    """Split a shell string into sub-commands on ; && || | and newlines (enough to inspect, not a full parser).
    Command substitutions come out as separate sub-commands; their place in the outer command holds a plain word."""
    cmd, inner = lift_substitutions(cmd)
    for i in inner:
        yield from split_commands(i)
    for part in re.split(r"(?:\|\||&&|[;|\n&]|\$\(|`)", cmd):  # $( and ` left here are unbalanced: split anyway
        try:
            yield shlex.split(part.replace("\\", "/"), posix=True)  # Windows path C:\…\cremi.cmd: shlex eats '\\'
        except ValueError:
            yield part.split()


def is_cremi(t):
    """cremi, …/cremi, and the Windows shims cremi.cmd, cremi.ps1, cremi.exe (typed in Git Bash or PowerShell)."""
    if t == "@cremi_ai/cli":
        return True
    t = t.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return re.sub(r"\.(cmd|ps1|exe|bat)$", "", t) == "cremi"


def program(tok):
    """Drop what runs before the real program: shell keywords, ( and {, VAR=value, wrappers and their options."""
    tok = list(tok)
    while tok:
        t = tok[0]
        if t in KEYWORDS:
            tok = tok[1:]
        elif t[:1] in "({" and len(t) > 1:
            tok[0] = t[1:]
        elif re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t):
            tok = tok[1:]
        elif t.replace("\\", "/").rsplit("/", 1)[-1] in WRAPPERS:
            tok = tok[1:]
            while tok and tok[0].startswith("-"):
                tok = tok[2:] if tok[0] in WRAPPER_OPTS_WITH_VALUE else tok[1:]
            if t == "timeout" and tok and re.match(r"^\d", tok[0]):
                tok = tok[1:]
        else:
            break
    return tok


def costs_credit(tok):
    tok = program(tok)
    if not tok:
        return False
    name = tok[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if name in SHELLS and "-c" in tok[1:]:  # bash -c "cremi image …"
        i = tok.index("-c", 1)
        return i + 1 < len(tok) and any(costs_credit(t) for t in split_commands(tok[i + 1]))
    if not is_cremi(tok[0]):
        return False
    rest = [t.rstrip(")}") for t in tok[1:]]
    if any(t in ("--quote", "-h", "--help") or t.startswith("quote_only=true") for t in rest):
        return False
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        i += 2 if rest[i] in ("--api-key", "--server", "--site") else 1
    if i >= len(rest):
        return False
    sub = rest[i]
    if sub in PAID_SUBCOMMANDS:
        return True
    return sub == "run" and any(t in PAID_TOOLS for t in rest[i + 1:])


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    cmd = (data.get("tool_input") or {}).get("command") or ""
    if not cmd:
        return 0
    if any(costs_credit(t) for t in split_commands(cmd)):
        print("Blocked: a paid cremi command was run directly. Go through the money gate (it checks the project.json "
              "cap before spending):\n"
              "  cd mv/<slug> && python3 -I ../../.claude/skills/mv-make/scripts/cremi-spend.py . -- cremi image|video …\n"
              "Video batches: .claude/skills/mv-render-cremi/scripts/cremi-submit.py. No cap yet ⇒ ask the user ONCE, "
              "record it with `project.py cap`.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
