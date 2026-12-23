"""Confirm the BPM by ear: hand tap times (tap-tempo) → BPM + second of the '1' beat, dropping missed/stray taps.
Standard library, tested.

The BPM estimated from motion is weak on real videos (P1: 1/5 within ±4 %) ⇒ a person watches the click preview, taps
along, the machine runs a regression.
"""


def bpm_from_taps(taps, compare_bpm=None):
    """taps: seconds of the taps (ascending, ≥ 4). Returns {bpm, start_s, offset_ms (RMS around the regression line), n,
    dropped, hint}.

    Assigns beat indexes from the median gap (a tap that skips a beat still gets the right index), fits t = a + i·p,
    drops taps off by > 35 % of the period, then fits again. compare_bpm: the BPM on record (e.g. estimated from
    motion) ⇒ a hint when the taps come out at ½ or ×2.
    """
    t = sorted(float(x) for x in taps)
    if len(t) < 4:
        raise ValueError("needs ≥ 4 taps")
    gaps = sorted(b - a for a, b in zip(t, t[1:]) if b - a > 0.15)
    if not gaps:
        raise ValueError("the taps are too close together")
    p = gaps[len(gaps) // 2]
    idx = [round((x - t[0]) / p) for x in t]
    a, p = _regress(idx, t)
    kept = [(i, x) for i, x in zip(idx, t) if abs(x - (a + i * p)) <= 0.35 * p]
    dropped = len(t) - len(kept)
    if len(kept) >= 4 and dropped:
        a, p = _regress([i for i, _ in kept], [x for _, x in kept])
    offset = (sum((x - (a + i * p)) ** 2 for i, x in kept) / len(kept)) ** 0.5
    bpm = 60.0 / p
    hint = None
    if compare_bpm:
        for k, label in ((2.0, "×2"), (0.5, "½")):
            if abs(bpm - compare_bpm * k) / (compare_bpm * k) <= 0.04:
                hint = f"taps came out at {label} the recorded BPM ({compare_bpm:g}) — half/double-time dancing; the library filter handles both"
    return {"bpm": round(bpm, 2), "start_s": round(a, 3), "offset_ms": round(offset * 1000, 1), "n": len(kept), "dropped": dropped,
            "hint": hint}


def _regress(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        raise ValueError("needs taps on ≥ 2 different beats")
    p = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return my - p * mx, p


def click_expr(bpm, start_s):
    """ffmpeg aevalsrc: a click on every beat; the '1' of each eight-count is higher + louder (so the listener hears
    where the phrase starts)."""
    p = 60.0 / bpm
    phase_expr = f"mod(t-{start_s:.4f},{p:.6f})"
    n = f"floor((t-{start_s:.4f})/{p:.6f})"
    return (f"if(gte(t,{start_s:.4f}),if(eq(mod({n},8),0),0.9*sin(2*PI*1760*t),0.45*sin(2*PI*880*t))"
            f"*exp(-60*{phase_expr}),0)")
