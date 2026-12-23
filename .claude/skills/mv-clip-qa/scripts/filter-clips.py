"""Clip triage before the edit: the machine catches COARSE defects + makes contact sheets, a PERSON decides keep / reject /
redo. $0.

  python3 -I filter-clips.py scan <project> [--storyboard storyboard.json] [--only S03,S07]
      → qa/clip-qa.jsonl (measurements) · qa/sheets/<id>.jpg (12 frames) · qa/approvals.md (table for you to fill in)
  python3 -I filter-clips.py collect <project>
      → reads the "Decision" column of qa/approvals.md → qa/redo.txt (comma-separated ids, for mv-render-cremi --only)

Machine flags (no flag does NOT mean the clip is good — MQ1-26, STD-17):
  short-for-slot   clip shorter than its scene window (the MV would fall short — MQ1-12)   black>1s / frozen>1s   stage 0 C3
  grid-leak        suspected 2×2 grid sheet leaked into the clip (MQ2-03)                  frame-size  not 16:9 / SAR ≠ 1:1
"""
import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _coarse_checks as T  # noqa: E402

DEFECT_TYPES = "model-error · identity-drift · wardrobe-drift · frame-mismatch (PD-36)"


def scene_slots(project, sb_path):
    p = os.path.join(project, sb_path)
    if not os.path.exists(p):
        return {}
    return {s["id"]: (s["audio_end_ms"] - s["audio_start_ms"]) / 1000 for s in json.load(open(p))["scenes"]}


def scan(o):
    D = o.project
    win = scene_slots(D, o.storyboard)
    clips = sorted(c for c in glob.glob(os.path.join(D, "clips", "*.mp4")) if not re.search(r"\.a\d+\.mp4$", c))
    os.makedirs(os.path.join(D, "qa", "sheets"), exist_ok=True)
    rows = []
    with open(os.path.join(D, "qa", "clip-qa.jsonl"), "w") as f:
        for c in clips:
            cid = os.path.basename(c)[:-4]
            if o.only and cid not in o.only:
                continue
            pr = T.probe(c)
            flags, w = [], win.get(cid)
            if w and pr["dur"] + 1 / 24 < w:
                flags.append(f"short-for-slot {w - pr['dur']:.2f}s")
            if pr["w"] and pr["h"] and (abs(pr["w"] / pr["h"] - 16 / 9) > 0.03 or pr["sar"] not in (None, "1:1", "N/A")):
                flags.append(f"frame-size {pr['w']}x{pr['h']} sar {pr['sar']}")
            black = [x for x in T.black(c, dur=pr["dur"]) if x[1] > 1.0]
            frozen = T.frozen(c, dur=pr["dur"])
            leak = T.grid_leak(c)
            flags += [f"black {a}s+{b}s" for a, b in black] + [f"frozen {a}s+{b}s" for a, b in frozen]
            if leak:
                flags.append(f"grid-leak at {leak[:4]}s")
            sheet = T.contact_sheet(c, os.path.join(D, "qa", "sheets", f"{cid}.jpg"), pr["dur"])
            rec = {"id": cid, "file": os.path.relpath(c, D), "dur": round(pr["dur"], 3), "slot_s": w,
                   "size": f"{pr['w']}x{pr['h']}", "fps": pr["fps"], "flags": flags, "sheet": os.path.relpath(sheet, D)}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            rows.append(rec)
            print(f"{cid}: {', '.join(flags) or '—'}")
    md = ["# Clip triage — fill in the Decision column: keep · reject · redo, and Defect type when not kept", "",
          f"Defect types: {DEFECT_TYPES}. Watch at normal speed: mouth moving, warped hands, shirt/dog changing colour,",
          "extra people/twins, a different face (put it beside the approved concept image — RS2-29). Machine flags only "
          "say where to look first.", "",
          "| Scene | Length / slot (s) | Machine flags | Sheet | Decision | Defect type | Notes |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['id']} | {r['dur']:.2f} / {r['slot_s'] or '?'} | {'; '.join(r['flags']) or '—'} | "
                  f"[sheet]({r['sheet'].replace('qa/', '')}) |  |  |  |")
    open(os.path.join(D, "qa", "approvals.md"), "w").write("\n".join(md) + "\n")
    n = sum(1 for r in rows if r["flags"])
    print(f"{len(rows)} clips, {n} with machine flags → qa/approvals.md (the reviewer fills in the Decision column)")


def collect(o):
    p = os.path.join(o.project, "qa", "approvals.md")
    redo, reject, undecided = [], [], []
    for line in open(p):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7 or not re.match(r"S\d+", cells[0]):
            continue
        q = cells[4].lower()
        (redo if q.startswith("redo") else reject if q.startswith("reject") else [] if q.startswith("keep")
         else undecided).append(cells[0])
    open(os.path.join(o.project, "qa", "redo.txt"), "w").write(",".join(redo) + "\n")
    print(f"redo {len(redo)}: {','.join(redo) or '—'} · reject {len(reject)}: {','.join(reject) or '—'}"
          f" · UNDECIDED {len(undecided)}: {','.join(undecided) or '—'}")
    if undecided:
        print("some clips are still undecided — do not move on to mv-edit yet")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Clip triage: coarse machine flags + contact sheets, a person decides ($0).")
    ap.add_argument("cmd", choices=["scan", "collect"])
    ap.add_argument("project")
    ap.add_argument("--storyboard", default="storyboard.json")
    ap.add_argument("--only", type=lambda s: set(s.split(",")), default=set(), help="comma-separated scene ids")
    o = ap.parse_args()
    {"scan": scan, "collect": collect}[o.cmd](o)
