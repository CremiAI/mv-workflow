"""Join blocks → mv-edit EDL (`edit/edl.json`, read by assemble-mv.py): dance blocks (chosen Seedance clips) alternate
with sing blocks (H3 lip-sync clips) in song order, seam = block boundary = eight-count boundary (set by
dance-script.py). Hard cuts: switch sing ↔ dance exactly on beat 1 of the phrase, no cross-fade (taste: on the beat).
Standard library only, $0, tested.
"""
import json
import os

UPSCALE_OPTIONS = [
    ("0 credits", "ffmpeg lanczos up to 1080p during the edit (assemble-mv.py assemble --size 1920x1080 already does it)",
     "soft, adds no detail; good enough for drafts / social media"),
    ("gen 720p", "generate-blocks.py --res 720p (measured 2026-11-30: 461 cr instead of 202 cr per 12 s Seedance 2.5 "
     "block)", "real sharpness from the model; ×2.3 the cost of every generation, discarded takes included"),
    ("AI upscale", "Cremi Studio (built-in upscale options) or Topaz Astra — only on the chosen ★ take",
     "paid OUTSIDE the cremi CLI (the CLI has no upscale tool) ⇒ never run automatically; you decide + a separate cap"),
]


def chosen_clip(k, picks, manifest, jobs):
    """Clip for dance block k: picks.json (QA ★) > downloaded clip in the manifest (the block's first job) > the planned
    path."""
    if str(k["i"]) in picks:
        return picks[str(k["i"])], "qa"
    ids = [j["id"] for j in jobs if j.get("block") == k["i"]]
    for i in ids:
        r = manifest.get(i) or {}
        if r.get("status") == "downloaded" and r.get("file"):
            return r["file"], "manifest"
    return (f"clips/{ids[0]}.mp4" if ids else f"clips/block-{k['i']:02d}.mp4"), "missing"


def make_edl(script, audio, picks=None, manifest=None, jobs=None, sing_clips=None, fps=24, has_file=None):
    """script: blocks.json. Returns (edl, warnings). sing_clips: {i: sing block clip path} (default
    clips/block-NN.mp4). has_file(src) → bool: clip missing ⇒ src None (assemble-mv.py renders black frames), the planned
    path is kept in `planned_src`."""
    picks, manifest, jobs, sing_clips = picks or {}, manifest or {}, jobs or [], sing_clips or {}
    segs, warnings = [], []
    for k in sorted(script["blocks"], key=lambda x: x["t0"]):
        if k["kind"] == "dance":
            src, source = chosen_clip(k, picks, manifest, jobs)
        else:
            src, source = sing_clips.get(k["i"]) or f"clips/block-{k['i']:02d}.mp4", "sing"
        exists = has_file(src) if has_file else source != "missing"
        if not exists:
            warnings.append(f"block {k['i']}: no clip yet ({src}) — assemble-mv.py puts black frames in its place")
        if segs and abs(segs[-1]["t1"] - k["t0"]) > 1e-3:
            warnings.append(f"gap {segs[-1]['t1']:.3f}–{k['t0']:.3f} s between blocks (skipped part of the song) — black frames in the "
                            "assembled video")
        segs.append({"id": f"block-{k['i']:02d}", "src": src if exists else None, "planned_src": src,
                     "t0": round(k["t0"], 3), "t1": round(k["t1"], 3), "in": 0.0, "kind": k["kind"], "i0": k["i0"]})
    return {"fps": fps, "audio": audio, "segments": segs, "transitions": [], "source": "dance-to-video/join-blocks"}, warnings


def check_phrase_bounds(edl, starts_list):
    """Every seam (t0 of each segment except the first) must land on an eight-count boundary (beat index in
    `starts_list`)."""
    starts = set(starts_list)
    return [f"{s['id']} opens on beat {s['i0']} — not beat 1 of an eight-count" for s in edl["segments"][1:]
            if s["i0"] not in starts]


def read(p, default):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def read_jsonl(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def manifest(project):
    cur = {}
    for r in read_jsonl(os.path.join(project, "manifest.jsonl")):
        cur[r["id"]] = {**cur.get(r["id"], {}), **r}
    return cur
