"""Beat grid → BPM + eight-counts of a choreography video. Standard library; reuses packages/_shared/beat_grid.

Eight-count = 8 beats starting on a downbeat ("5-6-7-8, 1…"): beat_grid.split_blocks(grid, 8, …) is exactly this
split. Only WHOLE 8-beat phrases count; the leftover at the end of the video is dropped.
"""
import _paths  # noqa: F401  (puts packages/_shared on sys.path)
import beat_grid


def summarize(song, from_s=0.0):
    """song.json-style dict (beats_ms, downbeats_ms, duration_ms, downbeat_phase_reliable) → tempo summary.

    from_s: the first eight-count starts at the first downbeat ≥ from_s (a person confirmed the '1' by ear:
    set_start + from_s).
    """
    grid = beat_grid.read_grid(song)
    phrases = [c for c in beat_grid.split_blocks(grid, block_beats=8, cap_s=1e9, from_s=from_s) if c["n_beats"] == 8]
    period = grid.period
    warnings = []
    if not grid.downbeat_reliable:
        warnings.append("downbeat phase not reliable (beats[::4]): the '1' of the eight-count may be off by 1–3 beats — "
                        "listen again or set it by hand with `--start`")
    if not phrases:
        warnings.append("no whole eight-count (is the video shorter than 8 beats?)")
    return {"bpm": round(60.0 / period, 2) if period else 0.0, "start_s": phrases[0]["t0"] if phrases else 0.0,
            "n_phrases": len(phrases), "phrases": phrases, "downbeat_reliable": grid.downbeat_reliable, "duration_s": round(grid.duration, 3),
            "warnings": warnings}


def eight_count_for_entry(summary, source="measure-tempo"):
    """The `eight_count` part written into a library entry."""
    return {"start_s": summary["start_s"], "n_phrases": summary["n_phrases"], "source": source,
            "downbeat_reliable": summary["downbeat_reliable"]}


def set_start(song, start_s):
    """A listener confirms the '1' of the eight-count at second `start_s` ⇒ rebuild downbeats every 4 beats from the
    nearest beat.

    Returns (new song, second of the confirmed beat) — pass that second to summarize(…, from_s=…)."""
    beats = sorted(song.get("beats_ms") or [])
    if not beats:
        raise ValueError("no beats_ms")
    i0 = min(range(len(beats)), key=lambda i: abs(beats[i] - start_s * 1000))
    downs = [b for i, b in enumerate(beats) if (i - i0) % 4 == 0]
    return {**song, "downbeats_ms": downs, "downbeat_phase_reliable": True}, beats[i0] / 1000


def bpm_regression(beats_ms):
    """BPM = 60 / regression slope of beat times over index — less quantization than the median gap (beat_this
    outputs times on a 20 ms grid ⇒ a 480 ms median = 125 BPM for a 124 BPM song). Standard library. < 3 beats ⇒ 0."""
    n = len(beats_ms)
    if n < 3:
        return 0.0
    mx, my = (n - 1) / 2, sum(beats_ms) / n
    slope = sum((i - mx) * (b - my) for i, b in enumerate(beats_ms)) / sum((i - mx) ** 2 for i in range(n))
    return round(60000.0 / slope, 2) if slope > 0 else 0.0
