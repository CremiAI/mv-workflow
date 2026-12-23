"""Grab the frame AT THE CUT POINT of the previous clip to chain the next clip seamlessly (i2v first frame) — NG2-10,
R2 §4b T7. $0, ffmpeg.

  python3 -I grab-frame.py <project> --from S03 [--at 6.42]

Cut point = length of the scene window in storyboard.json (audio_end_ms − audio_start_ms), or --at (taken from
edit/edl.json once the edit exists). Takes the frame 1 frame before the cut point (24 fps). NEVER the last frame of the
file (`-sseof`): the audience never sees that frame. Writes frames/chain/<id>-cut.png. Open the image: the character's
face must be clearly visible (≥2.5 % of the frame); no face ⇒ move the cut point to a frame with a face — a chain
loses the face exactly at a chaining frame where the face is not visible (NG2-11).
"""
import argparse
import json
import os
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("project")
parser.add_argument("--from", dest="scene", required=True, help="id of the previous scene")
parser.add_argument("--at", type=float, help="cut point from the start of the clip (seconds)")
parser.add_argument("--storyboard", default="storyboard.json")
o = parser.parse_args()

clip = os.path.join(o.project, "clips", f"{o.scene}.mp4")
if o.at is None:
    sb = json.load(open(os.path.join(o.project, o.storyboard)))
    sc = next(s for s in sb["scenes"] if s["id"] == o.scene)
    o.at = (sc["audio_end_ms"] - sc["audio_start_ms"]) / 1000
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", clip],
                           capture_output=True, text=True, check=True).stdout)
t = max(0.0, min(o.at, dur) - 1 / 24)
dst = os.path.join(o.project, "frames", "chain", f"{o.scene}-cut.png")
os.makedirs(os.path.dirname(dst), exist_ok=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", clip, "-frames:v", "1", dst], check=True)
print(f"{dst} (t = {t:.3f} s / clip {dur:.2f} s) — check the face before using it as a first frame")
