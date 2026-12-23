"""Measure the lip-sync offset of each clip and write the compensation into the manifest + EDL ($0, local) — a SAFETY NET
after the audio slice already starts at the vocal entry (cut-audio-slices.py, R5 item 7 / NG5-01): only clips still off
by more than the threshold are compensated.

  .venv/bin/python -I .claude/skills/mv-edit/scripts/measure-lipsync-offset.py <project> [--scenes S01,S03] [--audio audio/song.mp3]
                                                                        [--threshold 80] [--no-write]

R5 method (research measurement, 2026-11-26): per-frame lip gap (YuNet + MediaPipe FaceLandmarker) against the vocals of
the ORIGINAL SONG from the edge of the slice the clip was generated from (`clips/audio/slices.json`; else `audio_start_ms`)
(HDemucs, same function as mv-song-analysis), cross-correlation ±1 s in 10 ms steps, phrase scale.
POSITIVE = mouth AHEAD of the sound ⇒ compensation = delay the picture by that much. Compensate only when readable AND
|offset| ≥ --threshold (80 ms: above the p25–p75 band of AI clips and of real singers −8…+60 ms, below the 125 ms
mouth-early limit of ITU-R BT.1359). Readability limits (R5) and reference measurements: mv-edit/SKILL.md step 2b.

Writes: one `manifest.jsonl` line per scene `{"id", "lipsync_offset": {...}}` (no `status`, the clip state does not
change); `edit/edl.json` (when it exists) — `segments[].lipsync_comp_ms` = picture delay in ms. `make-edl.py` reads this
number back when it builds a new EDL.
"""
import argparse
import datetime
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)  # -I drops the script folder from sys.path
import numpy as np  # noqa: E402

import _lipsync_offset_math as T  # noqa: E402

sys.path.insert(0, os.path.join(HERE, "..", "..", "mv-video-prompt", "scripts"))
from _vocal_slice import clip_slice  # noqa: E402

MIN_FACE_SHARE, MIN_FACE_H, MIN_VOICED, MIN_GAP_SD, MIN_R, MAX_P = 0.80, 0.10, 0.30, 0.01, 0.40, 0.05
METHOD = "YuNet+FaceLandmarker lip gap / HDemucs vocals of the original song, ccf ±1 s phrase scale (R5)"


