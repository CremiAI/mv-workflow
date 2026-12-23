"""Stage ③ — split the song into SING / DANCE segments on eight-count boundaries, split dance segments into blocks
≤ the Seedance cap, and place the choreography window (the joined depth/pose video) on each block by BEAT INDEX.
Standard library only, $0, tested.

  phrase_starts(grid)                         → beat index that opens each eight-count (from the first downbeat)
  sing_dance_segments(grid, sections, roles)  → [{kind: dance|sing, i0, i1, t0, t1, labels}] — sing↔dance boundaries
                                                 on eight-count boundaries
  split_blocks(grid, segments, …)             → [{i, kind, i0, i1, t0, t1, n_beats, length_s}] — 4×8 blocks, split
                                                 evenly, ≤ the cap
  place_choreo(grid, blocks, choreo_bpm, mode) → adds {choreo_t0, choreo_t1, speed, offset_ms} to dance blocks
  clip_position(join_plan, t)                 → (id, second in the library clip) for second t of the joined video
                                                 (end-pose check)
"""
import math

try:
    import beat_grid
except ImportError:  # running tests: packages/_shared is not on sys.path yet
    import os
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "_shared"))
    import beat_grid

DEFAULT_ROLE = "dance"          # section label not listed in `roles` ⇒ dance (a pure dance MV)
GEN_MIN_S = 4.0          # shortest video model length is 4 s (list_video_models)


def phrase_starts(grid, from_s=0.0):
    """Beat index that starts each eight-count, anchored at the first downbeat ≥ from_s."""
    t = beat_grid.downbeat_from(grid, from_s)
    if t is None:
        raise ValueError(f"no downbeat after {from_s:.2f} s")
    return list(range(beat_grid.beat_index(grid, t), len(grid.beats), 8))


def _nearest(starts, grid, t):
    return min(starts, key=lambda i: abs(grid.beats[i] - t))


def sing_dance_segments(grid, sections, roles=None, from_s=0.0, to_s=None):
    """sections (song.json: start_ms, end_ms, label) → contiguous segments, one kind each, boundaries on the NEAREST
    eight-count.

    roles: {label: "dance" | "sing" | "skip"}; a label not in roles ⇒ DEFAULT_ROLE. No sections ⇒ the whole song is dance.
    A swallowed segment (shorter than half a phrase, so its boundaries coincide) disappears; two adjacent segments of the
    same kind are merged.
    """
    roles = roles or {}
    starts = [i for i in phrase_starts(grid, from_s) if to_s is None or grid.beats[i] <= to_s + 1e-6]
    if len(starts) < 2:
        raise ValueError("the song has less than one eight-count in the chosen range")
    secs = sorted(sections or [], key=lambda s: s["start_ms"]) or \
        [{"start_ms": 0, "end_ms": grid.duration * 1000, "label": "song"}]
    out = []
    for s in secs:
        a = _nearest(starts, grid, max(s["start_ms"] / 1000, grid.beats[starts[0]]))
        b = _nearest(starts, grid, min(s["end_ms"] / 1000, grid.beats[starts[-1]]))
        kind = roles.get(s["label"], DEFAULT_ROLE)
        if b <= a or kind == "skip":
            continue
        if out and out[-1]["kind"] == kind and out[-1]["i1"] == a:
            out[-1]["i1"] = b
            out[-1]["labels"].append(s["label"])
        elif out and out[-1]["i1"] > a:   # rounded boundaries overlap ⇒ the next segment starts where the previous one ends
            if b > out[-1]["i1"]:
                out.append({"kind": kind, "i0": out[-1]["i1"], "i1": b, "labels": [s["label"]]})
        else:
            out.append({"kind": kind, "i0": a, "i1": b, "labels": [s["label"]]})
    for d in out:
        d["t0"], d["t1"] = round(grid.beats[d["i0"]], 4), round(grid.beats[d["i1"]], 4)
    return out


def max_block_beats(grid, i0, block_beats=32, cap_s=15.0):
    """Largest beat count (a multiple of 8, ≤ block_beats) that keeps a block starting at beat i0 within the cap."""
    n = block_beats
    while n > 8 and grid.beats[min(i0 + n, len(grid.beats) - 1)] - grid.beats[i0] > cap_s + 1e-6:
        n -= 8
    if grid.beats[min(i0 + n, len(grid.beats) - 1)] - grid.beats[i0] > cap_s + 1e-6:
        raise ValueError(f"a single eight-count is already longer than {cap_s} s — the music is too slow for dance blocks")
    return n


