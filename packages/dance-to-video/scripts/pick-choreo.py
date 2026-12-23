"""Use case 3 — NO CHOREOGRAPHY: pick existing choreography from the library for the user's NEW song and join it
into one depth (or pose) video at the song's tempo, cut on eight-count boundaries. $0, standard library + ffmpeg, no
network.

  python3 -I $S/pick-choreo.py (--bpm 128 | --song mv/<slug>/song.json) (--seconds-needed 30 | --phrases-needed 8) \
      [--dancers 1] [--energy 3-5] [--styles hiphop,street] [--max-difficulty 4] [--tolerance-pct 4] \
      [--max-segments 6] [--type depth|pose] [--out plan.json] [--render out.mp4 [--fps 24] [--frame-size 1280x720]]

Tempo matching includes half / double (a 64 BPM entry for a 128 song); playback speed of each segment = song bpm /
converted bpm (default tolerance ±4 % ⇒ moves are ≤ 4 % faster/slower). The music is the user's: the joined video has
NO audio. Placing the joined video on the song's beat grid (4×8 blocks, previs): dance-script.py. Seams cross-fade over
`--soft-join` beats, centred on the beat. Exit 0 enough · 2 phrases missing · 1 error.
"""
import argparse
import json
import math
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402
import _choreo_filter as L  # noqa: E402
import _soft_join as soft_join  # noqa: E402
import _library as lib  # noqa: E402
import _workflow_source as workflow_source  # noqa: E402  (scripts/, via _paths)
import beat_grid  # noqa: E402  (packages/_shared, via _paths)


def bpm_from_song(p):
    with open(p, encoding="utf-8") as f:
        song = json.load(f)
    return round(60.0 / beat_grid.read_grid(song).period, 2)


def render(join_plan, files, kind, out, fps, frame_size, soft_join_beats=0.5):
    """Silent joined video at the song's tempo; seams cross-fade over `soft_join_beats` beats, centred on the join
    beat (_soft_join)."""
    w, h = (int(x) for x in frame_size.split("x"))
    plan = soft_join.xfade_plan(join_plan["segments"], join_plan["song_bpm"], soft_join_beats, fps)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for d in plan["segments"]:
        src = os.path.join(files, f"{d['id']}.{kind}.mp4")
        if not os.path.exists(src):
            raise ValueError(f"missing {src} — the library's {kind} video is not on this machine yet: rebuild it with "
                             f"library.py download {d['id']} then ingest-library.py {d['id']} (README §Library)")
        cmd += ["-ss", f"{d['cut_t0']:.3f}", "-to", f"{d['cut_t1']:.3f}", "-i", src]
    cmd += ["-filter_complex", soft_join.filter_graph(plan, fps, w, h), "-map", "[out]", "-an", "-t", f"{join_plan['length_s']:.3f}",
            "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(fps), "-movflags", "+faststart",
            "-metadata", f"comment={workflow_source.source_string(join_plan['workflow'])}", out]
    subprocess.run(cmd, check=True)
    return plan["joins"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--bpm", type=float); g.add_argument("--song")
    c = parser.add_mutually_exclusive_group(required=True)
    c.add_argument("--seconds-needed", type=float); c.add_argument("--phrases-needed", type=int)
    parser.add_argument("--dancers", type=int); parser.add_argument("--energy"); parser.add_argument("--styles")
    parser.add_argument("--max-difficulty", type=int); parser.add_argument("--tolerance-pct", type=float, default=4.0)
    parser.add_argument("--max-segments", type=int, default=6)
    parser.add_argument("--type", dest="kind", default="depth", choices=["depth", "pose"])
    parser.add_argument("--out"); parser.add_argument("--render"); parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--frame-size", default="1280x720"); parser.add_argument("--library")
    parser.add_argument("--soft-join", type=float, default=0.5, help="beats of cross-fade at each seam (0 = hard cut)")
    o = parser.parse_args(argv)
    meta, files = _paths.library(o.library)
    bpm = o.bpm or bpm_from_song(o.song)
    phrases = o.phrases_needed or max(1, math.ceil(o.seconds_needed / (8 * 60.0 / bpm) - 1e-6))
    energy = tuple(int(x) for x in (o.energy.split("-") * 2)[:2]) if o.energy else None
    candidates = L.find(lib.read(meta), bpm=bpm, tolerance_pct=o.tolerance_pct, dancers=o.dancers, energy=energy,
               styles=[x for x in (o.styles or "").split(",") if x], max_difficulty=o.max_difficulty)
    plan = L.join_plan(candidates, bpm, phrases, o.max_segments)
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "VERSION"), encoding="utf-8") as f:
        package_version = f.read().strip()
    plan.update({"song_bpm": bpm, "phrases_needed": phrases, "kind": o.kind, "candidates": len(candidates),
               "workflow": {**workflow_source.source_info(_paths.ROOT), "package": _paths.PACKAGE_NAME, "package_version": package_version}})
    print(f"song {bpm:g} BPM · needs {phrases} eight-counts ({phrases * 480 / bpm:.1f} s) · {len(candidates)} matching "
          f"entries · {len(plan['segments'])} segments, covering {plan['n_phrases']}/{phrases} phrases")
    for d in plan["segments"]:
        print(f"  {d['out_t0']:6.2f}–{d['out_t1']:6.2f}s  {d['id']:24} clip {d['t0']:.2f}–{d['t1']:.2f}s  "
              f"×{d['factor']:g} speed {d['speed']:g}  {d['n_phrases']} phrases")
    for x in plan["warnings"]:
        print("  ⚠", x)
    for p in (o.render, o.out):
        if p and os.path.dirname(p):
            os.makedirs(os.path.dirname(p), exist_ok=True)
    if o.render and plan["segments"]:
        try:
            joins = render(plan, files, o.kind, o.render, o.fps, o.frame_size, o.soft_join)
        except (ValueError, subprocess.CalledProcessError) as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1
        plan.update({"video": o.render, "joins": joins})
        print(f"→ {o.render} ({plan['length_s']:.2f} s, {o.fps} fps, no audio; "
              f"{sum(1 for n in joins if n['d'] > 0)}/{len(joins)} seams cross-faded on the beat)")
    if o.out:
        with open(o.out, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=1)
    return 0 if not plan["missing"] else 2


if __name__ == "__main__":
    sys.exit(main())
