"""LISTEN-AND-COUNT to confirm the BPM — the BPM estimated from motion is weak (P1), so a person confirms it by ear
before an entry is used for a real song.

  python3 -I $S/listen-count.py watch <id | video> [--bpm 120] [--start 1.17] [--out out.mp4]
      → a preview with a click track (the '1' of each eight-count is higher) + a big 1–8 count on screen. The bounce
        lands on the click ⇒ BPM right; drifts over time ⇒ wrong BPM; constant offset ⇒ wrong '1' (--start).
  python3 -I $S/listen-count.py tap [--play <file>] [--compare-bpm 120] [--id <id>]   # press Enter on each beat, 'q' + Enter stops
  python3 -I $S/listen-count.py tap --taps "0.52,1.01,1.53,2.02,…"                # existing tap times (seconds)
      → regression BPM + '1' + jitter; prints the `library.py set-tempo <id> --bpm … --start …` command for a PERSON
        to run.
$0, standard library + ffmpeg (ffplay with --play). Never writes the library itself. Exit 0 · 1 error.
"""
import argparse
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _tap_tempo as tap_tempo  # noqa: E402
import _paths  # noqa: E402
import _library as lib  # noqa: E402
from comparison_layout import find_font  # noqa: E402  (packages/_shared, via _paths)
import text_overlay  # noqa: E402  (drawtext, or number images + overlay)


def show(o):
    meta_dir, files_dir = _paths.library(o.library)
    entry = {m["id"]: m for m in lib.read(meta_dir)}.get(o.source)
    video = os.path.join(files_dir, f"{o.source}.depth.mp4") if entry else o.source
    if not os.path.exists(video):
        raise SystemExit(f"not found: {video}")
    bpm = o.bpm or (entry or {}).get("bpm")
    start = o.start if o.start is not None else ((entry or {}).get("eight_count") or {}).get("start_s", 0.0)
    if not bpm:
        raise SystemExit("--bpm is required")
    out = o.out or os.path.splitext(video)[0] + f".count-{bpm:g}.mp4"
    p = 60.0 / bpm
    f = find_font()
    extra = []
    if text_overlay.text_mode() == "drawtext":
        ff = f"fontfile='{text_overlay.escape(f)}':" if f else ""
        counter = f"%{{eif\\:mod(floor((t-{start:.4f})/{p:.6f})\\,8)+1\\:d}}"
        graph = (f"[0:v]drawtext={ff}text='{counter}':fontsize=h/5:fontcolor=yellow:borderw=6:x=(w-text_w)/2:y=h/20:"
              f"enable='gte(t,{start:.4f})',drawtext={ff}text='{bpm:g} BPM':fontsize=h/18:fontcolor=white:"
              f"x=20:y=h-text_h-20[v0]")
        cur = "v0"
    else:  # no drawtext: 8 number images, each shown only during its beat (enable), + a BPM label
        vw, vh = (int(x) for x in subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of",
             "csv=p=0:s=x", video], capture_output=True, text=True, check=True).stdout.strip().split("x")[:2])
        box = (0, vh // 20, vw, vh // 5)
        labels = [{"txt": str(k + 1), "size": vh // 5, "color": "yellow", "box": box,
                "enable": f"gte(t,{start:.4f})*eq(mod(floor((t-{start:.4f})/{p:.6f}),8),{k})"} for k in range(8)]
        labels.append({"txt": f"{bpm:g} BPM", "size": vh // 18, "color": "white", "x": 20, "y": vh - vh // 18 - 20})
        tmp = os.path.join(os.path.dirname(os.path.abspath(out)), ".labels-count")
        os.makedirs(tmp, exist_ok=True)
        extra, fc, cur = text_overlay.text_filter("0:v", labels, tmp, 2, out="d", font=f)
        graph = ";".join(fc) if fc else "[0:v]null[v0]"
        cur = cur if fc else "v0"
    length = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                video], capture_output=True, text=True, check=True).stdout.strip())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-f", "lavfi", "-i",
                    f"aevalsrc='{tap_tempo.click_expr(bpm, start)}':s=44100:d={length:.3f}", *extra, "-filter_complex", graph,
                    "-map", f"[{cur}]",
                    "-map", "1:a", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    "-movflags", "+faststart", out], check=True)
    print(f"→ {out}  ({bpm:g} BPM, '1' at {start:.3f} s) — watch: does the bounce land on the click? drifts ⇒ tap; constant offset ⇒ --start")
    return 0


def beat_set(o):
    if o.taps:
        taps = [float(x) for x in o.taps.replace(" ", "").split(",") if x]
    else:
        player = None
        if o.play and shutil.which("ffplay"):
            player = subprocess.Popen(["ffplay", "-autoexit", "-loglevel", "quiet", o.play])
        print("Press Enter on every beat (≥ 16 taps recommended). 'q' + Enter to stop.")
        t0, taps = time.monotonic(), []
        try:
            while True:
                s = input()
                if s.strip().lower() == "q":
                    break
                taps.append(time.monotonic() - t0)
        except EOFError:
            pass
        finally:
            if player:
                player.terminate()
    result = tap_tempo.bpm_from_taps(taps, o.compare_bpm)
    print(f"BPM {result['bpm']} · '1' ≈ {result['start_s']} s (from when tapping/playback started) · jitter {result['offset_ms']} ms · "
          f"{result['n']} taps ({result['dropped']} dropped)")
    if result["hint"]:
        print("  ⚠", result["hint"])
    if result["offset_ms"] > 60:
        print("  ⚠ taps are uneven (> 60 ms) — tap again, or listen to the `watch` preview and adjust by hand")
    if o.id:
        print(f"Confirm (a person runs): python3 -I $S/library.py set-tempo {o.id} --bpm {result['bpm']} "
              f"[--start <second of the '1' in the video — check with `listen-count.py watch {o.id} --bpm {result['bpm']}`>]")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("watch"); a.add_argument("source"); a.add_argument("--bpm", type=float)
    a.add_argument("--start", type=float); a.add_argument("--out"); a.add_argument("--library")
    b = sub.add_parser("tap"); b.add_argument("--taps"); b.add_argument("--play")
    b.add_argument("--compare-bpm", type=float); b.add_argument("--id")
    o = parser.parse_args(argv)
    try:
        return show(o) if o.cmd == "watch" else beat_set(o)
    except (ValueError, subprocess.CalledProcessError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
