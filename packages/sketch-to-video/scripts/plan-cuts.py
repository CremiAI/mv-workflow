"""Step 1 — beat grid → cut plan + 2 synced EDLs (FINAL, STORYBOARD). $0.

  python3 -I plan-cuts.py <project> [--from 0] [--head-trim 0.5] [--max-shot 1.5] [--fps 24]

Reads `song.json` (mv-song-analysis) and `reel/shot-list.json` (format: references/shot-list-json.md). Each shot
lasts `n_beats` beats, the first shot starts on the first downbeat ≥ --from; every cut lands exactly on a beat. A
non-held shot ≥ --max-shot seconds ⇒ its beat count is lowered. One clip per setup: the k-th use takes the next slice
of the clip (no repeated frames).

Writes:
  reel/cut-plan.json         window, shots, cuts, seconds needed per setup clip, warnings, workflow source
  reel/cut-plan.md           table for the reviewer ★
  edit/edl.json              mv-edit EDL for the FINAL half   (src clips/<setup>.mp4)
  edit/edl-storyboard.json   EDL with the same segments for the STORYBOARD half (src reel/sheets/<setup>.mp4 — framed
                             still image)
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _reel as R  # noqa: E402
from beat_grid import cuts_on_beats, read_grid  # noqa: E402


def build(song, sl, start=0.0, head_trim=0.5, max_shot=1.5):
    """Pure computation (tested): song.json + shot list → plan."""
    grid = read_grid(song)
    setups = {s["id"]: s for s in sl["setups"]}
    shots = sl["shots"]
    for k, s in enumerate(shots):
        if s["setup"] not in setups:
            raise ValueError(f"shot {k + 1}: setup '{s['setup']}' is not in setups")
    hold = {k for k, s in enumerate(shots) if s.get("hold")}
    plan = cuts_on_beats(grid, [s.get("n_beats", 1) for s in shots], from_s=start, max_shot_s=max_shot, hold=hold)
    used = {}  # setup → seconds of its clip already used
    out = []
    for s, c in zip(shots, plan["shots"]):
        sid = s["setup"]
        length = c["t1"] - c["t0"]
        in_s = head_trim + used.get(sid, 0.0)
        used[sid] = used.get(sid, 0.0) + length
        out.append({**c, "setup": sid, "in": round(in_s, 4), "length": round(length, 4), "hold": bool(s.get("hold"))})
    per_setup = {}
    for sid, st in setups.items():
        needed = head_trim + used.get(sid, 0.0)
        clip = max(int(st.get("seconds", 4)), math.ceil(needed + 0.25))
        per_setup[sid] = {"uses": sum(1 for x in out if x["setup"] == sid), "seconds_used": round(used.get(sid, 0.0), 3),
                     "clip_seconds": clip}
    warnings = list(plan["warnings"])
    for sid, t in per_setup.items():
        if t["uses"] == 0:
            warnings.append(f"setup {sid} is never used — remove it from the shot list so you do not pay to render it")
        if t["clip_seconds"] > int(setups[sid].get("seconds", 4)):
            warnings.append(f"setup {sid}: needs a {t['clip_seconds']} s clip ({t['seconds_used']} s used + {head_trim} s head trim) "
                            f"> the {setups[sid].get('seconds', 4)} s set in the shot list")
    return {"t0": plan["t0"], "t1": plan["t1"], "bpm": song.get("bpm_felt") or song.get("bpm"),
            "period_s": round(grid.period, 4), "max_shot_s": max_shot, "head_trim_s": head_trim,
            "shots": out, "cuts": [x["t0"] for x in out[1:]], "setups": per_setup, "warnings": warnings}


def edl(plan, audio, fps, track):
    segs = []
    for x in plan["shots"]:
        src = f"clips/{x['setup']}.mp4" if track == "final" else f"reel/sheets/{x['setup']}.mp4"
        segs.append({"id": f"R{x['i']:02d}", "setup": x["setup"], "src": src, "t0": x["t0"], "t1": x["t1"],
                     "in": x["in"] if track == "final" else 0.0})
    return {"fps": fps, "audio": audio, "track": track, "t0": plan["t0"], "t1": plan["t1"], "segments": segs,
            "transitions": []}


def table_md(plan, sl):
    names = {s["id"]: s.get("name", "") for s in sl["setups"]}
    L = [f"# Cut plan — {plan['t0']:.3f}–{plan['t1']:.3f} s ({plan['t1'] - plan['t0']:.2f} s)", "",
         f"BPM {plan['bpm']} · beat {plan['period_s']} s · {len(plan['shots'])} shots · {len(plan['setups'])} setups · "
         f"shot cap {plan['max_shot_s']} s (except the held shot)", "",
         "| shot | setup | name | t0 | t1 | beats | length s | taken from clip at |", "|---|---|---|---|---|---|---|---|"]
    for x in plan["shots"]:
        L.append(f"| {x['i']} | {x['setup']} | {names.get(x['setup'], '')} | {x['t0']:.3f} | {x['t1']:.3f} | "
                 f"{x['n_beats']} | {x['length']:.3f} | {x['in']:.2f} s |")
    L += ["", "| setup | uses | seconds used | clip needed (s) |", "|---|---|---|---|"]
    L += [f"| {k} | {v['uses']} | {v['seconds_used']} | {v['clip_seconds']} |" for k, v in plan["setups"].items()]
    if plan["warnings"]:
        L += ["", "## Warnings", ""] + [f"- {c}" for c in plan["warnings"]]
    L += ["", "★ Approve: shot count, pace (1–2 beats/shot), final held shot, reused filler setups. Edit "
          "`reel/shot-list.json` and run again."]
    return "\n".join(L) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("project")
    parser.add_argument("--from", dest="start", type=float, default=None, help="second to start looking for a downbeat (default: shot-list window.from_s)")
    parser.add_argument("--head-trim", type=float, default=0.5, help="trim the clip head (AI clips start slowly)")
    parser.add_argument("--max-shot", type=float, default=1.5)
    parser.add_argument("--fps", type=int, default=24)
    o = parser.parse_args()
    D = o.project
    R._paths.upgrade_project(D)
    song = R.read(os.path.join(D, "song.json"))
    sl = R.read(os.path.join(D, "reel", "shot-list.json"))
    start = o.start if o.start is not None else float((sl.get("window") or {}).get("from_s", 0.0))
    try:
        plan = build(song, sl, start=start, head_trim=o.head_trim, max_shot=o.max_shot)
    except ValueError as e:
        sys.exit(f"STOP: {e}")
    plan["workflow"] = R.source()
    audio = R.find_audio(D)
    R.write(os.path.join(D, "reel", "cut-plan.json"), plan)
    R.write(os.path.join(D, "edit", "edl.json"), edl(plan, audio, o.fps, "final"))
    R.write(os.path.join(D, "edit", "edl-storyboard.json"), edl(plan, audio, o.fps, "storyboard"))
    with open(os.path.join(D, "reel", "cut-plan.md"), "w", encoding="utf-8") as f:
        f.write(table_md(plan, sl))
    R.log_step(D, "plan-cuts", {"shots": len(plan["shots"]), "t0": plan["t0"], "t1": plan["t1"]})
    print(f"{len(plan['shots'])} shots · {plan['t0']:.3f}–{plan['t1']:.3f} s · {len(plan['cuts'])} cuts on the beat → "
          f"reel/cut-plan.json, reel/cut-plan.md, edit/edl.json, edit/edl-storyboard.json")
    for c in plan["warnings"]:
        print("  !", c)
    print("★ stop: have reel/cut-plan.md approved")


if __name__ == "__main__":
    main()
