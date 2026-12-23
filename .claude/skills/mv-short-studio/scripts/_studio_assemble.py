"""Assemble one model's slices into a vertical 1080×1920 video over the ORIGINAL SONG SECTION (the audio inside the clip is
the model's re-creation, lipsync.md · AB-32), exactly as long as the selected section. $0, ffmpeg.

Each clip is trimmed to the exact slice length (the model returns ceil(seconds) clips), scaled + cropped to 1080×1920,
30 fps; the output `edit/<model>.mp4` carries the workflow-source metadata comment like mv-edit. Checked with ffprobe:
off by > 1 frame => exit 1.
"""
import json
import os
import subprocess
import sys

FPS = 30
W, H = 1080, 1920


def duration_of(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        sys.exit(f"ffprobe cannot read {f}: {r.stderr.strip()[-200:]}")


def source_comment():
    try:
        import _workflow_source as ws
        return ws.source_string(ws.source_info())
    except Exception:  # noqa: BLE001 — copy outside the repo: skip the metadata, still assemble
        return ""


def assemble(o):
    d = o.project_dir
    with open(os.path.join(d, "studio.json"), encoding="utf-8") as fh:
        cfg = json.load(fh)
    picked = [x for x in cfg["slices"] if not o.only or x["id"] in o.only.split(",")]
    positions = [cfg["slices"].index(x) for x in picked]
    if not picked or positions != list(range(positions[0], positions[0] + len(positions))):
        sys.exit("--only must name consecutive slices (e.g. L01,L02) — the original song runs underneath in one piece")
    inputs, missing = [], []
    for x in picked:
        f = os.path.join(d, "clips", f"{x['id']}.{o.model}.mp4")
        (inputs if os.path.exists(f) else missing).append((x, f))
    if missing:
        sys.exit("missing clips: " + ", ".join(os.path.relpath(f, d) for _x, f in missing) + " — run `studio.py submit` first")
    a = []
    for _x, f in inputs:
        a += ["-i", f]
    section = os.path.join(d, "clips", "audio", "section.wav")
    a += ["-i", section]
    total = sum(x["samples"] for x, _f in inputs) / 48000
    filters, labels = [], []
    for i, (x, _f) in enumerate(inputs):
        length = x["samples"] / 48000
        filters.append(f"[{i}:v]trim=duration={length:.6f},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H}:force_original_aspect_ratio="
                       f"increase,crop={W}:{H},setsar=1[v{i}]")
        labels.append(f"[v{i}]")
    filters.append("".join(labels) + f"concat=n={len(inputs)}:v=1:a=0[v]")
    offset = inputs[0][0]["start_s"] - cfg["slices"][0]["start_s"]
    filters.append(f"[{len(inputs)}:a]atrim=start={offset:.6f}:duration={total:.6f},asetpts=N/SR/TB[a]")
    os.makedirs(os.path.join(d, "edit"), exist_ok=True)
    out = os.path.join(d, "edit", f"{o.model}{'-' + o.only.replace(',', '+') if o.only else ''}.mp4")
    meta = source_comment()
    r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *a, "-filter_complex", ";".join(filters),
                        "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "256k", "-t", f"{total:.6f}", "-movflags", "+faststart",
                        *(["-metadata", f"comment={meta}"] if meta else []), out], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"ffmpeg failed: {r.stderr.strip()[-400:]}")
    actual = duration_of(out)
    off = abs(actual - total)
    print(f"{os.path.relpath(out, d)}: {actual:.3f} s, selected section {total:.3f} s, off by {off * 1000:.0f} ms "
          f"({'≤' if off <= 1 / FPS else '>'} 1 frame)")
    if off > 1 / FPS:
        sys.exit(1)
