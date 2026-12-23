"""SYNC YOUR OWN FOOTAGE to the song (use case 1 with self-filmed choreography): measure the offset by audio
correlation, then write a SILENT shifted copy so that video second = song second. Then run depth/pose on the shifted
copy, and dance-script.py --self-filmed.

  python3 -I $S/sync.py <own video with sound> <the song's music file> [--out mv/<slug>/dance/self-filmed.mp4] \
      [--max-offset 10] [--measure-only]

The dancer danced to the song played on a speaker ⇒ the video's sound is the song. Video starts before the song ⇒ trim
the start; after the song ⇒ pad with the first frame. Correlation < 0.3 or a runner-up peak close to the top one
(confidence < 0.05 — may be off by exactly 1 beat) ⇒ warning (room noise drowns the music, or the dance was to a
version at another tempo) — check by eye. Measured 2026-11-30: synthetic song + pink noise, shifted 2.300 s ⇒ measured
−2.300 s. $0. Exit 0 · 2 low confidence · 1 error.
"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _sync as audio_sync  # noqa: E402

SR = 8000


def pcm(p, seconds=None):
    cmd = ["ffmpeg", "-v", "error", "-i", p, "-vn", "-ac", "1", "-ar", str(SR)]
    if seconds:
        cmd += ["-t", f"{seconds:.3f}"]
    raw = subprocess.run(cmd + ["-f", "s16le", "-"], capture_output=True, check=True).stdout
    if not raw:
        raise ValueError(f"{p}: no audio — syncing needs footage recorded WITH the music audible")
    return audio_sync.read_pcm(raw)


def shift_cmd(video, offset, song_length, out):
    """new video second = song second: offset ≥ 0 ⇒ pad offset seconds (hold the first frame); offset < 0 ⇒ drop the
    first −offset seconds. Silent."""
    vf = f"tpad=start_duration={offset:.4f}:start_mode=clone" if offset > 0 else "null"
    seek = ["-ss", f"{-offset:.4f}"] if offset < 0 else []
    return ["ffmpeg", "-v", "error", "-y", *seek, "-i", video, "-vf", vf, "-an", "-t", f"{song_length:.3f}",
            "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video"); parser.add_argument("music"); parser.add_argument("--out")
    parser.add_argument("--max-offset", type=float, default=10.0); parser.add_argument("--measure-only", action="store_true")
    o = parser.parse_args(argv)
    try:
        song = pcm(o.music)
        vid = pcm(o.video, seconds=len(song) / SR + o.max_offset)
        result = audio_sync.best_offset(song, vid, SR, o.max_offset)
    except (ValueError, subprocess.CalledProcessError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"offset {result['offset_s']:+.3f} s (song second − video second) · correlation {result['points']} · "
          f"confidence {result['confidence']}")
    # periodic music: a high runner-up peak (1 beat off) is normal
    low_confidence = result["points"] < 0.3 or result["confidence"] < 0.05
    if low_confidence:
        print("  ⚠ low confidence — watch the shifted copy: do the moves hit the beat? Or set --offset by hand when "
              "running dance-script.py")
    if not o.measure_only:
        out = o.out or os.path.splitext(o.video)[0] + ".synced.mp4"
        subprocess.run(shift_cmd(o.video, result["offset_s"], len(song) / SR, out), check=True)
        print(f"→ {out} (silent, video second = song second). Next: $PY $S/depth.py {out} && $PY $S/pose.py {out}; "
              f"dance-script.py mv/<slug> --self-filmed {os.path.splitext(out)[0]}.depth.mp4")
    return 2 if low_confidence else 0


if __name__ == "__main__":
    sys.exit(main())
