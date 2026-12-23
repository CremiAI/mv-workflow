"""Anonymization gate: does the depth / pose video hide the dancer, and does it match the original's fps + frames +
length. $0, local.

  $PY $S/check-anonymity.py <original video> <depth|pose video> [--samples 48] [--threshold 0.05]

Measures (on `--samples` evenly spread frames):
  1. matches original: same fps, same frame count, length off by ≤ 1 frame (_video.compare)
  2. no colour : depth must be truly grey — max |R−G|, |G−B| ≤ 8 (compression noise) ⇒ no skin, hair or clothing colour
  3. no face   : YuNet (OpenCV Zoo, model already in mv-edit/models) threshold 0.6 — LOWER than the default so blurry
                 faces are caught too. Share of output frames that still show a face ≤ --threshold (5 %). No face in
                 the original ⇒ this check is inconclusive (said explicitly); a person viewing the comparison sheet is
                 the final gate ★
  4. no audio  : output still has audio ⇒ FAIL (rule: drop the original audio — the dancer's voice, counting, music
                 that is not the MV's)
Writes <out>.anonymity.json + <out>.anonymity.jpg (4 original frames | output). Exit 0 PASS · 2 FAIL · 1 error.
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402
import _video  # noqa: E402

MAX_COLOR_SPREAD = 8


def verdict(kind, mismatches, color_spread, face_ratio_orig, face_ratio_out, has_audio, threshold=0.05):
    """Pure: (passed, [reasons it failed], [warnings])."""
    errors, warnings = [], []
    errors += [f"does not match the original: {x}" for x in mismatches]
    if kind == "depth" and color_spread > MAX_COLOR_SPREAD:
        errors.append(f"depth still has colour (channel spread {color_spread} > {MAX_COLOR_SPREAD}) — shows skin/hair/clothing")
    if face_ratio_out > threshold:
        errors.append(f"a face is still detected in {face_ratio_out:.0%} of frames (> {threshold:.0%}) — try a smaller "
                   f"--input-size, film from further away, or use pose")
    if face_ratio_orig == 0:
        warnings.append("no face detected in the original ⇒ the face check is inconclusive; look at the comparison sheet yourself")
    if has_audio:
        errors.append("output still has the original audio — depth/pose must be silent (re-run the current depth.py / pose.py)")
    return not errors, errors, warnings


def _sample(frame_iter, total, n):
    step = max(1, total // n)
    return [k for i, k in enumerate(frame_iter) if i % step == 0][:n]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("orig"); parser.add_argument("out")
    parser.add_argument("--type", dest="kind", choices=["depth", "pose"], help="default: read from <out>.json or the file name")
    parser.add_argument("--samples", type=int, default=48); parser.add_argument("--threshold", type=float, default=0.05)
    o = parser.parse_args(argv)
    cv2 = _paths.require_venv("cv2")
    import numpy as np
    kind = o.kind or ("pose" if ".pose" in os.path.basename(o.out) else "depth")
    orig_probe, pr = _video.probe(o.orig), _video.probe(o.out)
    mismatches = _video.compare(orig_probe, pr)

    det = None

    def has_face(k):
        nonlocal det
        h, w = k.shape[:2]
        s = 640 / max(h, w)
        small = cv2.resize(cv2.cvtColor(k, cv2.COLOR_RGB2BGR), (int(w * s), int(h * s)))
        if det is None:
            det = cv2.FaceDetectorYN.create(_paths.YUNET, "", (small.shape[1], small.shape[0]), 0.6, 0.3, 50)
        det.setInputSize((small.shape[1], small.shape[0]))
        return det.detect(small)[1] is not None

    orig_samples = _sample(_video.read_frames(o.orig, orig_probe["fps_str"]), orig_probe["frames"], o.samples)
    out_samples = _sample(_video.read_frames(o.out, pr["fps_str"]), pr["frames"], o.samples)
    face_ratio_orig = sum(map(has_face, orig_samples)) / max(len(orig_samples), 1)
    face_ratio_out = sum(map(has_face, out_samples)) / max(len(out_samples), 1)
    color_spread = int(max(max(np.abs(k[..., 0].astype(int) - k[..., 1]).max(), np.abs(k[..., 1].astype(int) - k[..., 2]).max())
                       for k in out_samples)) if kind == "depth" else 0
    passed, errors, warnings = verdict(kind, mismatches, color_spread, face_ratio_orig, face_ratio_out, pr["has_audio"], o.threshold)
    out_base = os.path.splitext(o.out)[0]
    step = max(1, orig_probe["frames"] // 4)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", o.orig, "-i", o.out, "-filter_complex",
                    f"[0:v]select='not(mod(n\\,{step}))',scale=360:-2,tile=4x1[a];"
                    f"[1:v]select='not(mod(n\\,{step}))',scale=360:-2,tile=4x1[b];[a][b]vstack",
                    "-frames:v", "1", out_base + ".anonymity.jpg"], check=False)
    report = {"kind": kind, "orig": os.path.abspath(o.orig), "out": os.path.abspath(o.out), "passed": passed, "errors": errors,
          "warnings": warnings, "matches_orig": not mismatches, "color_spread": color_spread, "sample_frames": len(out_samples),
          "face_ratio_orig": round(face_ratio_orig, 3), "face_ratio_out": round(face_ratio_out, 3), "threshold": o.threshold,
          "contact_sheet": out_base + ".anonymity.jpg"}
    with open(out_base + ".anonymity.json", "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(f"{'PASS' if passed else 'FAIL'} · {kind} · faces original {face_ratio_orig:.0%} → output {face_ratio_out:.0%} "
          f"({len(out_samples)} sample frames) · colour spread {color_spread} · "
          f"{'matches original' if not mismatches else 'MISMATCH'}")
    for x in errors:
        print("  ✗", x)
    for x in warnings:
        print("  ⚠", x)
    print(f"  ★ check by eye: {report['contact_sheet']}")
    return 0 if passed else 2


if __name__ == "__main__":
    sys.exit(main())