def split_evenly(total_phrases, max_phrases):
    """Split total_phrases eight-counts into the fewest blocks (each ≤ max_phrases), block sizes differ by ≤ 1 phrase.
    Avoids a 1-phrase tail block (≈ 3.7 s < the model's 4 s minimum): 5 phrases / max 4 ⇒ 3 + 2, not 4 + 1."""
    k = math.ceil(total_phrases / max_phrases)
    base, extra = divmod(total_phrases, k)
    return [base + 1] * extra + [base] * (k - extra)


def split_blocks(grid, segments, block_beats=32, cap_s=15.0):
    """Segments (sing_dance_segments) → blocks. Dance and sing blocks follow the same cap rule (one model call ≤ cap_s)."""
    out, warnings = [], []
    for d in segments:
        n = max_block_beats(grid, d["i0"], block_beats, cap_s)
        i = d["i0"]
        for n_phrases in split_evenly((d["i1"] - d["i0"]) // 8, n // 8):
            j = i + 8 * n_phrases
            length = grid.beats[j] - grid.beats[i]
            if length > cap_s + 1e-6:     # tempo speeds up mid-segment: drop one phrase
                j -= 8
                length = grid.beats[j] - grid.beats[i]
            k = {"i": len(out) + 1, "kind": d["kind"], "i0": i, "i1": j, "t0": round(grid.beats[i], 4),
                 "t1": round(grid.beats[j], 4), "n_beats": j - i, "length_s": round(length, 4), "labels": d["labels"]}
            if length < GEN_MIN_S:
                warnings.append(f"block {k['i']} is only {length:.2f} s < {GEN_MIN_S} s (model minimum) — merge it by hand")
            out.append(k)
            i = j
    return out, warnings


def place_choreo(grid, blocks, choreo_bpm, mode="continue", offset_s=0.0, choreo_start_s=0.0):
    """Place the choreography window on each DANCE block. Anchored by beat index (not seconds) so it still fits when
    the song's tempo drifts slightly.

    mode "continue" (joined library choreography): each dance block takes the next unused phrases — sing blocks in
      between use no choreography. choreo_start_s = second of the first '1' in the choreography video (pick-choreo's
      joined video: 0).
    mode "song-synced" (your own footage, already synced): choreography second = song second − offset_s (sync.py),
      speed = 1.
    Adds: choreo_t0, choreo_t1 (seconds in the choreography video), speed (= choreography length / block length: play
    faster/slower so both ends land on a beat), offset_ms (largest gap in the block between the song's beats and the
    choreography's even grid — tempo drift).
    """
    period = 60.0 / choreo_bpm
    used = 0
    for k in blocks:
        if k["kind"] != "dance":
            continue
        if mode == "song-synced":
            k["choreo_t0"], k["choreo_t1"], k["speed"] = round(k["t0"] - offset_s, 4), round(k["t1"] - offset_s, 4), 1.0
            k["offset_ms"] = 0.0
            continue
        c0 = choreo_start_s + used * period
        c1 = c0 + k["n_beats"] * period
        speed = (c1 - c0) / k["length_s"]
        drift = max(abs((grid.beats[k["i0"] + j] - grid.beats[k["i0"]]) * speed - j * period) for j in range(k["n_beats"] + 1))
        k.update({"choreo_t0": round(c0, 4), "choreo_t1": round(c1, 4), "speed": round(speed, 5),
                  "offset_ms": round(drift / speed * 1000, 1)})
        used += k["n_beats"]
    return {"choreo_beats_needed": used, "choreo_phrases_needed": math.ceil(used / 8)}


def clip_position(join_plan, t):
    """Second t of the joined video (pick-choreo) → (entry id, second in that entry's original clip). None when t is
    outside the joined video."""
    for d in join_plan.get("segments") or []:
        if d["out_t0"] - 1e-6 <= t <= d["out_t1"] + 1e-6:
            return d["id"], round(d["t0"] + (t - d["out_t0"]) * d["speed"], 4)
    return None


def arms_raised(frame_people, margin=0.05):
    """One pose frame (list of people, each 33 points [x, y, conf]) → does anyone have an arm raised above the head.
    A wrist (15, 16) higher than the nose (0) by more than `margin` (normalised coordinates, y points down) with enough
    confidence (≥ 0.5)."""
    for p in frame_people or []:
        if len(p) < 17 or p[0][2] < 0.5:
            continue
        if any(p[w][2] >= 0.5 and p[w][1] < p[0][1] - margin for w in (15, 16)):
            return True
    return False