def ffprobe(p, *args):
    return subprocess.run(["ffprobe", "-v", "error", *args, "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip()


def dur(p):
    return float(ffprobe(p, "-show_entries", "format=duration") or 0)


def v_start(p):
    try:
        return float(ffprobe(p, "-select_streams", "v:0", "-show_entries", "stream=start_time"))
    except ValueError:
        return 0.0


def find_audio(D, edl):
    if edl and edl.get("audio"):
        return edl["audio"]
    for pat in ("song.wav", "song.mp3", "song.m4a", "song/*.wav", "audio/*.mp3", "audio/*.wav", "*.mp3"):
        hit = sorted(h for h in glob.glob(os.path.join(D, pat)) if not h.endswith("vocals.wav"))
        if hit:
            return os.path.relpath(hit[0], D)
    sys.exit("no song file found — pass --audio")


def has_audio(p):
    return bool(ffprobe(p, "-select_streams", "a:0", "-show_entries", "stream=index"))


def envelope(wav):
    """RMS every 10 ms of a separated vocals file."""
    import soundfile as sf
    a, sr = sf.read(wav, dtype="float32", always_2d=True)
    x, hop = a.mean(1), int(sr * T.HOP)
    n = len(x) // hop
    return np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(1))


def separate(D, src, name, reuse=()):
    """Separated vocals of `src` (the song or a clip's audio): reuse an existing file of the same length
    (song/vocals.wav from mv-song-analysis), else HDemucs once — same function as mv-song-analysis — kept in
    edit/.lipsync/<name>.wav."""
    cache = os.path.join(D, "edit", ".lipsync", f"{name}.wav")
    key = {"src": os.path.relpath(src, D), "bytes": os.path.getsize(src)}
    cands = list(reuse)
    if os.path.exists(cache + ".json") and json.load(open(cache + ".json")) == key:
        cands.insert(0, cache)
    want = dur(src)
    voc = next((c for c in cands if os.path.exists(c) and abs(dur(c) - want) < 0.1), None)
    if not voc:
        sys.path.insert(0, os.path.join(HERE, "..", "..", "mv-song-analysis", "scripts"))
        import vocals_and_lyrics as VL
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        print(f"separating vocals {key['src']} ({want:.0f} s, HDemucs CPU)…", flush=True)
        VL.separate_vocals(VL.ffmpeg_wav(src, cache[:-4] + "-mix.wav", 44100, 2), cache)
        os.remove(cache[:-4] + "-mix.wav")
        json.dump(key, open(cache + ".json", "w"))
        voc = cache
    return envelope(voc), os.path.relpath(voc, D)


def measure_scene(D, s, clip, env, edge_ms):
    """Measure on the part of the clip that is USED in the edit (from the slice edge `edge_ms` to the end of the scene
    window), against the song's vocals from the slice edge. A clip whose audio matches the song (≤ 1 frame, r ≥ 0.5 — the
    clip carries the slice it was sent, R5: 0 ms) is averaged with vocals separated from the clip's own audio.
    The whole-clip measurement (`whole_clip_*`, as R5 measured raw clips) is for comparison only: the tail that the
    edit cuts off can be off by a very different amount (S02 2026-11-26: window ~+90 ms, whole clip +449 ms — the tail
    opens the mouth early for the first word of the next scene; compensating 449 made the mouth 418 ms late)."""
    from _mouth import read_clip
    gap, fh, fps = read_clip(clip)
    start = edge_ms / 1000
    full = min(len(gap) / fps, len(env) * T.HOP - start)
    n = int(min(full, (s["audio_end_ms"] - edge_ms) / 1000) / T.HOP)
    nf = int(full / T.HOP)
    mf, vf = T.mouth_on_grid(gap, fps, v_start(clip), nf), T.env_on_grid(env, start, nf)
    m, v = mf[:n], vf[:n]
    vs, vsf, row = [v], [vf], {}
    if has_audio(clip):
        ce, _ = separate(D, clip, s["id"])
        vc = T.env_on_grid(ce, 0.0, nf)
        lag, r, _e = T.peak(T.ccf(T.demean(vc), T.demean(vf)))
        row.update(clip_audio_vs_song_ms=lag, clip_audio_r=r)
        if lag is not None and abs(lag) <= 1000 / fps and r >= 0.5:
            vs.append(vc[:n])
            vsf.append(vc)
    ok = ~np.isnan(gap)
    seen = ok.any()
    row.update(frames=len(gap), face_seen=round(float(ok.mean()), 2) if len(gap) else 0.0, n_vocal_sources=len(vs),
               face_h=round(float(np.nanmedian(fh)), 3) if seen else 0.0,
               mouth_sd=round(float(np.nanstd(gap)), 4) if seen else 0.0,
               voiced=round(float(np.nanmean(v > 0.12 * np.percentile(env, 95))), 2), window_s=round(n * T.HOP, 2))
    # The null test for p needs enough OTHER vocal stretches: a song < 4 windows long (a 30 s chorus excerpt) makes the
    # "other" stretches the same chorus line repeated — not a wrong voice (2026-11-26: S01 r 0.56 got p 0.09 that way).
    # Then p = None, as for the R5 raw-clip group.
    row.update(T.measure(m, vs, env if len(env) >= 4 * n else None, start))
    whole = T.measure(mf, vsf)
    row.update(whole_clip_s=round(nf * T.HOP, 2), whole_clip_ms=whole["phrase_ms"], whole_clip_r=whole["phrase_r"])
    why = []
    if row["face_seen"] < MIN_FACE_SHARE:
        why.append(f"face seen in only {row['face_seen']:.0%} of frames")
    if row["face_h"] < MIN_FACE_H:
        why.append(f"face small ({row['face_h']:.0%} of frame height)")
    if row["voiced"] < MIN_VOICED:
        why.append(f"little vocals ({row['voiced']:.0%} of the window)")
    if row["mouth_sd"] < MIN_GAP_SD:
        why.append("mouth barely moves")
    if row["phrase_r"] is None or row["phrase_r"] < MIN_R:
        why.append(f"peak r {row['phrase_r']} < {MIN_R}")
    why += [f"p {row['phrase_p']} > {MAX_P} (other vocal stretches match as well)"] \
        if (row.get("phrase_p") or 0) > MAX_P else []
    why += ["peak stuck at the ±1 s edge"] if row["phrase_edge"] else []
    if "clip_audio_vs_song_ms" in row and len(vs) == 1:
        why.append(f"clip audio is {row['clip_audio_vs_song_ms']} ms off the song (r {row['clip_audio_r']}) — "
                   "measured against the song only")
    row["readable"] = not [w for w in why if not w.startswith("clip audio")]
    row["reason"] = "; ".join(why) or None
    return row


def main():
    ap = argparse.ArgumentParser(description="Measure the lip-sync offset of each lip-sync clip ($0, local).")
    ap.add_argument("project")
    ap.add_argument("--scenes", type=lambda x: [c for c in x.split(",") if c],
                    help="default: every scene with performance=lipsync")
    ap.add_argument("--audio", help="original song inside the project (default: edit/edl.json `audio`, then audio/*.mp3)")
    ap.add_argument("--threshold", type=float, default=80.0, help="ms; |offset| below it is not compensated")
    ap.add_argument("--no-write", action="store_true", help="print only, do not write manifest/EDL")
    o = ap.parse_args()
    D = o.project
    sb = json.load(open(os.path.join(D, "storyboard.json")))
    edl_p = os.path.join(D, "edit", "edl.json")
    edl = json.load(open(edl_p)) if os.path.exists(edl_p) else None
    scenes = [s for s in sb["scenes"] if (s["id"] in o.scenes if o.scenes else s.get("performance") == "lipsync")]
    if not scenes:
        sys.exit("no lip-sync scenes (storyboard performance=lipsync) — pick them with --scenes")
    audio = o.audio or find_audio(D, edl)
    env, voc = separate(D, os.path.join(D, audio), "song", [os.path.join(D, "song", "vocals.wav")])
    results = {}
    print(f"{'scene':5} {'offset ms':>9} {'r':>5} {'p':>6}  {'comp ms':>7}  {'whole clip ms':>13}  note")
    for s in scenes:
        clip = os.path.join(D, "clips", f"{s['id']}.mp4")
        if not os.path.exists(clip):
            print(f"{s['id']:5} {'—':>9}  no clip yet")
            continue
        edge, w = clip_slice(D, s)
        if w:
            print("  !", w)
        r = measure_scene(D, s, clip, env, edge)
        comp = r["phrase_ms"] if r["readable"] and abs(r["phrase_ms"]) >= o.threshold else 0.0
        r.update(comp_ms=comp, threshold_ms=o.threshold, audio=audio, vocals_file=voc, method=METHOD,
                 clip=os.path.relpath(clip, D), clip_bytes=os.path.getsize(clip),
                 audio_start_ms=s["audio_start_ms"], slice_start_ms=edge)
        results[s["id"]] = r
        note = r["reason"] or ("below threshold, not compensated" if not comp else
                               ("delay picture" if comp > 0 else "advance picture"))
        print(f"{s['id']:5} {r['phrase_ms'] if r['phrase_ms'] is not None else '—':>9} {r['phrase_r'] or '—':>5} "
              f"{r.get('phrase_p') if r.get('phrase_p') is not None else '—':>6}  {comp:>7.0f}  "
              f"{r['whole_clip_ms']:>13}  {note}")
    if o.no_write or not results:
        return
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(os.path.join(D, "manifest.jsonl"), "a") as f:
        for k, r in results.items():
            f.write(json.dumps({"ts": ts, "id": k, "lipsync_offset": r}, ensure_ascii=False) + "\n")
    if edl:
        for seg in edl["segments"]:
            if seg["id"] in results:
                seg["lipsync_comp_ms"] = round(results[seg["id"]]["comp_ms"])
                if seg.get("in", 0) < 0:  # old EDL (0.2.1) delayed the picture by a fixed negative "in": use the measurement
                    print(f"  {seg['id']}: dropped the old \"in\": {seg['in']}, picture delayed by the measurement")
                    seg["in"] = 0.0
        json.dump(edl, open(edl_p, "w"), indent=1, ensure_ascii=False)
    print(f"wrote manifest.jsonl ({len(results)} lipsync_offset lines)" + (" + edit/edl.json lipsync_comp_ms" if edl else
          " — no edit/edl.json yet: make-edl.py will read the numbers from the manifest"))
    if any(not r["readable"] for r in results.values()):
        print("  ! unreadable scenes are not compensated — check the frame sheet around phrase starts after a silence "
              "by eye")


if __name__ == "__main__":
    main()
