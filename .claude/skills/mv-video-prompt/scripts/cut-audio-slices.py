#!/usr/bin/env python3
"""Cut the song slices sent to the model for singing scenes, OPENING AT THE VOCAL ENTRY ($0, ffmpeg).

  python3 -I cut-audio-slices.py <project_dir> [--scenes S01,S03] [--audio audio/song.mp3] [--edge vocal|scene] [--dry-run]

Slice edge (R5 section 7, recipe NG5-01 — `_vocal_slice.py`): a singing scene with >= 0.15 s without vocals at the
start => the slice opens 50 ms before the vocal entry (`vocal_activity` in song.json; no stem => the first word of
`lyric_lines`). The SCENE edge stays put: the pre-vocal gap is the clip's first frame held still in the edit. `--edge`
defaults to `vocal` when the board is `minimax-h3*` (measured on H3), `scene` for other models (Seedance not
measured). `--dry-run`: print the table only, write nothing.

Format:
- WAV `pcm_s16le`, `.wav` extension.
- As long as the CLIP, not the window: ceil seconds, clamped to 4–15, cap 15.15 s — a slice cut to the window makes the
  model invent the clip's tail.
- Singing scenes take the MIX (whole song), not the vocal stem.

Writes `clips/audio/<id>.wav` + `clips/audio/slices.json` (slice edge per scene — build-video-prompts.py shifts the shot
marks, make-edl.py and measure-lipsync-offset.py place clips from this record). Then `cremi upload clips/audio/<id>.wav
--json` (free) gives the URL for `--audio`.
"""
import argparse
import datetime
import glob
import json
import os
import subprocess
import sys
for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)  # -I drops the script folder from sys.path
import _vocal_slice as L  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("project_dir")
    parser.add_argument("--scenes", type=lambda x: [c for c in x.split(",") if c],
                    help="default: every scene with performance=lipsync")
    parser.add_argument("--audio", help="source song in the project (default audio/*.mp3|wav, song.*)")
    parser.add_argument("--edge", choices=("vocal", "scene"),
                    help="slice edge: at the vocal entry (default for H3) / at the scene edge")
    parser.add_argument("--dry-run", action="store_true", help="print the slice-edge table only; no cutting, no slices.json")
    o = parser.parse_args()
    D = o.project_dir
    sb = json.load(open(os.path.join(D, "storyboard.json"), encoding="utf-8"))
    try:
        song = json.load(open(os.path.join(D, sb.get("song") or "song.json"), encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        song = {}
    model = sb.get("video_model", "minimax-h3")
    edge = o.edge or ("vocal" if model.startswith("minimax-h3") else "scene")
    if edge == "vocal" and not (song.get("vocal_activity") or song.get("lyric_lines")):
        print("  ! song.json has no vocal_activity / lyric_lines — slices cut at the scene edge")
    src = o.audio or next((os.path.relpath(h, D) for pat in ("audio/*.wav", "audio/*.mp3", "song.wav", "song.mp3", "*.mp3")
                           for h in sorted(glob.glob(os.path.join(D, pat)))), None)
    if not src:
        sys.exit("no song file found — pass --audio")
    scenes = [s for s in sb["scenes"] if (s["id"] in o.scenes if o.scenes else s.get("performance") == "lipsync")]
    if not scenes:
        sys.exit("no singing scenes (storyboard performance=lipsync) — pick them with --scenes")
    os.makedirs(os.path.join(D, "clips", "audio"), exist_ok=True)
    slices, ts = L.read_slices(D), datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"slice edge: {'at the vocal entry (R5 section 7, NG5-01)' if edge == 'vocal' else 'scene edge'} · model {model}")
    print(f"{'scene':5} {'old edge ms':>11} {'new edge ms':>11} {'vocals in ms':>12} {'hold s':>7} {'slice s':>7}  notes")
    for s in scenes:
        r = L.slice_for_scene(s, song if edge == "vocal" else {})
        out = os.path.join("clips", "audio", f"{s['id']}.wav")
        note = []
        if r["hold_s"] > L.MAX_HOLD_S:
            note.append(f"holding the frame {r['hold_s']:.2f} s > {L.MAX_HOLD_S} s will look frozen — move the scene edge "
                        "in the storyboard")
        for p0, p1 in r["mid_silence"]:
            note.append(f"silence {(p1 - p0) / 1000:.1f} s, then vocals again at {p1} ms — the mouth may open early there "
                        "(measure-lipsync-offset.py measures it)")
        old = slices.get(s["id"]) or {}
        unchanged = (old.get("start_ms"), old.get("dur_s")) == (r["start_ms"], r["dur_s"]) and os.path.exists(os.path.join(D, out))
        if not o.dry_run and not unchanged:  # re-cutting at the same edge keeps the file (the edit compares clip time to slice time)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{r['start_ms'] / 1000:.3f}", "-i", os.path.join(D, src),
                            "-t", f"{r['dur_s']:.3f}", "-vn", "-c:a", "pcm_s16le", os.path.join(D, out)], check=True)
            slices[s["id"]] = dict({k: v for k, v in r.items() if k != "mid_silence"}, wav=out, audio=src, cut_at=ts)
        on = r["vocal_start_ms"]
        print(f"{s['id']:5} {r['scene_ms']:>11} {r['start_ms']:>11} {on if on is not None else '—':>12} {r['hold_s']:>7.3f} "
              f"{r['dur_s']:>7.0f}  " + ("; ".join(note) or ("file unchanged" if unchanged else "")))
    if o.dry_run:
        return
    json.dump(slices, open(os.path.join(D, L.SLICES_JSON), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"wrote {L.SLICES_JSON} · next: cremi upload clips/audio/<id>.wav --json -> --audio of build-video-prompts.py "
          "(the script shifts the shot marks to the slice edge)")


if __name__ == "__main__":
    main()
