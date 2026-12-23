"""Run every script of the skill inside the Python env that setup.py makes (stdlib only, any Python 3).

Each script calls ensure() before importing numpy / Pillow / faster-whisper / torch. When the env exists and this
process is not already in it, the script is started again with the env's Python and the same arguments, so commands
stay `python3 scripts/<name>.py ...` whichever python3 the computer has (3.15 from Homebrew included).

Env location: ~/.lyric-music-video/env (Windows: %USERPROFILE%\\.lyric-music-video\\env); LYRIC_MV_ENV overrides it.
"""
import importlib.util
import os
import subprocess
import sys

MARK = "LYRIC_MV_IN_ENV"          # set on the re-run so a broken env can never loop


def env_dir():
    return os.path.abspath(os.path.expanduser(
        os.environ.get("LYRIC_MV_ENV") or os.path.join("~", ".lyric-music-video", "env")))


def env_python(d=None):
    d = d or env_dir()
    return os.path.join(d, "Scripts", "python.exe") if os.name == "nt" else os.path.join(d, "bin", "python")


def inside():
    return os.path.normcase(os.path.realpath(sys.prefix)) == os.path.normcase(os.path.realpath(env_dir()))


def missing(names):
    out = []
    for n in names:
        try:
            if importlib.util.find_spec(n) is None:
                out.append(n)
        except (ImportError, ValueError):
            out.append(n)
    return out


def ensure(need=()):
    """Re-run the calling script inside the env when possible; else stop with a clear message if `need` is missing."""
    if not inside() and not os.environ.get(MARK) and os.path.exists(env_python()):
        argv = [env_python(), os.path.abspath(sys.argv[0])] + sys.argv[1:]
        env = dict(os.environ, **{MARK: "1"})
        sys.stdout.flush(); sys.stderr.flush()
        if os.name == "nt":                       # no real exec on Windows: run it and pass the exit code on
            sys.exit(subprocess.call(argv, env=env))
        os.execve(argv[0], argv, env)
    gone = missing(need)
    if gone:
        here = os.path.dirname(os.path.abspath(__file__))
        sys.exit(f"Missing Python packages for this step: {', '.join(gone)}.\n"
                 f"Set the skill up once (about 5 minutes): python3 {os.path.join(here, 'setup.py')}\n"
                 f"(Windows: py {os.path.join(here, 'setup.py')})")
