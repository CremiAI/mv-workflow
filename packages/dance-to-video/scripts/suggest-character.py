"""Use case 4 — NO CHARACTER: suggest 3 characters that fit the choreography + music, pick 1 → write assets.json from
the dance template (character + an editable outfit/makeup look) → mv-character-sheet assembles the sheet prompt +
prints the draw command + price estimate. Does NOT draw.

  python3 -I $S/suggest-character.py mv/<slug>                                   # see the 3 suggestions
  python3 -I $S/suggest-character.py mv/<slug> --pick 2 --name Mira [--outfit "…"] [--makeup "…"] [--overwrite]
  python3 -I $S/suggest-character.py mv/<slug> --from Mira [--outfit "…"] [--makeup "…"]   # use case 1: character
        ALREADY EXISTS ⇒ redraw from the dance template: keep the identity (old image as ref), add a dance look;
        group ⇒ + a `<name> crew` sheet

Reads song.json (BPM) + dance/choreo.json (styles, number of dancers of the segments). Writes
mv/<slug>/assets/assets.json (merged; existing keys are skipped unless --overwrite), then runs build_sheet_prompt.py
--only <key> (0 credits: prompt.txt + sheet-commands.sh through the cremi-spend.py money gate, prints the live price of
each sheet). Actually drawing = you approve + project cap (mv-character-sheet). Group dance (choreography with ≥ 2
dancers or --dancers N): ONE group sheet with members N, different faces. Exit 0 · 1 error.
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402
import _suggest_character as G  # noqa: E402
import _library as lib  # noqa: E402
import beat_grid  # noqa: E402

BUILD = os.path.join(_paths.SKILLS, "mv-character-sheet", "scripts", "build_sheet_prompt.py")


def read_choreo(project, library):
    p = os.path.join(project, "dance", "choreo.json")
    if not os.path.exists(p):
        return [], 1
    with open(p, encoding="utf-8") as f:
        plan = json.load(f)
    entry = {m["id"]: m for m in lib.read(_paths.library(library)[0])}
    used = [entry[d["id"]] for d in plan["segments"] if d["id"] in entry]
    return [x for m in used for x in m["styles"]], max([m["dancers"] for m in used] or [1])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project"); parser.add_argument("--pick", type=int); parser.add_argument("--name", default="Dancer")
    parser.add_argument("--outfit"); parser.add_argument("--makeup"); parser.add_argument("--dancers", type=int)
    parser.add_argument("--styles", help="override the styles, e.g. hiphop,street"); parser.add_argument("--overwrite",
                                                                                                action="store_true")
    parser.add_argument("--library"); parser.add_argument("--from", dest="from_key", help="key of an EXISTING character in assets.json (use case 1)")
    o = parser.parse_args(argv)
    _paths.upgrade_project(o.project)
    with open(os.path.join(o.project, "song.json"), encoding="utf-8") as f:
        bpm = 60.0 / beat_grid.read_grid(json.load(f)).period
    styles, dancers = read_choreo(o.project, o.library)
    styles = [x for x in (o.styles or "").split(",") if x] or styles
    dancers = o.dancers or dancers
    group = G.group_from_styles(styles)
    templates = G.TEMPLATES[group]
    assets_dir = os.path.join(o.project, "assets")
    os.makedirs(assets_dir, exist_ok=True)
    p = os.path.join(assets_dir, "assets.json")
    existing = {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            existing = json.load(f)
    if o.from_key:
        if not isinstance(existing.get(o.from_key), dict) or existing[o.from_key].get("kind") != "character":
            print(f"no character '{o.from_key}' in {p}", file=sys.stderr)
            return 1
        new_entries = G.redraw(o.from_key, existing[o.from_key], group, o.outfit, o.makeup, dancers)
        print(f"Redrawing '{o.from_key}' from the dance template ({group}, {dancers} dancers): identity kept, new look"
              + (", + group sheet" if dancers > 1 else ""))
        o.overwrite = True
    else:
        print(f"Song {bpm:.0f} BPM ({G.tempo_feel(bpm)}) · choreography {', '.join(sorted(set(styles))) or '—'} → group "
              f"'{group}' · {dancers} dancers")
        for i, m in enumerate(templates, 1):
            print(f"  {i}. {m['label']} — {m['age']}, {m['build']}; hair {m['hair']}\n     outfit: {m['outfit']}\n"
                  f"     makeup: {m['makeup']}")
        if not o.pick:
            print("★ Pick 1 (adjust outfit / makeup with --outfit / --makeup), then run again with "
                  "--pick. Character already exists ⇒ --from <key>.")
            return 0
        if not 1 <= o.pick <= len(templates):
            print(f"--pick must be 1–{len(templates)}", file=sys.stderr)
            return 1
        new_entries = G.entry(templates[o.pick - 1], o.name, o.outfit, o.makeup, dancers)
    existing.setdefault("_project", {"bucket": "realistic", "medium_line": "", "model": "gpt-image-2",
                               "resolution": "2K", "aspect_ratio": "16:9"})
    for k, v in new_entries.items():
        if k in existing and not o.overwrite:
            print(f"  keeping existing '{k}' (add --overwrite to replace it)")
            continue
        existing[k] = v
    with open(p, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False, indent=2)
    print(f"→ {p}: {', '.join(new_entries)} (status draft)")
    r = subprocess.run([sys.executable, "-I", BUILD, o.project, "--only", ",".join(new_entries)], capture_output=True, text=True)
    print(r.stdout[-2500:] + (r.stderr[-800:] if r.returncode else ""))
    print("Nothing drawn yet (0 credits). Price of each sheet in the table above (live prices). To draw: you approve + "
          "project cap → bash assets/sheet-commands.sh (through cremi-spend.py).")
    return 0 if r.returncode in (0, 2) else 1


if __name__ == "__main__":
    sys.exit(main())
