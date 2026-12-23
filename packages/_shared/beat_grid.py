"""Beat grid shared by the packages that cut to music (sketch-to-video, dance-to-video). $0, standard library.

Input is the `song.json` used by mv-storyboard (schema mv-song/1, written by mv-song-analysis): `beats_ms`,
`downbeats_ms`, `duration_ms`, `downbeat_phase_reliable`. This module does NOT analyse music — it only places cuts on
the grid that is already there.

  read_grid(song)                          → Grid(beats_s, downbeats_s, duration_s, downbeat_reliable)
  cuts_on_beats(grid, beats_per_shot, …)   → cut times: each shot lasts N beats, starting on a downbeat
  split_blocks(grid, block_beats, cap_s)   → blocks of many beats, bounded by downbeats, clamped to ≤ cap seconds
                                             (the 4×8 dance blocks of dance-to-video)
  nearest_beat(grid, t)                    → (nearest beat, offset in seconds)
"""
import bisect
from dataclasses import dataclass


@dataclass
class Grid:
    beats: list          # seconds, ascending
    downbeats: list      # seconds, an (approximate) subset of beats
    duration: float      # seconds
    downbeat_reliable: bool   # False ⇒ downbeats are just beats[::4], the downbeat phase is uncertain

    @property
    def period(self):
        """Median beat period (seconds)."""
        d = sorted(b - a for a, b in zip(self.beats, self.beats[1:]))
        return d[len(d) // 2] if d else 0.0


def read_grid(song):
    """song.json dict → Grid. No downbeats ⇒ use beats[::4] and mark the phase as unreliable."""
    beats = sorted(x / 1000 for x in song.get("beats_ms") or [])
    if len(beats) < 2:
        raise ValueError("song.json has no beats_ms (≥ 2 beats) — run mv-song-analysis first")
    downs = sorted(x / 1000 for x in song.get("downbeats_ms") or [])
    reliable = bool(song.get("downbeat_phase_reliable", bool(downs)))
    if not downs:
        downs, reliable = beats[::4], False
    dur = (song.get("duration_ms") or song.get("source", {}).get("duration_ms") or beats[-1] * 1000) / 1000
    return Grid(beats, downs, dur, reliable)


def beat_index(grid, t, tolerance=0.002):
    """Index of the beat at t (±tolerance seconds), or None."""
    i = bisect.bisect_left(grid.beats, t - tolerance)
    return i if i < len(grid.beats) and abs(grid.beats[i] - t) <= tolerance else None


def nearest_beat(grid, t):
    """(nearest beat, signed offset = t − beat)."""
    i = bisect.bisect_left(grid.beats, t)
    cands = [grid.beats[j] for j in (i - 1, i) if 0 <= j < len(grid.beats)]
    b = min(cands, key=lambda x: abs(t - x))
    return b, t - b


def downbeat_from(grid, t):
    """First downbeat ≥ t (seconds) that also lies on the beat grid; None if there is none."""
    for d in grid.downbeats:
        if d >= t - 1e-6:
            i = beat_index(grid, d, tolerance=0.03)
            if i is not None:
                return grid.beats[i]
    return None


def cuts_on_beats(grid, beats_per_shot, from_s=0.0, max_shot_s=1.5, hold=None):
    """Place consecutive shots on the beat grid.

    beats_per_shot: beats per shot (e.g. [1, 2, 1, …, 8]). hold: set of shot indexes allowed to run past the cap (the
    final held shot). Shots start on the first downbeat ≥ from_s. A non-held shot longer than `max_shot_s` ⇒ its beat
    count is lowered (minimum 1).

    Returns {"t0", "t1", "shots": [{"i", "t0", "t1", "n_beats", "first_beat"}], "warnings": [..]}.
    Raises ValueError when the song runs out of beats or a single beat is already over the cap (music too slow for
    fast cuts).
    """
    hold = set(hold or ())
    t0 = downbeat_from(grid, from_s)
    if t0 is None:
        raise ValueError(f"no downbeat after {from_s:.2f} s")
    i = beat_index(grid, t0)
    shots, warnings = [], []
    for k, n in enumerate(beats_per_shot):
        n = int(n)
        if n < 1:
            raise ValueError(f"shot {k + 1}: beat count must be ≥ 1")
        if k not in hold:
            while n > 1 and i + n < len(grid.beats) and grid.beats[i + n] - grid.beats[i] >= max_shot_s:
                n -= 1
            if i + 1 < len(grid.beats) and grid.beats[i + 1] - grid.beats[i] >= max_shot_s:
                raise ValueError(f"1 beat = {grid.beats[i + 1] - grid.beats[i]:.2f} s ≥ {max_shot_s} s: the music is too "
                                 f"slow to cut under {max_shot_s} s on the beat")
            if n != int(beats_per_shot[k]):
                warnings.append(f"shot {k + 1}: {beats_per_shot[k]} beats exceed {max_shot_s} s ⇒ lowered to {n}")
        if i + n >= len(grid.beats):
            raise ValueError(f"the song runs out of beats at shot {k + 1} (needs {sum(map(int, beats_per_shot))} beats from {t0:.2f} s)")
        shots.append({"i": k + 1, "t0": round(grid.beats[i], 4), "t1": round(grid.beats[i + n], 4), "n_beats": n,
                      "first_beat": i})
        i += n
    if not grid.downbeat_reliable:
        warnings.append("downbeat phase unreliable (song.json downbeat_phase_reliable=false): cuts are still on the beat, "
                        "but the first shot may not land on the downbeat — listen again")
    return {"t0": shots[0]["t0"], "t1": shots[-1]["t1"], "shots": shots, "warnings": warnings}


def split_blocks(grid, block_beats=32, cap_s=15.0, step_down=8, from_s=0.0, to_s=None):
    """Split [from_s, to_s] into blocks bounded by downbeats, `block_beats` beats each, clamped to ≤ cap_s seconds.

    A block over the cap ⇒ drop `step_down` beats (one eight-count) at a time until it fits; still too long ⇒ ValueError.
    The last block may be shorter (up to the end of the range). Returns [{"i", "t0", "t1", "n_beats"}].
    """
    to_s = grid.duration if to_s is None else to_s
    t = downbeat_from(grid, from_s)
    if t is None:
        return []
    i, out = beat_index(grid, t), []
    n = block_beats
    # the first block's tempo sets the block size for the whole range: slow ⇒ 3 eight-counts, then 2…
    while n - step_down > 0 and grid.beats[min(i + n, len(grid.beats) - 1)] - grid.beats[i] > cap_s + 1e-6:
        n -= step_down
    while i < len(grid.beats) - 1 and grid.beats[i + 1] <= to_s + 1e-6:
        j = min(i + n, len(grid.beats) - 1)
        while j > i + 1 and grid.beats[j] > to_s + 1e-6:
            j -= 1
        if grid.beats[j] - grid.beats[i] > cap_s + 1e-6:
            raise ValueError(f"block {len(out) + 1}: {j - i} beats = {grid.beats[j] - grid.beats[i]:.2f} s > cap "
                             f"{cap_s} s even after lowering — the music is too slow for {block_beats}-beat blocks")
        out.append({"i": len(out) + 1, "t0": round(grid.beats[i], 4), "t1": round(grid.beats[j], 4), "n_beats": j - i})
        i = j
    return out
