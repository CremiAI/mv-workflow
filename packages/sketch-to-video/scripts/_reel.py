"""Common helpers of the sketch-to-video package: read/write project files, log the source (branch, version) per step."""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402,F401 — puts packages/_shared and scripts/ on sys.path

try:
    import _workflow_source as workflow_source  # noqa: E402
except ImportError:
    workflow_source = None

PACKAGE = "sketch-to-video"


def read(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        if default is not None:
            return default
        raise


def write(p, obj):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def package_version():
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "VERSION")) as f:
            return f.read().strip()
    except OSError:
        return None


def source():
    """Workflow source block (branch, repo VERSION, commit, dirty) + the package version."""
    info = workflow_source.source_info() if workflow_source else {"branch": None, "version": None, "commit": None, "dirty": None}
    return {**info, "package": PACKAGE, "package_version": package_version()}


def log_step(project, step, extra=None):
    """Append a workflow_log entry to project.json (if there is one). A write error only warns."""
    p = os.path.join(project, "project.json")
    if not os.path.exists(p):
        return
    try:
        d = read(p)
        info = source()
        entry = workflow_source.log_entry(f"{PACKAGE} {step}", info) if workflow_source else {"step": f"{PACKAGE} {step}", **info}
        d.setdefault("workflow_log", []).append({**entry, **(extra or {})})
        write(p, d)
    except (OSError, ValueError) as e:
        print(f"  ! could not write the source to project.json: {e}", file=sys.stderr)


def source_string():
    """`comment` metadata string for the mp4 file (read it back with project.py source)."""
    return workflow_source.source_string(workflow_source.source_info()) if workflow_source else None


def find_audio(project):
    for pat in ("audio/*.wav", "audio/*.mp3", "audio/*.m4a", "song.wav", "song.mp3", "*.wav", "*.mp3"):
        hit = sorted(glob.glob(os.path.join(project, pat)))
        if hit:
            return os.path.relpath(hit[0], project).replace(os.sep, "/")
    sys.exit("no music file in the project (audio/*.wav|mp3) — project.py create --song <file>")
