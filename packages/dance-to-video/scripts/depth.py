"""Choreography video → grey DEPTH video (near is bright, far is dark), same fps, frame count, length and framing as the
original. $0, local.

  $PY $S/depth.py <video> [--out <out.mp4>] [--device auto|mps|cuda|cpu] [--input-size 518] [--max-short-side 720]

Model: Video Depth Anything **Small** (ByteDance, Apache-2.0, 28.4 M parameters, 116 MB) — temporally consistent
(no flicker like running an image model frame by frame). Code pinned to a commit + weights in
.packages-cache/dance-to-video (setup-env.py). Normalized ONCE for the whole video (1–99 % percentiles) ⇒ brightness
does not jump between frames. Depth removes clothing, skin and hair colour by itself; the face remains as a blurry
shape ⇒ run check-anonymity.py after every run (gate ★). ALWAYS drops the original audio.
Output keeps the aspect ratio, short side ≤ 720 (enough for a Seedance 480p/720p reference; 0 = original size).
Writes <out>.json alongside.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402
import _video  # noqa: E402

VDA_COMMIT = "4f5ae23172ba60fd7bc11ef671cca678842c7072"
HF_REPO, HF_FILE = "depth-anything/Video-Depth-Anything-Small", "video_depth_anything_vits.pth"
MAX_SECONDS = 90  # the whole video sits in RAM; a real dance block is ≤ 15 s


def pick_device(torch, wanted):
    if wanted != "auto":
        return wanted
    if torch.cuda.is_available():
        return "cuda"
    return "mps" if torch.backends.mps.is_available() else "cpu"


def load_model(torch, device):
    if not os.path.isdir(os.path.join(_paths.VDA_CODE, "video_depth_anything")):
        sys.exit("Video Depth Anything code missing — run python3 -I packages/dance-to-video/scripts/setup-env.py")
    sys.path.insert(0, _paths.VDA_CODE)
    os.environ.setdefault("HF_HOME", _paths.HF_HOME)
    from huggingface_hub import hf_hub_download, try_to_load_from_cache
    from video_depth_anything.video_depth import VideoDepthAnything
    w = try_to_load_from_cache(HF_REPO, HF_FILE)  # in the cache ⇒ no network
    if not isinstance(w, str):
        w = hf_hub_download(HF_REPO, HF_FILE)
    m = VideoDepthAnything(encoder="vits", features=64, out_channels=[48, 96, 192, 384])
    m.load_state_dict(torch.load(w, map_location="cpu"), strict=True)
    return m.to(device).eval(), w


def normalize(np, depth):
    """depth (T,H,W) float, large = near ⇒ uint8, near is bright. Percentiles shared across the whole video."""
    lo, hi = np.percentile(depth[:, ::4, ::4], [1, 99])
    return (np.clip((depth - lo) / max(hi - lo, 1e-6), 0, 1) * 255).astype(np.uint8)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("--out")
    parser.add_argument("--device", default="auto", choices=["auto", "mps", "cuda", "cpu"])
    parser.add_argument("--input-size", type=int, default=518, help="short side fed to the model (multiple of 14). Smaller = faster, blurrier")
    parser.add_argument("--max-short-side", type=int, default=720, help="maximum short side of the output video (0 = original size)")
    o = parser.parse_args(argv)
    torch = _paths.require_venv("torch")
    import numpy as np
    orig = _video.probe(o.video)
    if orig["length_s"] > MAX_SECONDS:
        sys.exit(f"video is {orig['length_s']:.0f} s > {MAX_SECONDS} s — cut it into blocks ≤ 15 s first (Seedance's unit)")
    out = o.out or os.path.splitext(o.video)[0] + ".depth.mp4"
    device = pick_device(torch, o.device)
    model, w = load_model(torch, device)
    frames = np.stack(list(_video.read_frames(o.video, orig["fps_str"], short_side=o.input_size)))
    t = time.time()
    depth, _ = model.infer_video_depth(frames, float(orig["fps"]), input_size=o.input_size, device=device, fp32=True)
    seconds = time.time() - t
    gray = normalize(np, np.asarray(depth))
    g = _video.Writer(out, orig, (frames.shape[2], frames.shape[1]), _video.out_size(orig["w"], orig["h"], o.max_short_side),
                   gray=True)
    for k in gray:
        g.write(k)
    g.lines()
    offset = _video.compare(orig, _video.probe(out))
    meta = {"kind": "depth", "orig": os.path.abspath(o.video), "out": os.path.abspath(out), "model": HF_REPO,
            "weights": os.path.basename(w), "weights_bytes": os.path.getsize(os.path.realpath(w)),
            "code_commit": VDA_COMMIT, "device": device, "input_size": o.input_size, "frames": len(gray),
            "s_per_frame": round(seconds / len(gray), 3), "total_s": round(seconds, 1), "audio": "removed",
            "matches_orig": not offset, "offset": offset, "at": time.strftime("%Y-%m-%dT%H:%M")}
    with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    print(f"depth: {len(gray)} frames · {meta['s_per_frame']} s/frame on {device} · "
          f"{'matches original' if not offset else 'MISMATCH: ' + '; '.join(offset)} → {out}")
    print(f"  next: python3 -I {os.path.relpath(os.path.join(os.path.dirname(__file__), 'check-anonymity.py'))} "
          f"{o.video} {out}  (run with $PY)")
    return 0 if not offset else 2


if __name__ == "__main__":
    sys.exit(main())
