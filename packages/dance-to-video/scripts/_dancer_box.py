"""Bounding box of the dancer over a block's choreography window — from the pose joints (the library's
`<id>.pose.points.json`), converted to pixel coordinates of the JOINED video (pick-choreo fits it and pads black into a
W×H frame). Used to crop tight around the dancer before composing the ref (layout A's depth panel gets bigger; layout B's
stick figure stands right in the middle of the scene, feet on the floor). Standard library only, tested.
"""
import json
import os
from fractions import Fraction

from _dance_blocks import clip_position

CONF_MIN = 0.5


def bbox(frame_people):
    """One frame (people × 33 points [x, y, conf], normalised 0–1) → (x0, y0, x1, y1), or None when nobody is seen."""
    xs = [p[0] for n in frame_people or [] for p in n if p[2] >= CONF_MIN]
    ys = [p[1] for n in frame_people or [] for p in n if p[2] >= CONF_MIN]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def to_joined_px(b, src_w, src_h, W, H):
    """Normalised box in the source clip → pixels in the joined video (aspect-preserving scale + centred padding, as in
    pick-choreo.render)."""
    k = min(W / src_w, H / src_h)
    ox, oy = (W - src_w * k) / 2, (H - src_h * k) / 2
    return (ox + b[0] * src_w * k, oy + b[1] * src_h * k, ox + b[2] * src_w * k, oy + b[3] * src_h * k)


def _percentile(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, int(round(q * (len(xs) - 1)))))]


def box(boxes, W, H, margin=0.12, min_ratio=0.5, q=0.1):
    """boxes: one pixel box per sample. Take the q / 1−q percentiles (drops mis-detected pose frames), widen by
    `margin` on each side (+ extra above the head, since the highest point is the eyes/nose), force width/height ≥
    min_ratio, clamp to the frame, even numbers. Returns (x, y, w, h) or None."""
    if not boxes:
        return None
    x0, y0 = _percentile([m[0] for m in boxes], q), _percentile([m[1] for m in boxes], q)
    x1, y1 = _percentile([m[2] for m in boxes], 1 - q), _percentile([m[3] for m in boxes], 1 - q)
    w, h = x1 - x0, y1 - y0
    x0, x1, y0, y1 = x0 - margin * w, x1 + margin * w, y0 - (margin + 0.1) * h, y1 + margin * h
    w, h = x1 - x0, y1 - y0
    if w < min_ratio * h:
        c = (x0 + x1) / 2
        x0, x1 = c - min_ratio * h / 2, c + min_ratio * h / 2
    x0, y0, x1, y1 = max(0.0, x0), max(0.0, y0), min(float(W), x1), min(float(H), y1)
    ch = lambda v: int(v) // 2 * 2  # noqa: E731
    return ch(x0), ch(y0), ch(x1 - x0), ch(y1 - y0)


def _read(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def boxes_from_plan(join_plan, files_dir, choreo_t0, choreo_t1, W=1280, H=720, step_s=0.25):
    """Box samples (joined-video pixels) every step_s seconds in [choreo_t0, choreo_t1], reading each library entry's
    pose.points.json."""
    cache, boxes, t = {}, [], choreo_t0
    while t <= choreo_t1 + 1e-6:
        pos = clip_position(join_plan, t)
        t += step_s
        if not pos:
            continue
        if pos[0] not in cache:
            p = os.path.join(files_dir, f"{pos[0]}.pose.points.json")
            cache[pos[0]] = _read(p) if os.path.exists(p) else None
        d = cache[pos[0]]
        if not d:
            continue
        i = min(len(d["frames"]) - 1, int(pos[1] * float(Fraction(str(d["fps"])))))
        b = bbox(d["frames"][i])
        if b:
            boxes.append(to_joined_px(b, d["w"], d["h"], W, H))
    return boxes
