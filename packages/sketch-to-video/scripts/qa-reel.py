"""Step 5 — cut-on-beat QA + the two halves in sync. $0. Exit 0 = PASS, 1 = FAIL, 2 = missing file.

  python3 -I qa-reel.py <project> [--threshold-ms 41.7] [--max-shot 1.5] [--cut-threshold 8] [--cuts-json qa/m.json]

Three measurements, the beat grid is always song.json:
  1. plan — how far the edit/edl.json seams are from the beat; non-held shots < --max-shot.
  2. assembled — detect cuts in the FINAL panel of edit/reel.mp4 from the frame-to-frame RGB difference (or
     `--cuts-json`: output of mv-clip-qa's measure-cuts.py run on edit/final.mp4), scored as in (1).
  3. sync — the STORYBOARD panel must change sheet on the very frame FINAL changes setup (offset ≤ threshold), with no
     unpaired change.
Writes qa/beat-cuts.json + qa/beat-cuts.md (table for the reviewer ★).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _reel as R  # noqa: E402
from beat_grid import read_grid  # noqa: E402
from beat_cut_qa import cuts_from_measurement, cuts_from_edl, evaluate, measure_video_cuts, print_table, compare_sync  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project")
    parser.add_argument("--threshold-ms", type=float, default=1000 / 24)
    parser.add_argument("--max-shot", type=float, default=1.5)
    parser.add_argument("--cut-threshold", type=float, default=8.0, help="picture-change score threshold for the FINAL panel (0–100)")
    parser.add_argument("--sheet-threshold", type=float, default=0.15,
                    help="threshold for the STORYBOARD panel (still sheets: ~0 inside a shot)")
    parser.add_argument("--cuts-json", help="json from mv-clip-qa measure-cuts.py run on edit/final.mp4")
    o = parser.parse_args()
    D = o.project
    R._paths.upgrade_project(D)
    try:
        grid = read_grid(R.read(os.path.join(D, "song.json")))
        plan = R.read(os.path.join(D, "reel", "cut-plan.json"))
        edl = R.read(os.path.join(D, "edit", "edl.json"))
    except (OSError, ValueError) as e:
        print(f"missing file: {e}", file=sys.stderr)
        return 2
    threshold = o.threshold_ms / 1000
    t0, t1 = plan["t0"], plan["t1"]
    hold = {k for k, x in enumerate(plan["shots"]) if x.get("hold")}  # shots marked "hold" in the shot list may be long
    result = {"plan": evaluate(cuts_from_edl(edl), grid, threshold, t0, t1, o.max_shot, hold)}
    md = [print_table(result["plan"], "1. Plan (edit/edl.json)")]
    layout_info = R.read(os.path.join(D, "reel", "layout.json"), {})
    reel = os.path.join(D, "edit", "reel.mp4")
    if o.cuts_json:
        cuts = [c for c in cuts_from_measurement(R.read(o.cuts_json), t0) if t0 + threshold < c < t1 - threshold]
        result["assembled"] = evaluate(cuts, grid, threshold, t0, t1, o.max_shot, hold)
        md.append(print_table(result["assembled"], "2. Assembled (measure-cuts.py)"))
    elif layout_info and os.path.exists(reel):
        panel_sb, panel_final = (tuple(b["panel"]) for b in layout_info["panels"][:2])
        fi = [c for c in measure_video_cuts(reel, panel_final, o.cut_threshold, t0) if t0 + threshold < c < t1 - threshold]
        sb_cuts = [c for c in measure_video_cuts(reel, panel_sb, o.sheet_threshold, t0) if t0 + threshold < c < t1 - threshold]
        result["assembled"] = evaluate(fi, grid, threshold, t0, t1, o.max_shot, hold)
        md.append(print_table(result["assembled"], "2. Assembled — FINAL panel of edit/reel.mp4"))
        # the sheet only changes when the setup changes; FINAL changes on every cut ⇒ compare sheets with the setup-change cuts
        setup_changes = [x["t0"] for p, x in zip(plan["shots"], plan["shots"][1:]) if x["setup"] != p["setup"]]
        sync = compare_sync(sb_cuts, [c for c in fi if any(abs(c - d) <= threshold for d in setup_changes)], threshold)
        missing_sheets = [d for d in setup_changes if not any(abs(d - c) <= threshold for c in sb_cuts)]
        sync["missing_sheets"] = missing_sheets
        sync["passed"] = sync["passed"] and not missing_sheets
        result["sync"] = sync
        offsets = [abs(c[2]) for c in sync["pairs"]]
        md.append(f"## 3. Sync STORYBOARD ↔ FINAL: {'PASS' if sync['passed'] else 'FAIL'}\n\n"
                  f"- {len(sync['pairs'])} matching picture-change pairs · max offset {max(offsets) if offsets else '-'} ms · "
                  f"unpaired sheet changes: {sync['unpaired_a'] or 'none'} · FINAL setup changes with no sheet change: "
                  f"{sync['unpaired_b'] + missing_sheets or 'none'}\n")
    else:
        md.append("## 2–3. Skipped: no edit/reel.mp4 + reel/layout.json yet (run split-screen.py)\n")
    passed = all(v["passed"] for v in result.values())
    result["passed"], result["workflow"] = passed, R.source()
    os.makedirs(os.path.join(D, "qa"), exist_ok=True)
    R.write(os.path.join(D, "qa", "beat-cuts.json"), result)
    with open(os.path.join(D, "qa", "beat-cuts.md"), "w", encoding="utf-8") as f:
        f.write(f"# Reel QA: {'PASS' if passed else 'FAIL'}\n\n" + "\n".join(md))
    R.log_step(D, "qa-reel", {"passed": passed})
    print("\n".join(md))
    print(f"→ qa/beat-cuts.md · {'PASS' if passed else 'FAIL'} · ★ stop: a person watches edit/reel.mp4")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
