"""Edge of the audio slice sent to the model for a singing scene: it starts AT THE VOCAL ENTRY, not at the scene edge
inside a silence ($0, reads song.json only). Shared by cut-audio-slices.py, build-video-prompts.py (mv-video-prompt),
make-edl.py, measure-lipsync-offset.py (mv-edit) and check-storyboard.py (mv-storyboard).

Source: R5 section 7 (A/B on H3, 2026-11-26), recipe NG5-01. The H3 model opens the
mouth 0.4–0.9 s before the vocals whenever the vocals enter after a silence at the start of the slice; a slice that
starts right at the vocal entry removes the early mouth (test scene T1 +756/+768 -> -57/-393 ms, T2 = S02 of the
dry run +476 -> +71 ms). `<d>` and mp3 instead of WAV make no difference (-10/-7, -13/-5 ms); timestamps in the
prompt, trimming the lead-in and a 20-step graph do not fix it. Measured on H3; Seedance NOT MEASURED.

The SCENE edge (the cut, already on the beat) stays put — only the SLICE/CLIP edge moves to the vocal entry. The gap
[scene edge -> slice edge] is a non-singing shot that is not rendered separately and gets no audio: the edit holds the
clip's own first frame (`make-edl.py` writes `slice`, `assemble-mv.py` pads). The cut slices are recorded in
`clips/audio/slices.json`; edit and measurement trust only that record and never recompute it.
"""
import json
import math
import os

LEAD_MS = 50          # the slice opens 50 ms before the vocal entry (A/B: vocals enter ~0.05 s into the slice; R5: <= 0.1 s)
MIN_GAP_MS = 150      # a pre-vocal gap < 0.15 s is left alone (R5: such clips measured about +20 ms)
MAX_HOLD_S = 0.75   # holding the first frame longer than this reads as a freeze (≈ the slow start of AI clips we already drop, NG2-07)
MID_SILENCE_MS = 500  # a silence >= 0.5 s inside the slice and then vocals again: the early mouth repeats (R5 T2 seed B: 1.5 s silence at ~7.2 s)
MIN_S, MAX_S, REF_MAX_MS = 4, 15, 15_150  # clip window for `--audio` (`cremi video --help`)
SLICES_JSON = os.path.join("clips", "audio", "slices.json")


def vocal_entry(song, a, b):
    """(ms, source) of the first vocals in [a, b). `vocal_activity` (stem, threshold p95 - 25 dB) wins: CTC places words
    ~0.15 s late (S02 of the dry run: vocal region 13 078, the word «Holding» 13 243; R5 measured the vocal entry at
    0.60 s = 13 092). A vocal region covering the scene edge => vocals from the edge on (returns `a`). No stem => the
    first word of `lyric_lines`."""
    act = song.get("vocal_activity") or []
    if act:
        hit = next((sp for sp in act if sp["end_ms"] > a and sp["start_ms"] < b), None)
        return (max(hit["start_ms"], a), "vocal_activity") if hit else (None, "vocal_activity")
    starts = [w["start_ms"] for ln in song.get("lyric_lines") or [] for w in (ln.get("words") or [ln])
              if a <= w["start_ms"] < b]
    return (min(starts), "lyric_lines") if starts else (None, "")


def clip_s(ms):
    """Whole clip seconds for a slice `ms` long (ceil, clamped to 4–15)."""
    return max(MIN_S, min(MAX_S, math.ceil(ms / 1000.0)))


def slice_for_scene(scene, song, lead_ms=LEAD_MS):
    """Slice edge for one singing scene. `hold_s` = seconds of held frame in the edit; `mid_silence` = silences >= 0.5 s
    inside the slice after which the vocals come back (a hint, not fixed here: split the scene in the storyboard)."""
    a, b = scene["audio_start_ms"], scene["audio_end_ms"]
    on, source = vocal_entry(song or {}, a, b)
    start = max(a, on - lead_ms) if on is not None and on - a >= MIN_GAP_MS else a
    silences = [(p["start_ms"], p["end_ms"]) for p in (song or {}).get("vocal_pauses") or []
                if p["end_ms"] - p["start_ms"] >= MID_SILENCE_MS and start < p["start_ms"] and p["end_ms"] < b]
    return {"scene_ms": a, "start_ms": int(start), "vocal_start_ms": on, "source": source,
            "dur_s": min(clip_s(b - start) * 1000, REF_MAX_MS) / 1000, "hold_s": round((start - a) / 1000, 3),
            "mid_silence": silences}


def scene_from_slice(scene, start_ms, min_shot_s=0.5):
    """Copy of the scene timed from the slice edge: `audio_start_ms` = slice edge, shots shifted back (the cut points
    inside the clip keep their exact second in the song, so they stay on the beat). A shot left with < `min_shot_s`
    after the slice edge => ValueError (that shot sits in the pre-vocal gap: re-split it in the storyboard)."""
    off = (start_ms - scene["audio_start_ms"]) / 1000
    if off <= 0:
        return scene
    shots = []
    for i, sh in enumerate(scene["shots"], 1):
        st, en = max(0.0, sh["start"] - off), sh["end"] - off
        if en - st < min_shot_s:
            raise ValueError(f"shot {i} has only {max(0.0, en - st):.2f} s left after the slice edge {start_ms} ms "
                             "(vocal entry) — move the shot marks or the scene edge in the storyboard (NG5-01)")
        shots.append(dict(sh, start=round(st, 3), end=round(en, 3)))
    return dict(scene, audio_start_ms=start_ms, shots=shots)


def read_slices(project_dir):
    p = os.path.join(project_dir, SLICES_JSON)
    try:
        return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def clip_slice(project_dir, scene, slices=None):
    """(ms of the slice edge `clips/<id>.mp4` was generated from, warning). No record, or a clip generated BEFORE the
    slice was cut (an old clip cut at the scene edge) => the scene edge. Edit and measurement read this function and
    never recompute from song.json."""
    sid, a = scene["id"], scene["audio_start_ms"]
    r = (read_slices(project_dir) if slices is None else slices).get(sid)
    if not r or r["start_ms"] <= r["scene_ms"]:
        return a, None
    if r["scene_ms"] != a:
        return a, f"{sid}: scene edge changed ({r['scene_ms']} -> {a} ms) after the slice was cut — re-cut with cut-audio-slices.py"
    clip, wav = os.path.join(project_dir, "clips", f"{sid}.mp4"), os.path.join(project_dir, r["wav"])
    if os.path.exists(clip) and os.path.exists(wav) and os.path.getmtime(clip) < os.path.getmtime(wav):
        return a, (f"{sid}: clip generated before slice {r['wav']} — treating the clip as opening at the scene edge; "
                   "render again to use the slice that opens at the vocal entry")
    return r["start_ms"], None
