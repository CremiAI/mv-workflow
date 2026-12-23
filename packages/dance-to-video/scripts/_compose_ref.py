"""Stage ④ — compose ONE reference video per block: choreography (depth/pose) + camera (previs) + music slice, aligned
to the beat. Standard library + ffmpeg. Seedance via the API: each reference TYPE totals ≤ 15 s ⇒ merge choreography
+ camera into one video instead of two.

Two layouts to A/B in P3 (same block, same prompt, only the ref video changes):
  A "side-by-side" — left: choreography depth (static camera, full body), right: camera previs. 1920×540 (each
     panel 960×540).
     + the moves read fully in every frame; the model sees "who dances what" and "where the camera goes" separately.
     − the model must work out that left panel = motion, right panel = camera (the prompt says so); each panel has
       only ½ the resolution.
  B "overlay" — the choreography pose stick figure stands IN THE MIDDLE of the previs scene (a card always facing the
     camera, black background keyed to transparent), camera runs the shot plan. 1280×720, one frame = both the moves
     and the target framing.
     + the model sees the exact target composition (shot size, angle, cuts) with a real dancer inside.
     − a flat card: in wide shots the person is small, at high/low angles the stick figure is distorted; the stick
       figure loses body volume (depth keeps it).
     Why a stick figure, not depth: a luma key on depth also catches the floor near the camera + foreground objects
     (measured 2026-11-30 on mk-4702: foreground flowers brighter than the person hid the person) — a stick figure on
     pure black keys cleanly. `--overlay-from depth` still works when you need a depth-vs-depth A/B.
Both: exactly the block length (≤ 15 s), 24 fps, block music inside the video + a separate .wav for --audio.
"""
import os
import subprocess


def frame_count(k, fps):
    return int(round(k["length_s"] * fps))


def crop_filter(crop):
    """(x, y, w, h) dancer box (_dancer_box) → crop filter fragment, or empty."""
    return f"crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]}," if crop else ""


def choreo_input(video, k, fps, w, h, crop=None):
    """ffmpeg arguments that read the block's choreography window: -ss choreo_t0, played at ×speed (both ends on the
    block's beats), cropped tight to the dancer, exactly n frames."""
    inputs = ["-ss", f"{k['choreo_t0']:.4f}", "-t", f"{(k['choreo_t1'] - k['choreo_t0']) + 1.0:.4f}", "-i", video]
    vf = (f"setpts=(PTS-STARTPTS)/{k['speed']},fps={fps},{crop_filter(crop)}scale={w}:{h}:force_original_aspect_ratio=decrease,"
           f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1")
    return inputs, vf


def side_by_side_cmd(choreo_video, previs_clean, music, k, fps, out, panel_w=960, panel_h=540, crop=None):
    """Layout A. previs_clean: previs WITHOUT HUD, exactly n frames (previs.py --no-hud --frame-size 960x540)."""
    n = frame_count(k, fps)
    length = f"{n / fps:.4f}"
    inputs, vf = choreo_input(choreo_video, k, fps, panel_w, panel_h, crop)
    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-i", previs_clean]
    if music:
        cmd += ["-ss", f"{k['t0']:.4f}", "-t", length, "-i", music]
    fil = (f"[0:v]{vf}[d];[1:v]fps={fps},scale={panel_w}:{panel_h},setsar=1[p];[d][p]hstack=inputs=2,format=yuv420p[v]")
    cmd += ["-filter_complex", fil, "-map", "[v]"]
    cmd += (["-map", "2:a", "-c:a", "aac", "-b:a", "192k", "-af", "apad"] if music else ["-an"])
    cmd += ["-frames:v", str(n), "-t", length, "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-r", str(fps),
            "-movflags", "+faststart", out]
    return cmd


def audio_slice_cmd(music, k, out):
    """Music slice matching the block, for --audio (Seedance: audio 2–15 s)."""
    return ["ffmpeg", "-v", "error", "-y", "-ss", f"{k['t0']:.4f}", "-t", f"{k['length_s']:.4f}", "-i", music,
            "-ac", "2", "-ar", "44100", out]


def measure(p):
    """{length_s, frames, fps, has_audio} of an mp4 (checked after composing)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
                        "stream=codec_type,nb_read_frames,r_frame_rate:format=duration", "-of", "json", p],
                       capture_output=True, text=True, check=True)
    import json
    j = json.loads(r.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    return {"length_s": float(j["format"]["duration"]), "frames": int(v["nb_read_frames"]), "fps": v["r_frame_rate"],
            "has_audio": any(s["codec_type"] == "audio" for s in j["streams"])}


def check(p, k, fps, cap_s=15.0):
    """Problems (empty = passed): exact block frame count, ≤ cap, has audio."""
    d, n, errors = measure(p), frame_count(k, fps), []
    if d["frames"] != n:
        errors.append(f"{os.path.basename(p)}: {d['frames']} frames ≠ block {n}")
    if d["length_s"] > cap_s + 1.0 / fps:
        errors.append(f"{os.path.basename(p)}: {d['length_s']:.3f} s > cap {cap_s} s")
    if not d["has_audio"]:
        errors.append(f"{os.path.basename(p)}: no music")
    return d, errors


def frame_size(p):
    """(w, h) of the video."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", p], capture_output=True, text=True, check=True)
    w, h = r.stdout.strip().split(",")[:2]
    return int(w), int(h)
