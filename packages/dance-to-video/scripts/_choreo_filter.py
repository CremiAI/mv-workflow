"""Pick choreography for a NEW song (use case 3 — no choreography): filter by BPM (including half/double tempo),
energy, number of dancers, length; rank the cleanest sources first; join several segments on eight-count boundaries
to reach the length needed. Standard library, $0.
"""
import json

from _library import TEMPO_FACTORS, RISK_LEVELS

def match_bpm(entry_bpm, song_bpm, tolerance_pct=4.0, factors=TEMPO_FACTORS):
    """Best-matching tempo factor within the tolerance (%), or None.

    Returns {"factor", "bpm_converted", "offset_pct", "speed"}: speed = playback speed of the choreography video so it
    fits the song (1.03 = 3 % faster). When two factors are both within tolerance, the smaller offset wins; on a tie,
    ×1 (listed first in TEMPO_FACTORS).
    """
    best = None
    for k in factors:
        converted = entry_bpm * k
        offset_pct = abs(converted - song_bpm) / song_bpm * 100
        if offset_pct <= tolerance_pct + 1e-9 and (best is None or offset_pct < best["offset_pct"] - 0.01):
            best = {"factor": k, "bpm_converted": round(converted, 2), "offset_pct": round(offset_pct, 2),
                   "speed": round(song_bpm / converted, 4)}
    return best


def find(entries, text=None, bpm=None, tolerance_pct=4.0, styles=None, dancers=None, max_risk=None,
        energy=None, max_difficulty=None, min_length=None, include_unfinished=False):
    """Filter + rank: low risk first (cleanest sources preferred), then smallest BPM offset. Returns
    [(entry, match|None)]. By default only 'ready' entries (depth done, tempo measured)."""
    out = []
    for m in entries:
        if m.get("hidden") or (not include_unfinished and m.get("status", "ready") != "ready"):
            continue
        if text and text.lower() not in json.dumps(m, ensure_ascii=False).lower():
            continue
        if styles and not set(styles) & set(m["styles"]):
            continue
        if dancers is not None and m["dancers"] != dancers:
            continue
        if max_risk and RISK_LEVELS.index(m["risk"]) > RISK_LEVELS.index(max_risk):
            continue
        if energy and not energy[0] <= m["energy"] <= energy[1]:
            continue
        if max_difficulty and m["difficulty"] > max_difficulty:
            continue
        if min_length and m["duration_s"] < min_length:
            continue
        k = None
        if bpm and m.get("bpm"):
            k = match_bpm(m["bpm"], bpm, tolerance_pct)
            if k is None:
                continue
        out.append((m, k))
    out.sort(key=lambda x: (RISK_LEVELS.index(x[0]["risk"]), x[1]["offset_pct"] if x[1] else 0, x[0]["id"]))
    return out


def join_plan(candidates, song_bpm, phrases_needed, max_segments=6):
    """Join choreography segments to reach `phrases_needed` eight-counts OF THE SONG (8 beats at song_bpm). Always cuts
    on eight-count boundaries.

    candidates: [(entry, match)] already filtered + ranked (find(..., bpm=song_bpm)). Each segment takes all the whole
    phrases the entry has (counted in song phrases after the speed change), best entry first; out of candidates and
    still short ⇒ cycle around (warns about repeated moves).
    Returns {"segments": [{id, t0, t1 (seconds in the clip), speed, factor, n_phrases, out_t0, out_t1 (seconds in the
             joined video), clip_length_s}],
             "n_phrases": covered, "missing": still missing, "length_s", "warnings": [...]}.
    """
    song_phrase_s = 8 * 60.0 / song_bpm
    segments, remaining, i, out_t, warnings = [], int(phrases_needed), 0, 0.0, []
    usable = [(m, k) for m, k in candidates if k and (m.get("eight_count") or {}).get("n_phrases", 0) > 0]
    while remaining > 0 and usable and len(segments) < max_segments and i < len(usable) * 3:
        m, k = usable[i % len(usable)]
        u = song_phrase_s * k["speed"]                    # 1 song phrase = u seconds in the source clip
        start = m["eight_count"]["start_s"]
        avail = int((m["duration_s"] - start + 1e-6) // u)
        i += 1
        if avail < 1:
            continue
        if i > len(usable):
            warnings.append(f"repeating {m['id']} — the library does not have enough matching segments to avoid repeats")
        n = min(avail, remaining)
        segments.append({"id": m["id"], "t0": round(start, 3), "t1": round(start + n * u, 3), "speed": k["speed"],
                     "factor": k["factor"], "n_phrases": n, "out_t0": round(out_t, 3), "out_t1": round(out_t + n * song_phrase_s, 3),
                     "clip_length_s": m["duration_s"]})
        out_t += n * song_phrase_s
        remaining -= n
    if remaining > 0:
        warnings.append(f"still missing {remaining} eight-counts — loosen --tolerance-pct / --energy, raise "
                    "--max-segments, or add choreography to the library")
    return {"segments": segments, "n_phrases": int(phrases_needed) - remaining, "missing": remaining, "length_s": round(out_t, 3), "warnings": warnings}
