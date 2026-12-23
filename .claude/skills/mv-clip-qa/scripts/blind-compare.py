"""30 s blind comparison (stage 0 §3.3, Workflow v1 §06): the first 30 s of your MV vs the first 30 s of a hit with the
SAME template, same genre. Both files at 1280×720, same loudness (−14 LUFS) so viewers cannot guess by volume; the A/B
order is drawn at random. $0.

  python3 -I blind-compare.py <project> --mv edit/mv.mp4 --ref <hit.mp4> [--t0-ref 0] [--length 30]
  → qa/blind-compare/A.mp4, B.mp4, ballot.md (5 viewers fill it in), .key.json (do not open before scoring is done)

Template A reference MV for MV #1: Novi 9zCLK3u9V70 (YouTube) — download with yt-dlp into qa/blind-compare/ref.mp4. If the
hit has a recognisable spoken part (channel intro), set --t0-ref past it.
"""
import argparse
import json
import os
import random
import subprocess

ap = argparse.ArgumentParser(description="Build a blind A/B pair: your MV vs a reference hit ($0).")
ap.add_argument("project"); ap.add_argument("--mv", default="edit/mv.mp4"); ap.add_argument("--ref", required=True)
ap.add_argument("--t0-ref", type=float, default=0.0); ap.add_argument("--length", type=float, default=30.0)
o = ap.parse_args()
out = os.path.join(o.project, "qa", "blind-compare")
os.makedirs(out, exist_ok=True)
sources = {"ours": (os.path.join(o.project, o.mv), 0.0), "reference": (o.ref, o.t0_ref)}
order = list(sources)
random.SystemRandom().shuffle(order)
for label, name in zip("AB", order):
    src, t0 = sources[name]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", src, "-t", f"{o.length:.3f}",
                    "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1",
                    "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "libx264", "-crf", "20", "-c:a", "aac", "-b:a",
                    "192k", "-map_metadata", "-1", os.path.join(out, f"{label}.mp4")], check=True)
json.dump(dict(zip("AB", order)), open(os.path.join(out, ".key.json"), "w"))
open(os.path.join(out, "ballot.md"), "w").write(
    "# Blind comparison ballot — watch A.mp4 then B.mp4, with sound, no skipping\n\n"
    "| Viewer | Which would you keep watching? (A/B) | Which looks like cheap AI? (A/B/neither) | Why (their exact words) |\n"
    "|---|---|---|---|\n" + "| |  |  |  |\n" * 5 +
    "\nPasses when your MV is picked to keep watching ≥2/5 and called cheap ≤2/5. Write the viewers' words into the "
    "difficulties log.\n")
print(f"{out}: A.mp4, B.mp4, ballot.md — the key is in .key.json, open it AFTER all 5 ballots are in")
