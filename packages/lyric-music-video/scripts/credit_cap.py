#!/usr/bin/env python3
"""Credit cap for one lyric-video project. $0, local, standard library only.

  python3 credit_cap.py <project_dir>                          # cap, spent, left
  python3 credit_cap.py <project_dir> set 600 --note "..."     # record the cap the user agreed to (ask ONCE)
  python3 credit_cap.py <project_dir> check 36                 # exit 0 when 36 more credits fit under the cap

The cap is `credit_cap` in <project_dir>/project.json (changes kept in `cap_history`). Spent = the `credits` of every
line in credits.jsonl (make_keyframes.py, make_clips.py, library.py spend) plus the `credit` of every line in
spend-log.jsonl (images made by hand through the cremi-mv-workflow money gate `cremi-spend.py`). make_keyframes.py and
make_clips.py call check() before every paid submit. Exit codes match the cremi-mv-workflow money gates:
3 = no cap yet (nothing is sent), 4 = the spend would go over the cap (nothing is sent).
"""
import datetime
import json
import os
import sys

NO_CAP, OVER_CAP = 3, 4
LEDGERS = (("credits.jsonl", "credits"), ("spend-log.jsonl", "credit"))  # (file, field holding the credits)


def _project_file(proj):
    return os.path.join(proj, "project.json")


def read_cap(proj):
    """The cap (a number > 0) or None."""
    try:
        with open(_project_file(proj), encoding="utf-8") as f:
            cap = json.load(f).get("credit_cap")
    except (OSError, ValueError):
        return None
    return cap if isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0 else None


def spent(proj):
    total = 0.0
    for name, field in LEDGERS:
        try:
            with open(os.path.join(proj, name), encoding="utf-8") as f:
                for line in f.read().split("\n"):
                    if line.strip():
                        total += float(json.loads(line).get(field) or 0)
        except OSError:
            continue
        except (ValueError, TypeError, AttributeError) as e:
            sys.exit(f"STOP: {name} has a line that is not valid JSON ({e}); fix it before spending more credits")
    return round(total, 2)


def status(proj):
    cap, used = read_cap(proj), spent(proj)
    return f"cap {cap:g} credits · spent {used:g} · left {cap - used:g}" if cap else f"no credit cap yet · spent {used:g}"


def check(proj, estimate, what="this step"):
    """Return when `estimate` more credits fit under the cap; otherwise print why and exit 3 (no cap) or 4 (over)."""
    cap, used = read_cap(proj), spent(proj)
    if cap is None:
        print(f"STOP: {os.path.abspath(_project_file(proj))} has no credit_cap. Nothing was sent. Ask the user ONCE for "
              "a cap for this whole video, then: python3 scripts/credit_cap.py <project> set <credits>", file=sys.stderr)
        sys.exit(NO_CAP)
    if used + estimate > cap:
        print(f"STOP: {what} needs about {estimate:g} credits; spent {used:g} of the {cap:g} cap, {cap - used:g} left. "
              "Nothing was sent. Ask the user to raise the cap (credit_cap.py set) or to do less.", file=sys.stderr)
        sys.exit(OVER_CAP)


def set_cap(proj, credits, note=""):
    path = _project_file(proj)
    with open(path, encoding="utf-8") as f:
        P = json.load(f)
    old = P.get("credit_cap")
    P["credit_cap"] = credits
    P.setdefault("cap_history", []).append({"at": datetime.datetime.now().isoformat(timespec="seconds"),
                                            "old": old, "new": credits, "note": note})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(P, f, indent=1, ensure_ascii=False)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 1
    proj, rest = argv[0], argv[1:]
    if not os.path.isfile(_project_file(proj)):
        sys.exit(f"{_project_file(proj)} not found")
    if not rest:
        print(status(proj))
        return 0
    try:
        amount = float(rest[1])
    except (IndexError, ValueError):
        sys.exit("give a number of credits, e.g. `set 600` or `check 36`")
    if rest[0] == "set":
        if amount <= 0:
            sys.exit("the cap must be > 0")
        note = rest[rest.index("--note") + 1] if "--note" in rest[:-1] else ""
        set_cap(proj, int(amount) if amount.is_integer() else amount, note)
        print(status(proj))
        return 0
    if rest[0] == "check":
        check(proj, amount)
        print(f"ok: {amount:g} credits fit · {status(proj)}")
        return 0
    sys.exit(f"unknown command {rest[0]!r} (set | check)")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
