"""Stage ⑥ — dance QA, the MEASUREMENT part (standard library only, $0, tested): movement match clip ↔ original
choreography per eight-count, movement energy, bounce on the beat, ending flag (arms raised + static camera), shot size
measured from the pose joints.

Pose joints (pose.py, MediaPipe 33 points): each frame = [person][33][x, y, conf], x/y normalised to the frame.
Movement match = Pearson correlation of 8 JOINT ANGLES (elbows, shoulders, hips, knees on both sides) — independent of
the dancer's size, position in frame or horizontal camera angle — sampled 4 points / beat on the block's beat grid (clip
and choreography are placed on the same beats, so no time-offset search is needed), with ±1 sample lag (¼ beat), also
trying the mirrored version (models often flip left ↔ right).
Reference-to-video is a "hint", it does not lock the skeleton (R6) ⇒ moderate thresholds: phrase passes ≥ 50, block
passes ≥ 75 % of phrases + person detected in ≥ 70 % of samples. PROVISIONAL thresholds, tune after the first paid A/B.
"""
import math

ROOT = [(11, 13, 15), (12, 14, 16), (13, 11, 23), (14, 12, 24), (11, 23, 25), (12, 24, 26), (23, 25, 27), (24, 26, 28)]
MIRROR = [1, 0, 3, 2, 5, 4, 7, 6]          # swap left ↔ right
CONF_MIN = 0.5
SAMPLES_PER_BEAT = 4
PHRASE_MIN, BLOCK_MIN, DETECT_MIN = 50, 0.75, 0.70
MIN_ANGLE_MOTION = 8.0                   # std dev (°) an angle needs in the original choreography to be counted
ENERGY_STILL, ENERGY_RATIO = 8.0, 0.5           # °/beat: below ⇒ standing still; clip < 50 % of original ⇒ little movement
FROZEN_FRAME = 0.15                           # whole-frame change score (0–100), median over a phrase: below ⇒ frozen
SIZE_GROUP = {"wide": "full-body", "full": "full-body", "medium": "medium", "close": "close"}


def _visible(p, i):
    return p[i][2] >= CONF_MIN


def main_person(frame_people):
    """The person with the largest box (over confident points), or None."""
    best_area, best = 0.0, None
    for p in frame_people or []:
        xs = [q[0] for q in p if q[2] >= CONF_MIN]
        ys = [q[1] for q in p if q[2] >= CONF_MIN]
        if len(xs) >= 8:
            s = (max(xs) - min(xs)) * (max(ys) - min(ys))
            if s > best_area:
                best_area, best = s, p
    return best


def joint_angles(p, ratio=1.0):
    """8 angles (degrees) at the middle joint; None when one of the three points is not confident enough.
    ratio = frame width / height (x onto the y scale)."""
    out = []
    for a, b, c in ROOT:
        if not (_visible(p, a) and _visible(p, b) and _visible(p, c)):
            out.append(None)
            continue
        v1 = ((p[a][0] - p[b][0]) * ratio, p[a][1] - p[b][1])
        v2 = ((p[c][0] - p[b][0]) * ratio, p[c][1] - p[b][1])
        n = math.hypot(*v1) * math.hypot(*v2)
        cos = (v1[0] * v2[0] + v1[1] * v2[1]) / n if n >= 1e-9 else None
        out.append(None if cos is None else math.degrees(math.acos(max(-1.0, min(1.0, cos)))))
    return out


def sample_times(beats, t0):
    """Seconds (from t0) of SAMPLES_PER_BEAT samples / beat on the block's beat grid (absolute beats, len = beats + 1)."""
    out = []
    for a, b in zip(beats, beats[1:]):
        out += [a - t0 + (b - a) * j / SAMPLES_PER_BEAT for j in range(SAMPLES_PER_BEAT)]
    return out


def people_at(frames, fps, times):
    """Main person in the nearest frame to each timestamp (None = outside the clip / not detected)."""
    out = []
    for t in times:
        i = int(round(t * fps))
        out.append(main_person(frames[i]) if 0 <= i < len(frames) else None)
    return out


def angle_series(people, ratio=1.0):
    return [joint_angles(p, ratio) if p else None for p in people]


def hip_y(p):
    return (p[23][1] + p[24][1]) / 2 if p and _visible(p, 23) and _visible(p, 24) else None


def _pearson(x, y):
    n = len(x)
    if n < 6:
        return None
    mx, my = sum(x) / n, sum(y) / n
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    if sx < 1e-9 or sy < 1e-9:
        return 0.0
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def _correlation(ref, clip, a_ref, a_clip, lag):
    best = None
    for d in range(-lag, lag + 1):
        pairs = [(r[a_ref], c[a_clip]) for r, c in zip(ref[max(0, -d):], clip[max(0, d):])
               if r and c and r[a_ref] is not None and c[a_clip] is not None]
        if len(pairs) >= 0.6 * len(ref):
            v = _pearson([x for x, _ in pairs], [y for _, y in pairs])
            if v is not None and (best is None or v > best):
                best = v
    return best


