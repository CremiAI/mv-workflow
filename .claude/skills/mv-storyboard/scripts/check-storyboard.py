#!/usr/bin/env python3
"""Deterministic check of storyboard.json ($0). ERRORS block (exit 1); SUGGESTIONS are notes only.

python3 -I check-storyboard.py mv/<slug>/storyboard.json [--song song.json] [--partial] [--fill-lyrics] [--max-s 15]
Reads song.json (mv-song-analysis) or Cremi Studio's music-analysis.json. Writes storyboard-check.md next to the
storyboard.
"""
import argparse
import json
import os
import re
import statistics
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "mv-video-prompt", "scripts"))
from _vocal_slice import MAX_HOLD_S, slice_for_scene  # noqa: E402

FRAME_MS = 42          # one frame at 24 fps: tolerance for the board reaching the end of the song (MQ1-12)
NEAR_BEAT_MS = 120     # how close to a downbeat a boundary must be to count as "on the beat"
FIELDS = ("id", "audio_start_ms", "audio_end_ms", "performance", "characters", "wardrobe",
          "locations", "elements", "description", "shots")


def load_song(path):
    """Normalise both formats (the skill's song.json, Cremi Studio's music-analysis.json) into one dict."""
    raw = json.load(open(path))
    grid = raw.get("beat_grid") or {}
    dur = raw.get("duration_ms") or round(float(raw.get("audio_duration") or 0) * 1000)
    lines = raw.get("lyric_lines") or raw.get("lyrics") or []
    return {
        "duration_ms": int(dur),
        "downbeats": [int(x) for x in (raw.get("downbeats_ms") or raw.get("downbeats") or grid.get("downbeat_ms") or [])],
        "pauses": [(int(p["start_ms"]), int(p["end_ms"])) for p in raw.get("vocal_pauses", [])],
        "lines": [l for l in lines if isinstance(l, dict) and str(l.get("text", "")).strip()],
        "raw": raw,
    }


def words(text):
    return set(re.findall(r"[a-z']+", text.lower())) - {"the", "a", "an", "his", "her", "and", "of", "to", "on", "at", "in"}


def line_of(desc, label):
    hits = [l.strip() for l in desc.splitlines() if l.strip().startswith(label)]
    return hits[-1][len(label):].strip() if hits else ""


def check(board, song, partial, max_s):
    err, tip = [], []
    scenes = board.get("scenes", [])
    if not scenes:
        return ["the board has no scenes"], tip
    prev_end = None
    for i, s in enumerate(scenes):
        sid = s.get("id", f"#{i + 1}")
        miss = [f for f in FIELDS if f not in s]
        if miss:
            err.append(f"{sid}: missing fields {', '.join(miss)}")
            continue
        if sid != f"S{i + 1:02d}" and not partial:
            err.append(f"{sid}: id must be S{i + 1:02d} (consecutive)")
        a, b = s["audio_start_ms"], s["audio_end_ms"]
        dur = (b - a) / 1000
        if prev_end is not None and a != prev_end:
            err.append(f"{sid}: {'gap' if a > prev_end else 'overlap'} of {abs(a - prev_end)} ms with the previous scene")
        prev_end = b
        if dur < 3:
            err.append(f"{sid}: {dur:.2f} s < 3 s (publish does not accept it)")
        elif dur < 4:
            tip.append(f"{sid}: {dur:.2f} s < 4 s — still billed as 4 s (SP-29); merge it into a neighbouring scene as an insert shot?")
        if dur > max_s:
            err.append(f"{sid}: {dur:.2f} s > model cap {max_s} s")
        desc = s["description"].strip().splitlines()
        if not desc or not desc[-1].strip().startswith("State:"):
            err.append(f"{sid}: the last line of the description must be State:")
        if not line_of(s["description"], "Action:"):
            err.append(f"{sid}: missing Action: line (SP-09)")
        if s["performance"] not in ("visual", "lipsync"):
            err.append(f"{sid}: performance must be visual|lipsync")
        if s["performance"] == "lipsync" and board.get("mv_type") == "no_lipsync":
            err.append(f"{sid}: a No Lip-Sync board has no lipsync scenes")
        shots = s["shots"]
        t = 0.0
        for k, sh in enumerate(shots):
            if abs(sh["start"] - t) > 0.002:
                err.append(f"{sid}: shot {k + 1} starts at {sh['start']} ≠ {t:.3f} (shots must be contiguous)")
            t = sh["end"]
        if shots and abs(t - dur) > 0.05:
            err.append(f"{sid}: last shot ends at {t} ≠ scene length {dur:.3f}")
        lens = [sh["end"] - sh["start"] for sh in shots]
        if len(lens) >= 2 and statistics.pstdev(lens) / statistics.mean(lens) < 0.15:
            tip.append(f"{sid}: {len(lens)} shots of nearly equal length {['%.2f' % x for x in lens]} — make them uneven (NG2-05)")
        if len(lens) == 1 and dur > 6:
            tip.append(f"{sid}: a single shot of {dur:.1f} s — is the hold intended? (R2 T9)")
        video = s.get("video") or {}
        if video.get("shots") and len(video["shots"]) != len(shots):
            err.append(f"{sid}: video.shots has {len(video['shots'])} items, shots has {len(shots)}")
        cf = s.get("continues_from")
        if cf:
            if i == 0:
                err.append(f"{sid}: the first scene cannot have continues_from")
            elif cf.get("scene") != scenes[i - 1].get("id"):
                tip.append(f"{sid}: continues_from {cf.get('scene')} is not the scene right before")
        m = s.get("mission")
        pm = next((x.get("mission") for x in reversed(scenes[:i]) if x.get("mission")), None)
        if m and pm and m.get("before", "").strip() != pm.get("after", "").strip():
            tip.append(f"{sid}: mission.before differs from the after of the previous mission scene ('{pm.get('after')}')")
        if song:
            beat_ok = lambda ms: any(abs(ms - d) <= NEAR_BEAT_MS for d in song["downbeats"]) or \
                any(p0 <= ms <= p1 for p0, p1 in song["pauses"])
            if a > 0 and song["downbeats"] and not beat_ok(a):
                tip.append(f"{sid}: boundary {a} ms is not on a downbeat (±{NEAR_BEAT_MS} ms) or in a vocal pause")
            if s["performance"] == "lipsync" and str(board.get("video_model", "minimax-h3")).startswith("minimax-h3"):
                vslice = slice_for_scene(s, song["raw"])
                if vslice["hold_s"] > MAX_HOLD_S:  # H3: the slice starts at the vocal entry; the gap before it becomes a held frame
                    tip.append(f"{sid}: singing scene opens with {vslice['hold_s']:.2f} s before the vocals (vocal entry "
                               f"{vslice['vocal_start_ms']} ms) — the H3 slice will start at the vocal entry and this gap"
                               " becomes a held frame in the edit; put the scene edge on the downbeat just before the vocal"
                               " entry or give the gap to the previous scene (NG5-01; measured on H3)")
            if s["performance"] == "lipsync":
                for p0, p1 in song["pauses"]:
                    lo, hi = max(a, p0), min(b, p1)
                    if hi - lo >= 3000:
                        tip.append(f"{sid}: singing scene contains {(hi - lo) / 1000:.1f} s without vocals — give the tail to a visual scene")
    if song and not partial and scenes and "audio_end_ms" in scenes[-1]:
        if scenes[0].get("audio_start_ms") != 0:
            err.append("the first scene must start at 0 ms")
        gap = song["duration_ms"] - scenes[-1]["audio_end_ms"]
        if abs(gap) > FRAME_MS:
            err.append(f"board ends at {scenes[-1]['audio_end_ms']} ms, the song is {song['duration_ms']} ms long (off by {gap} ms; MQ1-12)")
    # Repeated Action (SP-09) — compares words; a repeat in different words is for the reader to catch
    acts = [(s.get("id"), words(line_of(s.get("description", ""), "Action:"))) for s in scenes]
    for x in range(len(acts)):
        for y in range(x + 1, len(acts)):
            u, v = acts[x][1], acts[y][1]
            if u and v and len(u & v) / len(u | v) >= 0.6:
                tip.append(f"{acts[x][0]} and {acts[y][0]}: Action lines nearly identical — an intended motif/Hero frame?")
    # Rough guides, notes only (MA-14, MS-17, DEC-04)
    n = len(scenes)
    for key, label in (("elements", "prop"), ("locations", "location")):
        count = {}
        for s in scenes:
            for name in s.get(key, []):
                count[name] = count.get(name, 0) + 1
        for name, c in count.items():
            if key == "elements" and c > max(6, n / 2):
                tip.append(f"{label} '{name}' in {c}/{n} scenes — keep it if the Beat sheet calls for it; otherwise limit it to setup/turn/payoff (MA-14)")
            if key == "locations" and len(count) > 1 and c > 1.5 * n / len(count):
                tip.append(f"{label} '{name}' carries {c}/{n} scenes — change shot size, subject or light on each return (MS-17)")
    return err, tip


