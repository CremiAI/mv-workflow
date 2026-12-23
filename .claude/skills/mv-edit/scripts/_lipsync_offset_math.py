"""Math of the lip-sync offset measurement (numpy only). Ported from the R5 research measurement script (2026-11-26):
10 ms grid, NaN-masked cross-correlation ±1 s, parabolic peak interpolation, a "wrong voice" null test that gives p.

Sign: POSITIVE offset = mouth AHEAD of the sound (the mouth at t matches the vocals at t + offset).
PHRASE scale (`phrase_*`): both series only have their mean removed — whether the mouth opens/closes early or late per
phrase; this is the number used for compensation.
SYLLABLE scale (`syll_*`): 1.5 s slow drift removed — matches each syllable; recorded for inspection only (R5: a single
clip is usually not readable at this scale).
"""
import random
import warnings

import numpy as np

HOP = 0.01            # 10 ms grid
MAXLAG = 100          # ±1 s
DETREND_S = 1.5
NULL_DRAWS = 40


def moving_avg(x, win):
    ok = ~np.isnan(x)
    k = np.ones(win)
    return np.convolve(np.where(ok, x, 0.0), k, "same") / np.maximum(np.convolve(ok.astype(float), k, "same"), 1)


def mouth_on_grid(gap, fps, v_start, n):
    """Lip gap (frame k at v_start + k/fps) interpolated onto the 10 ms grid; NaN where no face within the nearest 60 ms."""
    g = np.asarray(gap, dtype=np.float64)
    ok = ~np.isnan(g)
    if ok.sum() < 12:
        return np.full(n, np.nan)
    w = [0.25, 0.5, 0.25]  # 3-frame smoothing against landmark jitter
    sm = np.convolve(np.where(ok, g, 0.0), w, "same") / np.maximum(np.convolve(ok.astype(float), w, "same"), 1e-9)
    tf = v_start + np.arange(len(g)) / fps
    t = np.arange(n) * HOP
    out = np.interp(t, tf[ok], sm[ok], left=np.nan, right=np.nan)
    j = np.clip(np.searchsorted(tf[ok], t), 1, ok.sum() - 1)
    near = np.minimum(np.abs(t - tf[ok][j - 1]), np.abs(t - tf[ok][j]))
    out[near > 0.06] = np.nan
    return out


def env_on_grid(env, t0, n, smooth=5):
    """Vocal envelope (10 ms per cell) from second t0 of the source, n cells, 50 ms smoothing. Outside the source = NaN."""
    e = np.convolve(np.asarray(env, dtype=np.float64), np.ones(smooth) / smooth, "same")
    idx = int(round(t0 / HOP)) + np.arange(n)
    out = np.full(n, np.nan)
    ok = (idx >= 0) & (idx < len(e))
    out[ok] = e[idx[ok]]
    return out


def ccf(m, v):
    """r(L) = correlation of m(t) with v(t + L), L = -MAXLAG..+MAXLAG cells; 6 NaN-masked cross-correlations."""
    N = len(m)
    out = np.full(2 * MAXLAG + 1, np.nan)
    if N <= MAXLAG + 1:
        return out
    ma, mb = ~np.isnan(m), ~np.isnan(v)
    a0, b0 = np.where(ma, m, 0.0), np.where(mb, v, 0.0)
    fa, fb = ma.astype(float), mb.astype(float)

    def xc(x, y):
        return np.correlate(y, x, "full")[N - 1 - MAXLAG:N + MAXLAG]

    n, sa, sb, sab, saa, sbb = xc(fa, fb), xc(a0, fb), xc(fa, b0), xc(a0, b0), xc(a0 * a0, fb), xc(fa, b0 * b0)
    with np.errstate(divide="ignore", invalid="ignore"):
        va, vb = saa - sa ** 2 / n, sbb - sb ** 2 / n
        r = (sab - sa * sb / n) / np.sqrt(va * vb)
        ok = (n >= 250) & (np.sqrt(np.maximum(va, 0) / n) > 1e-6) & (np.sqrt(np.maximum(vb, 0) / n) > 1e-9)
    out[ok] = r[ok]
    return out


def peak(curve):
    """(offset ms, peak r, peak stuck at the ±1 s edge?)."""
    if np.all(np.isnan(curve)):
        return None, None, False
    j = int(np.nanargmax(curve))
    lag = float(j - MAXLAG)
    if 0 < j < len(curve) - 1 and not np.isnan(curve[j - 1]) and not np.isnan(curve[j + 1]):
        d = curve[j - 1] - 2 * curve[j] + curve[j + 1]
        if d < 0:
            lag += 0.5 * (curve[j - 1] - curve[j + 1]) / d
    return round(lag * 10, 1), round(float(curve[j]), 3), j in (0, 1, len(curve) - 2, len(curve) - 1)


def demean(x):
    return x - np.nanmean(x)


def prep(x):
    return x - moving_avg(x, int(DETREND_S / HOP))


def null_p(fn, m, r, null_env, start_s, seed=5):
    """p = share of OTHER vocal stretches of the same song giving r ≥ the real r (same mouth). A null stretch must not
    overlap the scene's own window (R5 only avoided ±3 s; with a 30 s song excerpt the "other" stretch overlaps the very
    line being sung). None when < 10 stretches are usable — a short song (a 30 s chorus excerpt) usually has too few,
    like the R5 raw-clip group."""
    rnd = random.Random(seed)
    n, hits, tried = len(m), 0, 0
    span = len(null_env) - n - 2 * MAXLAG
    pm, thr = fn(m), 0.12 * np.percentile(null_env, 95)
    for _ in range(NULL_DRAWS):
        if span <= 0:
            break
        t0 = rnd.randint(MAXLAG, MAXLAG + span) * HOP
        if abs(t0 - start_s) < n * HOP:
            continue
        e = env_on_grid(null_env, t0, n)
        if np.nanmean(e > thr) < 0.3:
            continue
        c = ccf(pm, fn(e))
        if np.all(np.isnan(c)):
            continue
        tried += 1
        hits += float(np.nanmax(c)) >= r
    return (round((hits + 1) / (tried + 1), 3) if tried >= 10 else None), tried


def measure(m, vs, null_env=None, start_s=0.0):
    """Peaks at both scales: keys `phrase_*` (phrase scale) and `syll_*` (syllable scale). ``vs``: one or more vocal
    envelopes on the SAME timeline (vocals separated from the original song and from the clip's own audio when the two
    match) — the correlation curves are averaged to reduce vocal-separation noise."""
    res = {}
    for tag, fn in (("phrase", demean), ("syll", prep)):
        with warnings.catch_warnings():  # nanmean over all-NaN cells (edges) is expected
            warnings.simplefilter("ignore", RuntimeWarning)
            curve = np.nanmean([ccf(fn(m), fn(v)) for v in vs], axis=0)
        lag, r, edge = peak(curve)
        res.update({f"{tag}_ms": lag, f"{tag}_r": r, f"{tag}_edge": edge})
        if tag == "phrase" and null_env is not None and r is not None:
            res["phrase_p"], res["phrase_p_n"] = null_p(fn, m, r, null_env, start_s)
    return res
