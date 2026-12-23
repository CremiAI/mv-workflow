"""JOIN BLOCKS + POST: dance blocks (★ clips from dance-qa.py, or downloaded clips) alternate with sing blocks (H3) on
eight-count boundaries → mv-edit's `edit/edl.json` → assemble-mv.py assembles / exports. $0, only writes files.

  python3 -I $S/join-blocks.py mv/<slug> [--sing 1=clips/S01.mp4,4=clips/S04.mp4] [--run]

Checks: every seam on beat 1 of an eight-count + beat offset (packages/_shared/beat_cut_qa). --run: also calls
`assemble-mv.py assemble` (from the first block to the last). Upscale: only prints the options, never runs a paid
service. Exit 0 · 2 warnings (missing clip / seam off the beat) · 1 error.
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _dance_project as proj  # noqa: E402
import _paths  # noqa: E402
import _dance_blocks as K  # noqa: E402
import _join_blocks as N  # noqa: E402
import beat_grid  # noqa: E402
import beat_cut_qa as cut_qa  # noqa: E402

ASSEMBLE = os.path.join(_paths.SKILLS, "mv-edit", "scripts", "assemble-mv.py")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project"); parser.add_argument("--sing", default="", help="sing block clips: 1=clips/S01.mp4,4=…")
    parser.add_argument("--run", action="store_true")
    o = parser.parse_args(argv)
    _paths.upgrade_project(o.project)
    script = proj.read_script(o.project)
    song = N.read(os.path.join(o.project, "song.json"), None)
    if not song:
        print("song.json missing", file=sys.stderr)
        return 1
    grid = beat_grid.read_grid(song)
    music = proj.music_file(o.project)
    sing = {int(a): b for a, _, b in (x.partition("=") for x in o.sing.split(",") if "=" in x)}
    edl, warnings = N.make_edl(script, os.path.relpath(music, o.project) if music else None,
                          N.read(os.path.join(o.project, "dance", "qa", "picks.json"), {}), N.manifest(o.project),
                          N.read_jsonl(os.path.join(o.project, "dance", "jobs.jsonl")), sing, script.get("fps", 24),
                          lambda src: os.path.exists(os.path.join(o.project, src)))
    warnings += N.check_phrase_bounds(edl, K.phrase_starts(grid))
    segs = edl["segments"]
    result = cut_qa.evaluate(cut_qa.cuts_from_edl(edl), grid, t_start=segs[0]["t0"], t_end=segs[-1]["t1"], max_shot=1e9)
    if not result["passed"] and result["n"]:
        warnings += result["reasons"]
    os.makedirs(os.path.join(o.project, "edit"), exist_ok=True)
    p = os.path.join(o.project, "edit", "edl.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(edl, f, ensure_ascii=False, indent=1)
    print(f"→ {p}: {len(segs)} segments, {result['n']} seams · max beat offset {result['max_offset_ms']} ms")
    for s in segs:
        print(f"  {s['id']} {s['kind']:5} {s['t0']:7.2f}–{s['t1']:7.2f} s  {s['src'] or '(black) ' + s['planned_src']}")
    for c in warnings:
        print("  ⚠", c)
    t0, t1 = segs[0]["t0"], segs[-1]["t1"]
    cmd = [sys.executable, "-I", ASSEMBLE, "assemble", o.project, "--t0", f"{t0:.3f}", "--t1", f"{t1:.3f}"]
    print("Assemble: " + " ".join(["python3", "-I", os.path.relpath(ASSEMBLE)] + cmd[3:])
          + f"\nExport: python3 -I {os.path.relpath(ASSEMBLE)} export {o.project}/edit/assembled.mp4 {o.project}/edit/mv.mp4")
    print("Upscale (optional, NOT run):")
    for a, b, c in N.UPSCALE_OPTIONS:
        print(f"  - {a}: {b} — {c}")
    if o.run:
        r = subprocess.run(cmd)
        if r.returncode:
            return 1
    return 2 if warnings else 0


if __name__ == "__main__":
    sys.exit(main())
