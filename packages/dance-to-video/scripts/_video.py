"""Read / write video with ffmpeg for depth.py and pose.py; compare fps + frame count + length between the original
video and the output.

probe() and compare() need only the standard library (testable without the venv). read_frames() / Writer need numpy
(package venv). Keeps the exact fps: reads and writes at the original's `avg_frame_rate` (a fraction, e.g.
30000/1001), forces CFR — a VFR phone video comes out CFR at the same average fps, so the length is unchanged.
"""
import json
import subprocess
from fractions import Fraction


def probe(path):
    """{w, h, fps (Fraction), fps_str, frames, length_s, has_audio}. `frames` counts video packets (fast, correct for
    H.264/HEVC)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries",
                        "stream=codec_type,width,height,avg_frame_rate,r_frame_rate,nb_read_packets:format=duration",
                        "-of", "json", path], capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    fps_str = v["avg_frame_rate"] if v.get("avg_frame_rate", "0/0") != "0/0" else v["r_frame_rate"]
    return {"w": v["width"], "h": v["height"], "fps": Fraction(fps_str), "fps_str": fps_str,
            "frames": int(v.get("nb_read_packets") or 0), "length_s": float(j["format"]["duration"]),
            "has_audio": any(s["codec_type"] == "audio" for s in j["streams"])}


def compare(orig, out, frame_tol=0):
    """List of mismatches (empty = match): equal fps, frame count off by ≤ frame_tol, length off by ≤ 1 frame
    (+ 10 ms)."""
    errors = []
    if abs(float(orig["fps"]) - float(out["fps"])) > 1e-3:
        errors.append(f"fps {out['fps_str']} ≠ original {orig['fps_str']}")
    if abs(orig["frames"] - out["frames"]) > frame_tol:
        errors.append(f"frame count {out['frames']} ≠ original {orig['frames']}")
    if abs(orig["length_s"] - out["length_s"]) > 1.0 / float(orig["fps"]) + 0.01:
        errors.append(f"length {out['length_s']:.3f} s ≠ original {orig['length_s']:.3f} s")
    return errors


def read_frames(path, fps_str, short_side=None):
    """Yield RGB frames one by one (numpy uint8 HxWx3). short_side: shrink the SHORT side to `short_side` px (keeps
    the aspect ratio, even numbers) to save RAM."""
    import numpy as np
    p = probe(path)
    w, h = p["w"], p["h"]
    vf = f"fps={fps_str}"
    if short_side and min(w, h) > short_side:
        k = short_side / min(w, h)
        w, h = int(round(w * k / 2)) * 2, int(round(h * k / 2)) * 2
        vf += f",scale={w}:{h}:flags=area"
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-"], stdout=subprocess.PIPE)
    n = w * h * 3
    try:
        while True:
            b = proc.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    finally:
        proc.stdout.close()
        proc.wait()


def out_size(w, h, max_short_side=720):
    """Output (w, h): keeps the aspect ratio, short side ≤ max_short_side (0 = unchanged), even numbers for yuv420p."""
    k = min(1.0, max_short_side / min(w, h)) if max_short_side else 1.0
    return int(round(w * k / 2)) * 2, int(round(h * k / 2)) * 2


class Writer:
    """Write frames (gray HxW or RGB HxWx3) to H.264 yuv420p at the original's exact fps, scaled to `out_wh`. ALWAYS
    without audio (rule of 2026-11-30: the music is the user's input, never taken from the dance video; studio sound
    can also reveal voices)."""

    def __init__(self, out, orig_probe, in_wh, out_wh, gray):
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray" if gray else "rgb24",
               "-s", f"{in_wh[0]}x{in_wh[1]}", "-r", orig_probe["fps_str"], "-i", "-", "-an",
               "-vf", f"scale={out_wh[0]}:{out_wh[1]}:flags=bicubic", "-c:v", "libx264", "-crf", "16",
               "-preset", "medium", "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-r", orig_probe["fps_str"],
               "-movflags", "+faststart", out]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def write(self, frame):
        self.proc.stdin.write(frame.tobytes())

    def close(self):
        self.proc.stdin.close()
        if self.proc.wait():
            raise RuntimeError("ffmpeg failed to write the video")
