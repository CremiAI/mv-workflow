"""Choreography video → POSE STICK-FIGURE video (coloured skeleton on black), same fps, frame count, length and framing
as the original. $0, local.

  $PY $S/pose.py <video> [--out <out.mp4>] [--model lite|full|heavy] [--dancers 1] [--max-short-side 720]

Model: MediaPipe Pose Landmarker (Google, Apache-2.0; lite 5.8 MB · full 9.4 MB · heavy 30.7 MB), 33 points/person,
runs on CPU. For A/B against depth: a pose stick figure has no body volume, no surfaces, no face ⇒ stronger
anonymization than depth but loses volume information (body turns, hair, skirts). The head is drawn from 5 points
(nose, eyes, ears) like OpenPose, no face mesh. ALWAYS drops the original audio. Writes <out>.json (person detection
ratio, seconds/frame) and <out>.points.json (joint points per frame — for measuring tempo from motion, and later for
scoring clip ↔ choreography move matching in P3).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402
import _video  # noqa: E402

# MediaPipe point pairs (33 points) → OpenPose-style BGR colours: left warm, right cool, torso green
EDGES = [((11, 12), (0, 255, 85)), ((11, 23), (0, 255, 170)), ((12, 24), (0, 255, 170)), ((23, 24), (0, 255, 85)),
        ((11, 13), (255, 170, 0)), ((13, 15), (255, 255, 0)), ((12, 14), (0, 85, 255)), ((14, 16), (0, 0, 255)),
        ((23, 25), (255, 0, 170)), ((25, 27), (255, 0, 255)), ((27, 31), (255, 0, 255)),
        ((24, 26), (85, 0, 255)), ((26, 28), (170, 0, 255)), ((28, 32), (170, 0, 255)),
        ((0, 2), (255, 255, 255)), ((0, 5), (255, 255, 255)), ((2, 7), (200, 200, 200)), ((5, 8), (200, 200, 200))]
POINTS = sorted({i for (a, b), _ in EDGES for i in (a, b)})
VIS_MIN = 0.5


def draw(np, cv2, h, w, people):
    """people: [[(x, y, vis)…33]…] normalized 0–1 ⇒ RGB frame on black."""
    img = np.zeros((h, w, 3), np.uint8)
    thickness = max(2, int(round(min(h, w) / 160)))
    for lm in people:
        p = {i: (int(lm[i][0] * w), int(lm[i][1] * h)) for i in POINTS if lm[i][2] >= VIS_MIN}
        for (a, b), color in EDGES:
            if a in p and b in p:
                cv2.line(img, p[a], p[b], color[::-1], thickness, cv2.LINE_AA)
        for q in p.values():
            cv2.circle(img, q, thickness + 1, (255, 255, 255), -1, cv2.LINE_AA)
    return img


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("--out")
    parser.add_argument("--model", default="full", choices=["lite", "full", "heavy"])
    parser.add_argument("--dancers", type=int, default=1, help="maximum people per frame (group dance: 2–5)")
    parser.add_argument("--max-short-side", type=int, default=720, help="maximum short side of the output video (0 = original size)")
    o = parser.parse_args(argv)
    mp = _paths.require_venv("mediapipe")
    import cv2
    import numpy as np
    from mediapipe.tasks.python import BaseOptions, vision
    mpath = os.path.join(_paths.POSE_MODELS, f"pose_landmarker_{o.model}.task")
    if not os.path.exists(mpath):
        sys.exit(f"missing {mpath} — run python3 -I packages/dance-to-video/scripts/setup-env.py")
    orig = _video.probe(o.video)
    out = o.out or os.path.splitext(o.video)[0] + ".pose.mp4"
    opts = vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=mpath),
                                        running_mode=vision.RunningMode.VIDEO, num_poses=o.dancers,
                                        min_pose_detection_confidence=0.5, min_tracking_confidence=0.5)
    w, h = _video.out_size(orig["w"], orig["h"], o.max_short_side)
    g = _video.Writer(out, orig, (w, h), (w, h), gray=False)
    n = with_person = 0
    points = []
    t = time.time()
    with vision.PoseLandmarker.create_from_options(opts) as lmk:
        for i, img in enumerate(_video.read_frames(o.video, orig["fps_str"])):
            ts = int(round(i * 1000 / float(orig["fps"])))
            result = lmk.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(img)), ts)
            people = [[(d.x, d.y, d.visibility or 0.0) for d in lm] for lm in result.pose_landmarks]
            with_person += bool(people)
            points.append([[[round(x, 4), round(y, 4), round(v, 2)] for x, y, v in p] for p in people])
            g.write(draw(np, cv2, h, w, people))
            n += 1
    seconds = time.time() - t
    g.lines()
    offset = _video.compare(orig, _video.probe(out))
    meta = {"kind": "pose", "orig": os.path.abspath(o.video), "out": os.path.abspath(out),
            "model": f"mediapipe pose_landmarker_{o.model}", "model_bytes": os.path.getsize(mpath), "device": "cpu",
            "max_dancers": o.dancers, "frames": n, "person_detect_ratio": round(with_person / max(n, 1), 3),
            "s_per_frame": round(seconds / max(n, 1), 4), "total_s": round(seconds, 1), "audio": "removed",
            "matches_orig": not offset, "offset": offset, "at": time.strftime("%Y-%m-%dT%H:%M")}
    with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    with open(os.path.splitext(out)[0] + ".points.json", "w", encoding="utf-8") as f:
        json.dump({"fps": orig["fps_str"], "w": orig["w"], "h": orig["h"], "frames": points}, f, separators=(",", ":"))
    print(f"pose: {n} frames · person detected {meta['person_detect_ratio']:.0%} · {meta['s_per_frame']} s/frame · "
          f"{'matches original' if not offset else 'MISMATCH: ' + '; '.join(offset)} → {out}")
    if meta["person_detect_ratio"] < 0.8:
        print("  ⚠ person detected in < 80 % of frames: film full body, plain background, enough light — or try --model heavy")
    return 0 if not offset else 2


if __name__ == "__main__":
    sys.exit(main())
