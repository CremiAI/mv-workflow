"""PER-FRAME camera path for the previs + beat grid (HUD). Python computes everything, the Three.js page only draws ⇒
beat alignment is testable, independent of the browser. Standard library, $0.

  cut_frames(block, shots, fps)            → frame index where each shot starts (the cut) — round(seconds × fps)
  trajectory(block, shots, fps, dancers)   → [{p, t, f, shot, count, phrase, on_beat, phase}] per frame
"""
import bisect
import math

from _camera_plan import look_at, params


def _ease(u):
    """ease-in-out (camera accelerates then brakes, no jerk at the start/end of a shot)."""
    return u * u * (3 - 2 * u)


def frame_count(block, fps):
    return int(round(block["length_s"] * fps))


def cut_frames(block, shots, fps):
    return [int(round((s["t0"] - block["t0"]) * fps)) for s in shots]


def trajectory(block, shots, fps=24, dancers=1, flash_s=0.09):
    """Per frame: camera p/t/f; shot (1-based); count 1–8 (beat within the eight-count); phrase 1–4; on_beat = frame
    within `flash_s` after a beat (HUD flash); phase 0–1 within the beat (the block figure bounces on the beat)."""
    n = frame_count(block, fps)
    beats = [b - block["t0"] for b in block["beats"]]
    starts = cut_frames(block, shots, fps) + [n]
    keys = [params(s, dancers) for s in shots]
    out, s = [], 0
    for f in range(n):
        while s + 1 < len(shots) and f >= starts[s + 1]:
            s += 1
        u = _ease(min(1.0, (f - starts[s]) / max(1, starts[s + 1] - starts[s] - 1)))
        k0, k1 = keys[s]
        k = {x: k0[x] + (k1[x] - k0[x]) * u for x in k0}
        t = f / fps
        j = max(0, bisect.bisect_right(beats, t + 1e-9) - 1)
        b0 = beats[j]
        b1 = beats[j + 1] if j + 1 < len(beats) else b0 + (beats[-1] - beats[0]) / max(1, len(beats) - 1)
        phase = (t - b0) / (b1 - b0) if b1 > b0 else 0.0
        if shots[s]["camera"] == "handheld":           # shake on the beat: dip on the beat, sway sideways every half beat
            k["y"] += -0.05 * math.sin(math.pi * phase)
            k["offset"] += 0.04 * math.sin(2 * math.pi * (j + phase) / 2)
        v = look_at(k)
        v.update({"shot": s + 1, "count": j % 8 + 1, "phrase": j // 8 + 1, "on_beat": t - b0 < flash_s,
                  "phase": round(phase, 4)})
        out.append(v)
    return out


def cut_offset_ms(block, shots, fps):
    """How many ms each cut (frame) is off the beat — at most ½ frame from rounding."""
    return [round((c / fps - (s["t0"] - block["t0"])) * 1000, 2) for c, s in zip(cut_frames(block, shots, fps), shots)]
