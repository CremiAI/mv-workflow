"""Step 0 of the package — "what do you have?": scans the project (music, choreography, character, stages ③④), picks
the use case + extra branches, prints the next steps with commands. Your answers override the file scan (e.g. the music
is still on another machine: --has-music no). $0.

  python3 -I $S/status.py mv/<slug> [--has-music yes|no] [--has-choreo yes|no] [--has-character yes|no] [--json]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _use_case as U  # noqa: E402
import _paths  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project")
    for x in ("music", "choreo", "character"):
        parser.add_argument(f"--has-{x}", choices=["yes", "no"])
    parser.add_argument("--json", action="store_true")
    o = parser.parse_args(argv)
    _paths.upgrade_project(o.project)
    state = U.detect(o.project)
    have = {"music": state["music"], "choreo": bool(state["choreo"]), "character": state["character"]}
    for k in have:
        v = getattr(o, f"has_{k}")
        if v:
            have[k] = v == "yes"
    use_case_no, missing = U.use_case(have["music"], have["choreo"], have["character"])
    state.update({"music": have["music"], "character": have["character"],
               "choreo": state["choreo"] or ("user" if have["choreo"] else None)})
    todo = U.next_steps(state, os.path.basename(os.path.normpath(o.project)))
    if o.json:
        print(json.dumps({"use_case": use_case_no, "branches": missing, "state": state, "todo": todo}, ensure_ascii=False))
        return 0
    print(f"Have: music {'✓' if have['music'] else '✗'} · choreography "
          f"{'✓ ' + str(state['choreo']) if have['choreo'] else '✗'} · "
          f"character {'✓' if have['character'] else '✗'}  ⇒ use case {use_case_no}"
          + (" (all three)" if use_case_no == 1 else ""))
    for n in missing:
        print(f"  branch {n}: {U.BRANCHES[n]}")
    print("Next steps:")
    for v in todo:
        print("  -", v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
