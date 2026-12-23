"""FAKE data to try the package at 0 credits, no network: a 124 BPM beat video built with ffmpeg + a 5-entry sample
library.

  python3 -I $S/make-test-data.py mv/dance-test [--bpm 124] [--length 20]

Writes:
  <folder>/beat-<bpm>.mp4   testsrc2 1280×720 @ 30000/1001 fps (odd fps, like a phone) + drums: a kick on every beat,
                            a high click on beat 1 of each bar; first beat at 0.5 s (fake "5-6-7-8" lead-in silence)
  <folder>/library/         5-entry sample library (all 3 source kinds, tempo ½ / ×1 / ×2 of 124) — FAKE example.com links
The real library (packages/dance-to-video/library + mv/_dance-library) is not touched.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _library as lib  # noqa: E402

FIRST_BEAT = 0.5


def make_video(out, bpm, length):
    p = 60.0 / bpm
    phase_expr = f"mod(t-{FIRST_BEAT},{p:.6f})"
    beat_idx = f"floor((t-{FIRST_BEAT})/{p:.6f})"
    kick = f"sin(2*PI*55*t)*exp(-25*{phase_expr})"
    click = f"if(eq(mod({beat_idx},4),0),0.8,0.25)*sin(2*PI*1760*t)*exp(-90*{phase_expr})"
    expr = f"if(gte(t,{FIRST_BEAT}),0.6*{kick}+{click},0)"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=1280x720:r=30000/1001:d={length}",
                    "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=44100:d={length}", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", out], check=True)


def sample_library(video, bpm, length):
    """5 valid FAKE entries: all 3 source kinds, ½ / ×1 / ×2 tempo of 124, example.com links."""
    date = "2026-11-30"
    stock = {"kind": "stock", "platform": "mixkit", "license": "Mixkit Stock Video Free License",
             "license_url": "https://example.com/license", "retrieved": date, "choreo": "stock-released"}
    wikimedia = {"kind": "wikimedia", "platform": "wikimedia", "license": "CC BY 4.0", "credit": "Example Filmer / Commons",
          "license_url": "https://creativecommons.org/licenses/by/4.0", "retrieved": date, "choreo": "folk"}
    return [
        lib.make_entry("sf-beat-124", {"kind": "self-filmed", "platform": "self-filmed", "license": "self-filmed", "choreo": "own-choreo",
                                   "file": video, "dancer_consent": True}, "cremi-team", length, 1, ["hiphop"], 3, 2,
                   bpm=bpm, bpm_source="audio"),
        lib.make_entry("mk-fake-62", {**stock, "url": "https://example.com/v/62", "file_url": "https://example.com/62.mp4"},
                   "mixkit", 30, 1, ["hiphop", "street"], 4, 3, bpm=62, bpm_source="motion"),
        lib.make_entry("mk-fake-128", {**stock, "url": "https://example.com/v/128", "file_url": "https://example.com/128.mp4"},
                   "mixkit", 18, 4, ["club"], 5, 2, bpm=128, bpm_source="motion"),
        lib.make_entry("wm-fake-250", {**wikimedia, "url": "https://example.com/w/250", "file_url": "https://example.com/250.webm"},
                   "Example Filmer", 25, 6, ["folk"], 4, 2, bpm=250, bpm_source="motion"),
        lib.make_entry("mk-fake-90", {**stock, "url": "https://example.com/v/90", "file_url": "https://example.com/90.mp4"},
                   "mixkit", 20, 2, ["contemporary"], 2, 3, bpm=90, bpm_source="motion"),
    ]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--bpm", type=float, default=124.0)
    parser.add_argument("--length", type=float, default=20.0)
    o = parser.parse_args(argv)
    os.makedirs(o.folder, exist_ok=True)
    video = os.path.abspath(os.path.join(o.folder, f"beat-{o.bpm:g}.mp4"))
    make_video(video, o.bpm, o.length)
    lib_dir = os.path.join(o.folder, "library")
    lib.write(lib_dir, sample_library(video, o.bpm, o.length))
    print(f"video {video} ({o.bpm:g} BPM, first beat {FIRST_BEAT} s) · 5-entry sample library → {lib.jsonl_path(lib_dir)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
