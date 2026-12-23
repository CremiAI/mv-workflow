"""Find the workflow repo root, load the shared modules, and point to where the package keeps its files — whether the
package runs from `packages/dance-to-video/` or has been enabled into `.claude/skills/dance-to-video` (symlink, Windows
junction, or a copy).

Locations (all inside the repo — nothing is written to `~/.claude` or global config):
  packages/dance-to-video/library/  choreography library metadata (library.jsonl) + depth previews — IN GIT (small, shared)
  mv/_dance-library/        the library's depth/pose videos + temporary original videos (deleted once depth exists) — gitignored
  .packages-venv/dance-to-video  (gitignored) the package's own venv (torch, mediapipe, librosa) — created by setup-env.py
  .packages-cache/dance-to-video (gitignored) Video Depth Anything code (pinned commit) + weights + pose model
"""
import os
import sys

PACKAGE_NAME = "dance-to-video"


def _find_root():
    here = os.path.abspath(__file__)
    for start in (os.path.realpath(here), here):
        d = os.path.dirname(start)
        for _ in range(6):
            if os.path.isdir(os.path.join(d, "packages", "_shared")) and \
                    os.path.exists(os.path.join(d, "scripts", "_workflow_source.py")):
                return d
            d = os.path.dirname(d)
    sys.exit("cannot find the cremi-mv-workflow repo root (needs packages/_shared and scripts/) — run the package from "
             "inside the repo")


ROOT = _find_root()
for p in (os.path.join(ROOT, "packages", "_shared"), os.path.join(ROOT, "scripts")):
    if p not in sys.path:
        sys.path.append(p)

SKILLS = os.path.join(ROOT, ".claude", "skills")
SONG_SCRIPTS = os.path.join(SKILLS, "mv-song-analysis", "scripts")
YUNET = os.path.join(SKILLS, "mv-edit", "models", "face_detection_yunet_2023mar.onnx")

LIBRARY_META = os.path.join(ROOT, "packages", PACKAGE_NAME, "library")
LIBRARY_FILES = os.environ.get("DANCE_LIBRARY_FILES") or os.path.join(ROOT, "mv", "_dance-library")


def library(override=None):
    """(meta_dir, files_dir). `--library DIR` (testing / demo) ⇒ meta = DIR, files = DIR/files."""
    if override:
        meta, files = override, os.path.join(override, "files")
        _move_once(os.path.join(override, "tep"), files)
    else:
        if not os.environ.get("DANCE_LIBRARY_FILES"):
            _move_once(_OLD_LIBRARY_FILES, LIBRARY_FILES)
        meta, files = LIBRARY_META, LIBRARY_FILES
    upgrade_library_files(files)
    return meta, files


# Pre-0.15 names of the local (gitignored) folders. Upgraded once, in place, with a one-line notice on stderr.
_OLD_LIBRARY_FILES = os.path.normpath(os.path.join(ROOT, "mv/_thu-vien-nhay"))
_OLD_LIBRARY_PARTS = (("goc", "originals"), ("tam", "tmp"))
_OLD_POINTS, _NEW_POINTS = ".pose.diem.json", ".pose.points.json"
_OLD_VENV = os.path.join(ROOT, ".goi-venv", PACKAGE_NAME)
_OLD_CACHE = os.path.join(ROOT, ".goi-cache", PACKAGE_NAME)


def _move_once(old, new):
    """Rename a pre-0.15 folder to its new name when only the old one exists. True when it moved."""
    if not os.path.isdir(old) or os.path.exists(new):
        return False
    try:
        os.makedirs(os.path.dirname(new), exist_ok=True)
        os.replace(old, new)
    except OSError as e:
        print(f"notice: {PACKAGE_NAME}: could not rename {old} -> {new} ({e})", file=sys.stderr)
        return False
    print(f"notice: {PACKAGE_NAME}: renamed pre-0.15 folder {os.path.relpath(old, ROOT)} -> "
          f"{os.path.relpath(new, ROOT)}", file=sys.stderr)
    return True


def upgrade_library_files(files_dir):
    """Pre-0.15 library files folder: originals/ and tmp/ sub-folders, <id>.pose.points.json with key `frames`."""
    if not os.path.isdir(files_dir):
        return
    for old, new in _OLD_LIBRARY_PARTS:
        _move_once(os.path.join(files_dir, old), os.path.join(files_dir, new))
    for name in os.listdir(files_dir):
        if not name.endswith(_OLD_POINTS):
            continue
        src = os.path.join(files_dir, name)
        dst = os.path.join(files_dir, name[:-len(_OLD_POINTS)] + _NEW_POINTS)
        if os.path.exists(dst):
            continue
        try:
            import json
            with open(src, encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and "khung" in data:
                data["frames"] = data.pop("khung")
            with open(dst + ".tmp", "w", encoding="utf-8") as f:
                json.dump(data, f, separators=(",", ":"))
            os.replace(dst + ".tmp", dst)
            os.remove(src)  # content now lives in dst (a rename with one key changed)
            print(f"notice: {PACKAGE_NAME}: upgraded pre-0.15 {name} -> {os.path.basename(dst)}", file=sys.stderr)
        except (OSError, ValueError) as e:
            print(f"notice: {PACKAGE_NAME}: could not upgrade {src} ({e})", file=sys.stderr)


VENV = os.path.join(ROOT, ".packages-venv", PACKAGE_NAME)
CACHE = os.path.join(ROOT, ".packages-cache", PACKAGE_NAME)
# reuse a venv / cache made before 0.15 (one rename, no reinstall); not while running from the old venv itself
if not os.path.realpath(sys.prefix).startswith(os.path.realpath(_OLD_VENV)):
    for _old, _new in ((_OLD_VENV, VENV), (_OLD_CACHE, CACHE)):
        if _move_once(_old, _new) and not os.listdir(os.path.dirname(_old)):
            os.rmdir(os.path.dirname(_old))  # the empty pre-0.15 parent (.goi-venv / .goi-cache)
VDA_CODE = os.path.join(CACHE, "Video-Depth-Anything")
HF_HOME = os.path.join(CACHE, "hf")
POSE_MODELS = os.path.join(CACHE, "models")


def venv_python():
    return os.path.join(VENV, "Scripts" if os.name == "nt" else "bin", "python.exe" if os.name == "nt" else "python")


def require_venv(module):
    """Import `module`, or exit (1) telling you to run with the package venv's python."""
    try:
        return __import__(module)
    except ImportError:
        sys.exit(f"missing '{module}'. Run with the package's python: {os.path.relpath(venv_python(), ROOT)} "
                 f"(not there yet ⇒ python3 -I packages/{PACKAGE_NAME}/scripts/setup-env.py)")


def upgrade_project(project):
    """A project made before 0.15.0 (Vietnamese file names / keys) is renamed to English once; silent otherwise."""
    try:
        import _project_migration  # scripts/ of the repo, put on sys.path above
    except ImportError:
        return
    _project_migration.migrate_if_needed(project)
