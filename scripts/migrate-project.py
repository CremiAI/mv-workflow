"""Upgrade MV project folders made before 0.15.0 to the English file names and JSON keys. $0, local files only.

  python3 -I scripts/migrate-project.py mv/<slug> [mv/<slug2> ...]
  python3 -I scripts/migrate-project.py --all          # every folder under mv/

Safe to run more than once. Scripts that read a project (project.py, cremi-spend.py, cremi-submit.py) also run it
automatically, so most users never call it by hand.
"""
import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _project_migration import migrate  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("projects", nargs="*", help="project folders (mv/<slug>)")
    ap.add_argument("--all", action="store_true", help="every folder under mv/")
    o = ap.parse_args()
    dirs = sorted(glob.glob(os.path.join(ROOT, "mv", "*", ""))) if o.all else o.projects
    if not dirs:
        ap.error("give at least one project folder, or --all")
    bad = 0
    for d in dirs:
        if not os.path.isdir(d):
            print(f"{d}: not a folder", file=sys.stderr)
            bad += 1
            continue
        changes = migrate(d)
        print(f"{d}: " + ("; ".join(changes) if changes else "already up to date"))
    sys.exit(2 if bad else 0)


if __name__ == "__main__":
    main()
