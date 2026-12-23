"""Find the workflow repo root and load the shared modules, whether the package runs from `packages/<package>/` or has
been enabled into `.claude/skills/<package>` (symlink, Windows junction, or copy). Root = the folder that has
`packages/_shared/` and `scripts/_workflow_source.py`.
"""
import os
import sys


def _find_root():
    here = os.path.abspath(__file__)
    for start in (os.path.realpath(here), here):
        d = os.path.dirname(start)
        for _ in range(6):
            if os.path.isdir(os.path.join(d, "packages", "_shared")) and \
                    os.path.exists(os.path.join(d, "scripts", "_workflow_source.py")):
                return d
            d = os.path.dirname(d)
    sys.exit("cremi-mv-workflow repo root not found (needs packages/_shared and scripts/) — run the package from inside the repo")


ROOT = _find_root()
for p in (os.path.join(ROOT, "packages", "_shared"), os.path.join(ROOT, "scripts")):
    if p not in sys.path:
        sys.path.append(p)

SKILLS = os.path.join(ROOT, ".claude", "skills")
CREMI_SPEND = os.path.join(SKILLS, "mv-make", "scripts", "cremi-spend.py")
ASSEMBLE_MV = os.path.join(SKILLS, "mv-edit", "scripts", "assemble-mv.py")
CREMI_SUBMIT = os.path.join(SKILLS, "mv-render-cremi", "scripts", "cremi-submit.py")
VIDEO_MODELS = os.path.join(SKILLS, "mv-video-prompt", "references", "video-models.json")


def upgrade_project(project):
    """A project made before 0.15.0 (Vietnamese file names / keys) is renamed to English once; silent otherwise."""
    try:
        import _project_migration  # scripts/ of the repo, put on sys.path above
    except ImportError:
        return
    _project_migration.migrate_if_needed(project)
