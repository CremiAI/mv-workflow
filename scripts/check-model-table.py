"""Compare the skill's video model profiles with Cremi's live table (0 credits).

  python3 scripts/check-model-table.py                     # calls `cremi --json run list_video_models`
  python3 scripts/check-model-table.py --from-file f.json  # reads the JSON of that same command, saved outside the repo

Exit 1 when a model in `mv-video-prompt/references/video-models.json` is gone from the live table, or differs on a
limit the skill relies on to write prompts (duration range, max images, last frame). The repo keeps no prices: see
`cremi models --type video` / `--quote`. Live models the skill has no prompt recipe for are only listed.
The old flag `--tu-file` still works and prints a deprecation notice.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _live_prices import video_price_table, parse_video_price_table  # noqa: E402
from _legacy_names import translate_argv  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLE = os.path.join(REPO, ".claude", "skills", "mv-video-prompt", "references", "video-models.json")
FIELDS = ("durations", "max_images", "end_image")  # profile fields that can be compared with list_video_models


def main():
    argv = translate_argv(sys.argv[1:], "check-model-table.py", flags={"--tu-file": "--from-file"})
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--from-file", help="JSON output of `cremi --json run list_video_models`")
    o = ap.parse_args(argv)
    if o.from_file:
        with open(o.from_file, encoding="utf-8") as f:
            live = parse_video_price_table(json.load(f).get("texts"))
    else:
        live = video_price_table()
    if not live:
        sys.exit("could not read any model from list_video_models — run python3 scripts/doctor.py")
    with open(TABLE, encoding="utf-8") as f:
        table = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    errors = 0
    for k, v in table.items():
        if k not in live:
            print(f"GONE  {k}: in the skill, no longer on Cremi")
            errors += 1
            continue
        diff = [f"{t} skill {v.get(t)} · Cremi {live[k][t]}" for t in FIELDS
                if live[k][t] is not None and v.get(t) != live[k][t]]
        if diff:
            print(f"DIFF  {k}: " + "; ".join(diff))
            errors += 1
    missing = [k for k in live if k not in table]
    print(f"{len(live)} models on Cremi · {len(table)} in the skill's prompt table · errors {errors}")
    if missing:
        print("No prompt recipe yet (prices: `cremi models --type video`):", ", ".join(missing))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
