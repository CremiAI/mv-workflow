"""Shared cut-on-beat QA: measures how far each cut is from the nearest beat, reports PASS / FAIL. $0.

Cuts come from one of three sources:
  - the plan: `edit/edl.json` (seams between segments) — checked before editing;
  - an edited video: frame-to-frame RGB difference (ffmpeg decode, standard library) on one panel (e.g. the FINAL half
    of a split-screen);
  - the output of mv-clip-qa's `measure-cuts.py` (`events[].t`) when the machine has the .venv (cv2 + librosa).
The beat grid is always `song.json` (the same grid used to place the cuts); the tempo is not detected again.

Default threshold: |offset| ≤ 1 frame at 24 fps (0.042 s) for EVERY cut. A shot between two cuts is < `max_shot`
(1.5 s) except the shots allowed to hold (the last shot).
"""
import json
import subprocess

try:
    from beat_grid import nearest_beat
except ImportError:  # loaded as a package
    from .beat_grid import nearest_beat

THRESHOLD_S = 1 / 24


def cuts_from_edl(edl):
    """Seams of an mv-edit EDL: t0 of every segment except the first (absolute seconds in the song)."""
    segs = sorted(edl.get("segments") or [], key=lambda s: s["t0"])
    return [round(s["t0"], 4) for s in segs[1:]]


def cuts_from_measurement(res, t0=0.0):
    """measure-cuts.py output → cut times in seconds (hard, flash, dip, dissolve) plus the segment's t0 in the song."""
    keep = ("hard", "flash_cut", "dip_cut", "dissolve")
    return [round(e["t"] + t0, 4) for e in res.get("events") or [] if e.get("kind") in keep]


def frame_signature(video, region=None, w=48, h=27):
    """(fps, [picture-change score per frame]) — mean RGB difference from the previous frame, scale 0–100.

    Measured on downscaled RGB (not just luma): two shots with different colours but the same brightness still score
    high. No cv2 / numpy needed.
    """
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                        "-of", "csv=p=0", video], capture_output=True, text=True)
    # the csv may carry a trailing comma / several lines (video with side data, e.g. previs exported from Chrome) ⇒ take
    # the first line, strip the commas
    a, _, b = ((p.stdout.strip().splitlines() or ["24/1"])[0].strip(", ") or "24/1").partition("/")
    fps = float(a) / float(b or 1)
    vf = (f"crop={region[2]}:{region[3]}:{region[0]}:{region[1]}," if region else "") + f"scale={w}:{h}:flags=area"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-an", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-"], capture_output=True).stdout
    n = w * h * 3
    frames = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
    scores = [0.0] + [sum(abs(x - y) for x, y in zip(k1, k0)) / n / 2.55 for k0, k1 in zip(frames, frames[1:])]
    return fps, scores


def measure_video_cuts(video, region=None, threshold=8.0, t0=0.0, gap=3.0):
    """Detect hard cuts in one panel (region = x, y, w, h pixels) of a video. Returns cut times in seconds plus t0
    (the offset in the song).

    Cut = a frame whose score is ≥ threshold AND ≥ gap × the median score of the ±6 frames around it (steady motion
    inside a shot does not count).
    """
    fps, d = frame_signature(video, region)
    out = []
    for i, x in enumerate(d):
        if i == 0 or x < threshold:
            continue
        neighbors = sorted(d[max(1, i - 6):i] + d[i + 1:i + 7])
        if x >= gap * (neighbors[len(neighbors) // 2] if neighbors else 0) and x == max(d[max(1, i - 2):i + 3]):
            out.append(round(i / fps + t0, 4))
    return out


def evaluate(cuts, grid, threshold_s=THRESHOLD_S, t_start=None, t_end=None, max_shot=1.5, hold=None):
    """Measure and score. hold = set of shot indexes (0-based, counted from t_start) allowed to be longer than max_shot.

    Returns {"passed", "n", "mean_offset_ms", "max_offset_ms", "within", "cuts": [...], "long_shots": [...], "reasons": [...]}.
    """
    cuts = sorted(cuts)
    rows = []
    for c in cuts:
        b, d = nearest_beat(grid, c)
        rows.append({"t": round(c, 4), "beat": round(b, 4), "offset_ms": round(d * 1000, 1),
                     "passed": abs(d) <= threshold_s + 1e-9})
    reasons = []
    if not rows:
        reasons.append("no cuts")
    bad = [r for r in rows if not r["passed"]]
    if bad:
        reasons.append(f"{len(bad)}/{len(rows)} cuts off by > {threshold_s * 1000:.0f} ms")
    long_shots = []
    if t_start is not None and t_end is not None:
        bounds = [t_start] + cuts + [t_end]
        hold = set(hold or ())
        for k, (a, b) in enumerate(zip(bounds, bounds[1:])):
            if b - a >= max_shot and k not in hold:
                long_shots.append({"shot": k + 1, "t0": round(a, 3), "t1": round(b, 3), "length_s": round(b - a, 3)})
        if long_shots:
            reasons.append(f"{len(long_shots)} shot(s) ≥ {max_shot} s (not a held shot)")
    offset = [abs(r["offset_ms"]) for r in rows]
    return {"passed": not reasons, "n": len(rows), "threshold_ms": round(threshold_s * 1000, 1),
            "mean_offset_ms": round(sum(offset) / len(offset), 1) if offset else None,
            "max_offset_ms": max(offset) if offset else None, "within": len(rows) - len(bad),
            "cuts": rows, "long_shots": long_shots, "reasons": reasons}


def compare_sync(cuts_a, cuts_b, threshold_s=THRESHOLD_S):
    """Do two panels (e.g. STORYBOARD and FINAL) change picture at the same time: pair each cut with the nearest one.

    Returns {"passed", "pairs": [(a, b, offset_ms)], "unpaired_a": [...], "unpaired_b": [...]} — "unpaired" = a cut
    with no partner.
    """
    pairs, unpaired_b, remaining = [], [], list(cuts_a)
    for b in cuts_b:
        if not remaining:
            unpaired_b.append(b)
            continue
        a = min(remaining, key=lambda x: abs(x - b))
        if abs(a - b) <= threshold_s + 1e-9:
            pairs.append((a, b, round((b - a) * 1000, 1)))
            remaining.remove(a)
        else:
            unpaired_b.append(b)
    return {"passed": not remaining and not unpaired_b and bool(pairs), "pairs": pairs, "unpaired_a": remaining, "unpaired_b": unpaired_b}


def print_table(result, title="Cut-on-beat QA"):
    """Short markdown table for the reviewer."""
    L = [f"## {title}: {'PASS' if result['passed'] else 'FAIL'}", "",
         f"- {result['n']} cuts · within ±{result['threshold_ms']} ms: {result['within']}/{result['n']} · "
         f"mean offset {result['mean_offset_ms']} ms · max offset {result['max_offset_ms']} ms"]
    L += [f"- reason: {x}" for x in result["reasons"]]
    L += ["", "| # | cut (s) | beat (s) | offset ms | |", "|---|---|---|---|---|"]
    L += [f"| {i} | {r['t']:.3f} | {r['beat']:.3f} | {r['offset_ms']:+.1f} | {'✓' if r['passed'] else '✗'} |"
          for i, r in enumerate(result["cuts"], 1)]
    for s in result["long_shots"]:
        L.append(f"\n- shot {s['shot']} is {s['length_s']} s long ({s['t0']}–{s['t1']})")
    return "\n".join(L) + "\n"


def write_json(p, obj):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