def _spread(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 2:
        return 0.0
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))


def phrase_score(ref, clip, lag=1):
    """One eight-count: {points 0–100, r, mirrored, n_angles, detected}. Only angles that move in the original
    choreography count."""
    detected = sum(1 for c in clip if c) / len(clip) if clip else 0.0
    moving = [a for a in range(8) if _spread([r[a] for r in ref if r]) >= MIN_ANGLE_MOTION]
    result = {"points": 0, "r": None, "mirrored": False, "n_angles": len(moving), "detected": round(detected, 3)}
    for mirrored in (False, True):
        rs = [_correlation(ref, clip, a, MIRROR[a] if mirrored else a, lag) for a in moving]
        rs = [x for x in rs if x is not None]
        if rs and (result["r"] is None or sum(rs) / len(rs) > result["r"]):
            result.update(r=round(sum(rs) / len(rs), 3), mirrored=mirrored)
    result["points"] = 0 if result["r"] is None else round(100 * max(0.0, result["r"]))
    return result


def _smooth(samples):
    """Per-angle median of 3 adjacent samples — removes pose flicker (one mis-detected frame) before measuring speed."""
    out = []
    for i, m in enumerate(samples):
        if not m:
            out.append(None)
            continue
        neighbors = [x for x in samples[max(0, i - 1):i + 2] if x]
        out.append([sorted(v for v in (x[a] for x in neighbors) if v is not None)[len([v for v in (x[a] for x in neighbors)
                    if v is not None]) // 2] if m[a] is not None else None for a in range(len(m))])
    return out


def energy(samples):
    """Mean |Δangle| accumulated per beat (°/beat) over the visible angles, after smoothing (_smooth)."""
    total, n = 0.0, 0
    samples = _smooth(samples)
    for a, b in zip(samples, samples[1:]):
        if a and b:
            d = [abs(x - y) for x, y in zip(a, b) if x is not None and y is not None]
            if d:
                total += sum(d) / len(d)
                n += 1
    return round(total / n * SAMPLES_PER_BEAT, 1) if n else 0.0


def bounce_on_beat(y):
    """Hip centre over time (SAMPLES_PER_BEAT samples / beat, None = missed) → remove slow drift (subtract the 2-beat
    mean around each sample: dolly / crane moves) → autocorrelation at 1-beat lag − at ½-beat lag. Steady bounce on
    every beat ⇒ positive (≈ 0.5–2); no bounce ⇒ ≈ 0."""
    w = SAMPLES_PER_BEAT
    yy = []
    for i, v in enumerate(y):
        neighbors = [x for x in y[max(0, i - w):i + w + 1] if x is not None]
        yy.append(None if v is None or not neighbors else v - sum(neighbors) / len(neighbors))

    def ac(k):
        pairs = [(a, b) for a, b in zip(yy, yy[k:]) if a is not None and b is not None]
        return _pearson([a for a, _ in pairs], [b for _, b in pairs]) or 0.0
    return round(ac(SAMPLES_PER_BEAT) - ac(SAMPLES_PER_BEAT // 2), 3)


def arms_raised(p, margin=0.05):
    return p is not None and _visible(p, 0) and any(_visible(p, w) and p[w][1] < p[0][1] - margin for w in (15, 16))


def camera_still(edge_scores, fps, seconds=1.5, threshold=0.15):
    """Change score at the frame BORDER (beat_cut_qa.frame_signature on the edge strip) → static camera in the last
    `seconds`? (median < threshold).
    Measured 2026-11-30: still camera (depth) 0.00; previs with a moving camera 0.06–1.0 (smooth clay has little
    texture ⇒ low). PROVISIONAL threshold, tune on real clips."""
    d = sorted(edge_scores[-max(2, int(seconds * fps)):])
    return bool(d) and d[len(d) // 2] < threshold


def shot_size(p):
    """Shot size from one person: ankles visible ⇒ full body (wide when the person is < 45 % of the frame height),
    knees visible ⇒ medium, otherwise close."""
    if p is None:
        return None
    ok = lambda i: _visible(p, i) and 0.0 <= p[i][0] <= 1.0 and 0.0 <= p[i][1] <= 1.0  # noqa: E731
    if ok(27) or ok(28):
        ys = [q[1] for q in p if q[2] >= CONF_MIN]
        return "wide" if max(ys) - min(ys) < 0.45 else "full"
    return "medium" if ok(25) or ok(26) else "close"


def rate_block(phrase_scores, detected):
    passed = sum(1 for d in phrase_scores if d["points"] >= PHRASE_MIN)
    return {"phrases_passed": passed, "n_phrases": len(phrase_scores), "mean_score": round(sum(d["points"] for d in phrase_scores) / len(phrase_scores))
            if phrase_scores else 0, "detected": round(detected, 3),
            "passed": bool(phrase_scores) and passed / len(phrase_scores) >= BLOCK_MIN and detected >= DETECT_MIN}
