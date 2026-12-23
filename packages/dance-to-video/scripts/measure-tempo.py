"""Measure the BPM + eight-counts of a LOCAL choreography video. $0, no network. Run with the package venv python.

  $PY $S/measure-tempo.py <video> [--source auto|audio|motion] [--points <video>.pose.points.json] [--start <seconds>]
                    [--out <file.tempo.json>]

Two ways to measure:
  audio  : the video's audio (dancer dancing to an existing song) — mv-song-analysis/beats_and_sections.py (beat_this
           if a local checkpoint exists, otherwise librosa). ONLY used to learn the tempo of the moves; the MV's music
           is the user's input, never taken from the dance video.
  motion : silent video / music that does not match (stock) — bounce + hit pulse from the pose joint points (--points,
           written by pose.py) or frame differences. Labelled "estimated from motion"; downbeat unknown.
  auto   : loud enough audio ⇒ audio, otherwise ⇒ motion.
Eight-count split: packages/_shared/beat_grid. Writes `<video>.tempo.json` (or --out) — read by ingest-library.py.
Exit 0 done · 1 error.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _eight_count  # noqa: E402
import _paths  # noqa: E402
import _video  # noqa: E402

sys.path.append(_paths.SONG_SCRIPTS)


def from_audio(video):
    """(beats dict from the audio, None), or (None, reason)."""
    import beats_and_sections as N  # mv-song-analysis
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, "a.wav")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vn", "-ac", "1", "-ar", str(N.SR), wav],
                           capture_output=True, text=True)
        if r.returncode or not os.path.exists(wav):
            return None, "video has no audio"
        y, sr, dur = N.load_audio(wav)
        errors = N.check_file(y, dur)
        if errors:
            return None, errors
        beats = N.detect_beats(wav, y, sr)
    return {**beats, "source": "audio", "bpm": _eight_count.bpm_regression(beats["beats_ms"]) or beats["bpm_detected"]}, None


def from_motion(video, points_path):
    import numpy as np
    import _motion_tempo as C
    p = _video.probe(video)
    fps = float(p["fps"])
    env, coverage, method = None, 0.0, "frame-diff"
    if points_path and os.path.exists(points_path):
        with open(points_path, encoding="utf-8") as f:
            env, coverage = C.pose_signal(json.load(f)["frames"])
        method = "pose"
    if env is None or coverage < 0.5:
        gray = (k.mean(axis=2).astype(np.float32) for k in _video.read_frames(video, p["fps_str"], short_side=128))
        env, method = C.frame_signal(gray), "frame-diff"
    r = C.detect_beats(env, fps)
    return {**r, "source": "motion", "method": method, "pose_ratio": round(coverage, 3)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("--source", default="auto", choices=["auto", "audio", "motion"])
    parser.add_argument("--points", help="joint points written by pose.py (<video>.pose.points.json)")
    parser.add_argument("--start", type=float, help="second of the first '1' (set by a person) — overrides the machine-guessed downbeat")
    parser.add_argument("--out")
    o = parser.parse_args(argv)
    _paths.require_venv("librosa")
    if not os.path.isfile(o.video):
        print(f"ERROR: not found: {o.video}", file=sys.stderr)
        return 1
    beats, reason = (None, "motion chosen")
    if o.source in ("auto", "audio"):
        beats, reason = from_audio(o.video)
        if beats is None and o.source == "audio":
            print(f"ERROR: {reason} — try --source motion", file=sys.stderr)
            return 1
    if beats is None:
        beats = from_motion(o.video, o.points or os.path.splitext(o.video)[0] + ".pose.points.json")
    p = _video.probe(o.video)
    song = {"beats_ms": beats["beats_ms"], "downbeats_ms": beats["downbeats_ms"], "duration_ms": int(p["length_s"] * 1000),
            "downbeat_phase_reliable": beats["downbeat_phase_reliable"]}
    start = 0.0
    if o.start is not None:
        song, start = _eight_count.set_start(song, o.start)
    summary = _eight_count.summarize(song, from_s=start)
    summary.update({"video": os.path.abspath(o.video), "source": beats["source"], "bpm": beats["bpm"] or summary["bpm"],
               "details": {k: beats.get(k) for k in ("engine", "note", "method", "confidence", "pose_ratio") if k in beats},
               "beats_ms": song["beats_ms"], "downbeats_ms": song["downbeats_ms"]})
    if beats["source"] == "motion":
        summary["warnings"].insert(0, "ESTIMATED FROM MOTION (no matching music): the BPM may be ½ or ×2 the heard "
                                 "tempo — the library filter checks both tempos")
    out = o.out or os.path.splitext(o.video)[0] + ".tempo.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(f"BPM {summary['bpm']:g} ({beats['source']}{' / ' + beats.get('method', '') if beats.get('method') else ''}) · "
          f"{summary['n_phrases']} eight-counts from {summary['start_s']:.2f} s · length {summary['duration_s']:.1f} s → {out}")
    for c in summary["warnings"]:
        print("  ⚠", c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
