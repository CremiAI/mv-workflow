"""Deprecated aliases for the pre-0.15 Vietnamese command names (subcommands, flags, script files).

Release 0.15.0 renamed every command to English. Old names keep working for now: each one is rewritten to its new
name and prints a single notice line on stderr. Standard library only, so any script can import it.

    from _legacy_names import translate_argv
    argv = translate_argv(sys.argv[1:], "project.py", subcommands={"tao": "create"}, flags={"--ghi-chu": "--note"})
    args = parser.parse_args(argv)
"""
import os
import runpy
import sys

NOTICE = "notice: {prog}: '{old}' is deprecated, use '{new}' (old names will be removed in a future release)"


def _notice(prog, old, new, stream):
    print(NOTICE.format(prog=prog, old=old, new=new), file=stream or sys.stderr)


def translate_argv(argv, prog, subcommands=None, flags=None, stream=None):
    """Return a copy of argv with legacy tokens replaced by their English names.

    subcommands: {old: new}, matched only on the first positional token (the subcommand slot).
    flags: {"--old": "--new"}, matched anywhere, including the "--old=value" form.
    Prints one notice per replaced token.
    """
    subcommands, flags = subcommands or {}, flags or {}
    out, seen_positional = [], False
    for tok in argv:
        new = tok
        if tok.startswith("--"):
            name, eq, value = tok.partition("=")
            if name in flags:
                new = flags[name] + eq + value
                _notice(prog, name, flags[name], stream)
        elif not seen_positional and not tok.startswith("-"):
            seen_positional = True
            if tok in subcommands:
                new = subcommands[tok]
                _notice(prog, tok, new, stream)
        out.append(new)
    return out


def run_renamed(shim_file, new_name):
    """Body of an old-name shim script: print the notice, then run the renamed script in place."""
    here = os.path.dirname(os.path.abspath(shim_file))
    new = os.path.join(here, new_name)
    _notice(os.path.basename(shim_file), os.path.basename(shim_file), new_name, None)
    sys.argv[0] = new
    runpy.run_path(new, run_name="__main__")
