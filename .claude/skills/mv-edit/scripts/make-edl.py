"""Draft EDL from the storyboard + separate clips ($0). Seams = the storyboard's scene boundaries (already snapped to downbeats
when the scenes were split; do not move them to a downbeat at assembly — MQ1-11, STD-34). Suggests transitions per R2 §5.3
template A, at most --max-transitions devices per song (NG2-09: 4–6), hard cuts elsewhere. `lipsync_comp_ms` (picture delay) comes from
the measure-lipsync-offset.py result in manifest.jsonl, not a constant. `slice` (seconds from the scene edge to the edge of
the audio slice the clip was generated from) comes from `clips/audio/slices.json` written by cut-audio-slices.py: when a
singing scene's slice starts at the vocal entry (NG5-01) the cut still sits on the scene edge and the gap before the vocals
holds the clip's first frame. This is a DRAFT: you review the rhythm and edit edit/edl.json by hand.

  python3 -I make-edl.py <project> [--storyboard storyboard.json] [--audio song.mp3] [--trim-head 0.5] [--max-transitions 6]
                                   [--no-transitions] [--out edit/edl.json]

EDL (read by assemble-mv.py):
  {"fps":24,"audio":"…","segments":[{"id":"S02","src":"clips/S02.mp4","t0":12.492,"t1":19.574,"in":0,"slice":0.536,
                                       "lipsync_comp_ms":0}],
   "transitions":[{"at":6.78,"type":"dissolve|dip_black|dip_white|flash|whip","dur":0.8,"align":"center|after"}]}
"""
import argparse
import glob
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "mv-video-prompt", "scripts"))
from _vocal_slice import MAX_HOLD_S, read_slices, clip_slice  # noqa: E402

ap = argparse.ArgumentParser(description="Draft edit/edl.json from the storyboard and the clips ($0).")
ap.add_argument("project")
ap.add_argument("--storyboard", default="storyboard.json")
ap.add_argument("--audio")
ap.add_argument("--trim-head", type=float, default=0.0,
                help="drop the first N seconds of visual-scene clips that have a spare tail (NG2-07)")
ap.add_argument("--max-transitions", type=int, default=6)
ap.add_argument("--no-transitions", action="store_true")
ap.add_argument("--out", default="edit/edl.json")
o = ap.parse_args()
D = o.project


def dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def find_audio():
    for pat in ("song.wav", "song.mp3", "song.m4a", "song/*.wav", "audio/*.mp3", "audio/*.wav", "*.mp3"):
        hit = sorted(glob.glob(os.path.join(D, pat)))
        if hit:
            return os.path.relpath(hit[0], D)
    raise SystemExit("no song file found — pass --audio")


def lipsync_offsets():
    """Latest measure-lipsync-offset.py result per scene (manifest.jsonl, `lipsync_offset` lines)."""
    p, out = os.path.join(D, "manifest.jsonl"), {}
    for line in open(p) if os.path.exists(p) else []:
        r = json.loads(line) if line.strip() else {}
        if r.get("lipsync_offset"):
            out[r["id"]] = r["lipsync_offset"]
    return out


sb = json.load(open(os.path.join(D, o.storyboard)))
offsets = lipsync_offsets()
slices = read_slices(D)
scenes = sb["scenes"]
audio = o.audio or find_audio()
song_s = dur(os.path.join(D, audio))
segs, warnings = [], []
for s in scenes:
    t0, t1 = s["audio_start_ms"] / 1000, s["audio_end_ms"] / 1000
    src = f"clips/{s['id']}.mp4"
    seg = {"id": s["id"], "src": src, "t0": round(t0, 3), "t1": round(t1, 3), "in": 0.0}
    if not os.path.exists(os.path.join(D, src)):
        seg["src"] = None
        warnings.append(f"{s['id']}: no clip yet — black frames hold the slot")
    else:
        edge, w = clip_slice(D, s, slices)
        slice_s = round((edge - s["audio_start_ms"]) / 1000, 3)
        if w:
            warnings.append(w)
        if slice_s > 0:
            seg["slice"] = slice_s
            if slice_s > MAX_HOLD_S:
                warnings.append(f"{s['id']}: holds the first frame {slice_s:.2f} s before the vocal entry — it will look "
                                "frozen; move the scene edge in the storyboard (mv-storyboard, NG5-01)")
        spare = dur(os.path.join(D, src)) - (t1 - t0 - slice_s)
        if spare < -1 / 24:
            warnings.append(f"{s['id']}: clip is {-spare:.2f} s shorter than its slot — holds the last frame (MQ1-12); "
                            "render a longer clip")
        elif o.trim_head and s.get("performance", "visual") == "visual" and spare >= o.trim_head:
            seg["in"] = o.trim_head
        d = offsets.get(s["id"])
        if d and d.get("clip_bytes") != os.path.getsize(os.path.join(D, src)):
            warnings.append(f"{s['id']}: clip changed after the lip-sync offset was measured — rerun measure-lipsync-offset.py")
        elif d:
            seg["lipsync_comp_ms"] = round(d["comp_ms"])
        elif s.get("performance") == "lipsync":
            warnings.append(f"{s['id']}: lip-sync scene not measured yet — run measure-lipsync-offset.py before assembling")
    segs.append(seg)

trans = []
if not o.no_transitions:
    for a, b in zip(scenes, scenes[1:]):
        at = round(b["audio_start_ms"] / 1000, 3)
        def is_chorus(s):  # a real chorus, not a pre-chorus
            sec = (s.get("section") or "").lower()
            return "chorus" in sec and "pre" not in sec
        if is_chorus(b) and not is_chorus(a):
            trans.append({"at": at, "type": "flash", "dur": round(4 / 24, 3), "align": "after", "why": "into chorus"})
        elif a.get("chapter") != b.get("chapter"):
            new_place = set(a.get("locations") or []) != set(b.get("locations") or [])
            trans.append({"at": at, "type": "dissolve" if new_place else "dip_black", "dur": 0.8 if new_place else 0.6,
                          "align": "after", "why": "new chapter, new location" if new_place else "new chapter"})
    if len(trans) > o.max_transitions:
        warnings.append(f"{len(trans)} suggested transitions > {o.max_transitions}: keeping the first {o.max_transitions} "
                        "by priority flash → dip")
        trans = sorted(trans, key=lambda t: (t["type"] != "flash", t["at"]))[:o.max_transitions]
        trans.sort(key=lambda t: t["at"])

end = segs[-1]["t1"] if segs else 0
if abs(end - song_s) > 1 / 24:
    warnings.append(f"storyboard ends at {end:.3f} s, the song is {song_s:.3f} s — assemble-mv.py locks the length to "
                    "the song (MQ1-12)")
edl = {"fps": 24, "audio": audio, "song_s": round(song_s, 3), "segments": segs, "transitions": trans}
out = os.path.join(D, o.out)
os.makedirs(os.path.dirname(out), exist_ok=True)
json.dump(edl, open(out, "w"), indent=1, ensure_ascii=False)
print(f"{out}: {len(segs)} segments, {len(trans)} transitions, song {song_s:.2f} s")
for c in warnings:
    print("  !", c)
