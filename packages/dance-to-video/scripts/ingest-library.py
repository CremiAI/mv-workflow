"""Bring a DOWNLOADED choreography video (library.py download) into the library: trim segment → pose → tempo from
motion → depth → anonymization gate → preview image → DELETE the original video. $0, local. Run with the package venv
python.

  $PY $S/ingest-library.py <id> [--segment 0-30] [--input-size 392] [--tempo motion|audio] [--library DIR]

Rule (2026-11-30): drop the audio; delete the original video once depth (+pose) exist; keep only depth/pose + source
metadata. The original is deleted only when depth + pose match fps/frames/length AND the anonymization gate PASSES —
otherwise the original is kept and the entry stays 'pending-processing' so you can run again (e.g. smaller
--input-size). Way back: the original's link + sha256 + segment [t0, t1] are in the metadata ⇒ the exact file can be
downloaded again. Kept segment: 15–30 s (default 0 → min(30 s, end of video)). --input-size 392: short side fed to the
depth model (0.12 s/frame on an M1 Pro; 518 is sharper, ~0.3 s/frame).
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402
import _approved_download as T  # noqa: E402
import _library as lib  # noqa: E402
import _video  # noqa: E402

LEN_MIN, LEN_MAX = 15.0, 30.0
FPS_MIN = 15.0   # below this (old film, slideshow) the moves stutter; not usable as a motion reference
HERE = os.path.dirname(os.path.abspath(__file__))


def run(script, *args):
    r = subprocess.run([sys.executable, os.path.join(HERE, script), *map(str, args)], capture_output=True, text=True)
    lines = (r.stdout + r.stderr).splitlines()
    key_lines = [l for l in lines if l.startswith(("pose:", "BPM", "depth:", "PASS", "FAIL", "ERROR"))]
    return r.returncode, key_lines or lines[-1:]


def read_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("id")
    parser.add_argument("--segment", help="seconds of the original to keep, e.g. 4-30")
    parser.add_argument("--input-size", type=int, default=392)
    parser.add_argument("--tempo", default="motion", choices=["motion", "audio"])
    parser.add_argument("--library")
    o = parser.parse_args(argv)
    meta, files = _paths.library(o.library)
    entry = next((m for m in lib.read(meta) if m["id"] == o.id), None)
    if not entry:
        sys.exit(f"no id '{o.id}'")
    orig = next(iter(sorted(glob.glob(os.path.join(files, "originals", o.id + ".*")))), None)
    if not orig or orig.endswith(".part"):
        sys.exit(f"no original video for '{o.id}' yet — run library.py download {o.id} (needs approval) first")
    orig_probe = _video.probe(orig)
    if float(orig_probe["fps"]) < FPS_MIN:
        sys.exit(f"original is {float(orig_probe['fps']):.1f} fps < {FPS_MIN:g} — not usable as reference choreography (delete the entry / original)")
    t0, t1 = (float(x) for x in o.segment.split("-")) if o.segment else (0.0, min(LEN_MAX, orig_probe["length_s"]))
    t1 = min(t1, orig_probe["length_s"])
    if not LEN_MIN - 0.05 <= t1 - t0 <= LEN_MAX + 0.05:
        sys.exit(f"segment {t0:g}–{t1:g} s is {t1 - t0:.1f} s long — must be 15–30 s")
    os.makedirs(os.path.join(files, "tmp"), exist_ok=True)
    trimmed = os.path.join(files, "tmp", o.id + ".mp4")
    w, h = _video.out_size(orig_probe["w"], orig_probe["h"], 720)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", orig, "-t", f"{t1 - t0:.3f}", "-an",
                    "-vf", f"scale={w}:{h}:flags=area", "-fps_mode", "cfr", "-r", orig_probe["fps_str"], "-c:v", "libx264", "-crf", "17",
                    "-pix_fmt", "yuv420p", trimmed],
                   check=True)
    pose, depth = os.path.join(files, o.id + ".pose.mp4"), os.path.join(files, o.id + ".depth.mp4")
    cross_check = None
    if orig_probe["has_audio"]:  # original has audio ⇒ measure the audio tempo of the SAME segment to cross-check the motion tempo (audio is not kept)
        audio_clip = os.path.join(files, "tmp", o.id + ".audio.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", orig, "-t", f"{t1 - t0:.3f}", "-vf",
                        "scale=-2:144", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", audio_clip], check=True)
        audio_tempo_json = os.path.join(files, "tmp", o.id + ".audio.tempo.json")
        if run("measure-tempo.py", audio_clip, "--source", "audio", "--out", audio_tempo_json)[0] == 0:
            cross_check = {k: read_json(audio_tempo_json)[k] for k in ("bpm", "n_phrases")}
        for f in (audio_clip, audio_tempo_json):
            if os.path.exists(f):
                os.remove(f)
    results = {}
    for step, args in (("pose", ("pose.py", trimmed, "--out", pose, "--dancers", min(entry["dancers"], 6))),
                      ("tempo", ("measure-tempo.py", trimmed, "--source", o.tempo, "--points", os.path.splitext(pose)[0] + ".points.json",
                                "--out", os.path.join(files, o.id + ".tempo.json"))),
                      ("depth", ("depth.py", trimmed, "--out", depth, "--input-size", o.input_size)),
                      ("anonymity_depth", ("check-anonymity.py", trimmed, depth)),
                      ("anonymity_pose", ("check-anonymity.py", trimmed, pose))):
        rc, lines = run(*args)
        results[step] = rc
        print(f"  {step:14} rc={rc} · {lines[-1] if lines else ''}")
    previews_dir = os.path.join(meta, "previews")
    os.makedirs(previews_dir, exist_ok=True)
    preview = os.path.join(previews_dir, o.id + ".jpg")
    depth_probe = _video.probe(depth) if os.path.exists(depth) else None
    if depth_probe:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", depth, "-vf",
                        f"select='not(mod(n\\,{max(1, depth_probe['frames'] // 4)}))',scale=-2:144,tile=4x1", "-frames:v", "1",
                        "-q:v", "7", preview], check=False)
    passed = all(v == 0 for v in results.values())
    tempo = read_json(os.path.join(files, o.id + ".tempo.json")) if results.get("tempo") == 0 else None
    entry["original"] = {**entry.get("original", {}), "segment_s": [round(t0, 3), round(t1, 3)], "fps": orig_probe["fps_str"],
                  "size": [orig_probe["w"], orig_probe["h"]]}
    if tempo:
        entry.update({"bpm": tempo["bpm"], "bpm_source": tempo["source"],
                    "eight_count": {"start_s": tempo["start_s"], "n_phrases": tempo["n_phrases"],
                              "source": "from-motion" if tempo["source"] == "motion" else tempo["source"],
                              "downbeat_reliable": tempo["downbeat_reliable"], "confidence": tempo["details"].get("confidence")}})
        if cross_check:
            entry["eight_count"]["audio_check"] = cross_check   # tempo of the original audio, same segment — only to check confidence
    entry["duration_s"] = round(t1 - t0, 3)
    if depth_probe:
        depth_meta, pose_meta = read_json(os.path.splitext(depth)[0] + ".json"), read_json(os.path.splitext(pose)[0] + ".json")
        entry["files"] = {"depth": os.path.basename(depth), "pose": os.path.basename(pose),
                      "points": os.path.basename(pose)[:-4] + ".points.json", "preview": "previews/" + o.id + ".jpg",
                      "depth_bytes": os.path.getsize(depth), "pose_bytes": os.path.getsize(pose),
                      "size": [depth_probe["w"], depth_probe["h"]], "fps": depth_probe["fps_str"], "frames": depth_probe["frames"]}
        entry["processing"] = {"depth": {k: depth_meta[k] for k in ("model", "code_commit", "device", "input_size", "s_per_frame")},
                        "pose": {k: pose_meta[k] for k in ("model", "person_detect_ratio", "s_per_frame")}}
        entry["anonymity"] = {k: read_json(os.path.splitext(p)[0] + ".anonymity.json") for k, p in
                          (("depth", depth), ("pose", pose)) if os.path.exists(os.path.splitext(p)[0] + ".anonymity.json")}
        entry["anonymity"] = {k: {"passed": v["passed"], "face_orig": v["face_ratio_orig"], "face_out": v["face_ratio_out"]}
                          for k, v in entry["anonymity"].items()}
    if passed:
        entry["original"].update({"deleted": True, "deleted_at": time.strftime("%Y-%m-%dT%H:%M")})
        os.remove(orig)
        os.remove(trimmed)
        for p in glob.glob(os.path.join(files, o.id + ".*.anonymity.jpg")):
            os.remove(p)              # the comparison sheet has ORIGINAL frames (shows the person) — delete with the original
        entry["status"] = "ready"
    else:
        entry["status"] = "pending-processing"
        entry["processing_errors"] = {k: v for k, v in results.items() if v}
    lib.update(meta, entry)
    print(f"{o.id}: {'READY — original video deleted' if passed else 'NOT PASSED — original kept so you can run again'} · "
          f"BPM {entry.get('bpm')} ({entry.get('bpm_source')}) · {(entry.get('eight_count') or {}).get('n_phrases')} eight-counts · "
          f"{entry['duration_s']} s")
    return 0 if passed else 2


if __name__ == "__main__":
    sys.exit(main())
