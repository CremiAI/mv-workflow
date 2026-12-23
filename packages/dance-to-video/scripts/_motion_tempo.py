"""Estimate the tempo from MOTION when the dance video has no matching music (stock is usually silent). numpy +
librosa (package venv).

Signal (per frame):
  - pose (preferred): bounce = DOWNWARD velocity of the torso centre (shoulders + hips, averaged over everyone in the
    frame) plus wrist / ankle speed; take the positive part of the derivative ⇒ the "onset" of a bounce / hit.
  - frame image (fallback when pose is detected in < 50 % of frames): positive part of the derivative of the
    frame-difference energy.
Then librosa.beat.beat_track(onset_envelope=…, sr=fps, hop_length=1) as with audio. The downbeat is NOT known from
motion ⇒ beats[::4], downbeat_phase_reliable=False; every number is labelled "estimated from motion".
"""
import numpy as np

TORSO = (11, 12, 23, 24)          # shoulders, hips (MediaPipe 33 points)
LIMBS = (15, 16, 27, 28)           # wrists, ankles
VIS_MIN = 0.5


def _interpolate(x):
    x = np.asarray(x, float)
    ok = ~np.isnan(x)
    if ok.sum() < 2:
        return None
    return np.interp(np.arange(len(x)), np.flatnonzero(ok), x[ok])


def pose_signal(frames):
    """frames: [[[x,y,v]*33]*people]*T ⇒ (envelope T, share of frames with a person)."""
    torso_y, speeds = [], []
    prev = None
    for people in frames:
        ys, pts = [], []
        for p in people:
            t = [p[i][1] for i in TORSO if p[i][2] >= VIS_MIN]
            if t:
                ys.append(np.mean(t))
            pts.append([(p[i][0], p[i][1]) if p[i][2] >= VIS_MIN else (np.nan, np.nan) for i in LIMBS])
        torso_y.append(np.mean(ys) if ys else np.nan)
        cur = np.array(pts[0]) if pts else None
        speeds.append(np.nanmean(np.linalg.norm(cur - prev, axis=1)) if cur is not None and prev is not None and
                   not np.all(np.isnan(cur - prev)) else np.nan)
        prev = cur
    coverage = float(np.mean(~np.isnan(torso_y))) if torso_y else 0.0
    y, s = _interpolate(torso_y), _interpolate(speeds)
    if y is None:
        return None, coverage
    dips = np.maximum(0, np.diff(y, prepend=y[0]))            # image y increasing = moving down
    env = dips / (dips.std() + 1e-9)
    if s is not None:
        strikes = np.maximum(0, np.diff(s, prepend=s[0]))
        env = env + strikes / (strikes.std() + 1e-9)
    return env, coverage


def frame_signal(gray_frames):
    """gray_frames: iterable of 2D float arrays ⇒ envelope (positive part of the derivative of the difference energy)."""
    e, prev = [], None
    for k in gray_frames:
        e.append(0.0 if prev is None else float(np.mean(np.abs(k - prev))))
        prev = k
    e = np.asarray(e)
    return np.maximum(0, np.diff(e, prepend=e[0]))


def detect_beats(env, fps, bpm_hint=115.0):
    """envelope (1 sample / frame) ⇒ {beats_ms, downbeats_ms, bpm, confidence}. confidence = autocorrelation at the
    beat period."""
    import librosa
    env = np.asarray(env, float)
    env = (env - env.min()) / (np.ptp(env) + 1e-9)
    tempo, beats = librosa.beat.beat_track(onset_envelope=env, sr=float(fps), hop_length=1, start_bpm=bpm_hint,
                                           tightness=100, units="time")
    b = [int(round(t * 1000)) for t in beats]
    # period = regression slope of beat times over index (less frame quantization than the median gap)
    bpm = round(60.0 / float(np.polyfit(np.arange(len(beats)), beats, 1)[0]), 2) if len(beats) >= 3 else 0.0
    conf = 0.0
    if bpm:
        lag = int(round(fps * 60.0 / bpm))
        x = env - env.mean()
        if 0 < lag < len(x):
            conf = float(np.dot(x[:-lag], x[lag:]) / (np.dot(x, x) + 1e-9))
    return {"beats_ms": b, "downbeats_ms": b[::4], "bpm": bpm, "confidence": round(conf, 3),
            "downbeat_phase_reliable": False}