def fill_lyrics(board, song):
    for s in board.get("scenes", []):
        a, b = s.get("audio_start_ms", 0), s.get("audio_end_ms", 0)
        held = [l["text"].strip() for l in song["lines"]
                if 2 * (min(l["end_ms"], b) - max(l["start_ms"], a)) >= l["end_ms"] - l["start_ms"]]
        s["lyrics"] = "\n".join(held)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("storyboard")
    parser.add_argument("--song", help="default: the storyboard's 'song' field, relative to the storyboard folder")
    parser.add_argument("--partial", action="store_true",
                        help="trial build of a few scenes: skip the whole-song span and consecutive-id checks")
    parser.add_argument("--fill-lyrics", action="store_true", help="write into each scene the lyric lines it holds at least half of")
    parser.add_argument("--max-s", type=float, default=15.0, help="the model's clip length cap in seconds (default 15)")
    args = parser.parse_args()
    root = os.path.dirname(os.path.abspath(args.storyboard))
    try:
        board = json.load(open(args.storyboard))
    except (OSError, json.JSONDecodeError) as exc:
        sys.exit(f"Cannot read the storyboard: {exc}")
    song_path = args.song or (os.path.join(root, board["song"]) if board.get("song") else None)
    song = load_song(song_path) if song_path and os.path.exists(song_path) else None
    if args.fill_lyrics and song:
        fill_lyrics(board, song)
        json.dump(board, open(args.storyboard, "w"), ensure_ascii=False, indent=2)
    err, tip = check(board, song, args.partial, args.max_s)
    n = len(board.get("scenes", []))
    total = sum((s.get("audio_end_ms", 0) - s.get("audio_start_ms", 0)) for s in board.get("scenes", [])) / 1000
    out = [f"# Storyboard check — {board.get('slug', '?')}", "",
           f"{n} scenes · span {total:.1f} s" + (f" / song {song['duration_ms'] / 1000:.1f} s" if song else " · (no song.json)"),
           "", f"## ERRORS ({len(err)})", *([f"- {e}" for e in err] or ["- none"]),
           "", f"## SUGGESTIONS ({len(tip)})", *([f"- {t}" for t in tip] or ["- none"])]
    text = "\n".join(out) + "\n"
    open(os.path.join(root, "storyboard-check.md"), "w").write(text)
    print(text)
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main()
