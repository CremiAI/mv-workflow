"""argv to call the cremi CLI, working on both macOS and Windows. Shared by doctor.py, check-model-table.py and the
skill scripts.

Windows: npm installs `cremi.cmd` (not an .exe) => `subprocess.run(["cremi", …])` reports file not found, and going
through `cremi.cmd` makes cmd.exe misread `% ^ & " |` in the prompt. So on Windows call `node <package>/dist/index.js`
directly.
"""
import json
import os
import shutil
from pathlib import Path


def cremi_argv():
    """Return the argv list that goes before the subcommand, e.g. ['cremi'] or ['C:\\…\\node.exe', 'C:\\…\\index.js']."""
    exe = shutil.which("cremi")
    if os.name == "nt" and exe and exe.lower().endswith((".cmd", ".bat", ".ps1")):
        pkg = Path(exe).parent / "node_modules" / "@cremi_ai" / "cli"
        try:
            b = json.loads((pkg / "package.json").read_text(encoding="utf-8"))["bin"]
            js = pkg / (b["cremi"] if isinstance(b, dict) else b)
            node = shutil.which("node") or str(Path(exe).parent / "node.exe")
            if js.is_file() and Path(node).is_file():
                return [node, str(js)]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return [exe or "cremi"]


CMD_UNSAFE = set('"%&|^<>!')


def substitute_cremi(argv):
    """argv starting with 'cremi' => replace that first item with cremi_argv(); anything else is returned unchanged.
    On Windows, when the call still has to go through cremi.cmd (node + the package's JS not found), refuse arguments
    with characters cmd.exe misreads — the prompt would be cut/changed or a command injected — instead of running wrong."""
    if not (argv and os.path.basename(str(argv[0])) == "cremi"):
        return list(argv)
    out = cremi_argv() + list(argv[1:])
    if os.name == "nt" and out[0].lower().endswith((".cmd", ".bat")) and any(CMD_UNSAFE & set(str(a)) for a in out[1:]):
        raise SystemExit("cremi on Windows: node + @cremi_ai/cli/dist/index.js not found next to cremi.cmd, and the "
                         "arguments contain characters cmd.exe breaks. Reinstall: npm install -g @cremi_ai/cli@latest")
    return out
