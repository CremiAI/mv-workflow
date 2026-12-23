#!/usr/bin/env python3
"""Snap cut times to the music's beat (free, local). Lyric timing never moves.

  python3 beats.py <project_dir>      # show how every edl / Shorts cut would move, change nothing

render.py calls snap_project() on its own: each cut in `edl` (and inside each Short) moves to the nearest
downbeat, else the nearest beat, if one is within `window` seconds; otherwise it stays where it is. Lyrics come
from timed_lines.json and are not touched; transitions stay centred on the (snapped) cut, so they land on the
beat. The first cut of the video and of each Short never moves, and no shot gets shorter than `min_shot` s.

Beats: librosa (`python3 -m pip install librosa`). librosa finds beats well but guesses bar starts only about
half the time, so with librosa cuts snap to beats; if the optional `beat_this` package is installed, its real
downbeats are preferred. Cached in build/beats.json, redone when the song changes. librosa missing: nothing snaps,
render.py says so and renders the cuts as written.

Switch it off in project.json:  "beat_snap": false     (or tune: "beat_snap": {"window": 0.1, "min_shot": 1.0})
"""
import json
import os
import sys

DEFAULTS = {"window": 0.15, "min_shot": 0.8}


def config(P):
    """None when switched off, else the settings dict."""
    c = P.get("beat_snap", True)
    if c is False or (isinstance(c, dict) and c.get("enabled") is False):
        return None
    return dict(DEFAULTS, **(c if isinstance(c, dict) else {}))


def beat_grid(song, cache="build/beats.json"):
    """{"engine", "beats": [s], "downbeats": [s] (empty when unreliable)} or None if no beat tracker."""
    st = os.stat(song); key = f"{os.path.abspath(song)}|{st.st_size}|{int(st.st_mtime)}"
    if os.path.exists(cache):
        g = json.load(open(cache, encoding="utf-8"))
        if g.get("key") == key:
            return g
    g = None
    try:                                              # optional: real downbeats
        from beat_this.inference import File2Beats
        b, d = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)(song)
        g = {"engine": "beat_this", "beats": [round(float(t), 3) for t in b], "downbeats": [round(float(t), 3) for t in d]}
    except Exception:
        try:
            import librosa
            y, sr = librosa.load(song, sr=22050, mono=True)
            _, t = librosa.beat.beat_track(y=y, sr=sr, units="time")
            g = {"engine": "librosa", "beats": [round(float(x), 3) for x in t], "downbeats": []}
        except Exception:                             # not installed, or the song cannot be read: no snapping
            return None
    g["key"] = key
    os.makedirs(os.path.dirname(cache) or ".", exist_ok=True)
    json.dump(g, open(cache, "w", encoding="utf-8"))
    return g


def snap_times(times, grid, window=0.15, min_shot=0.8, lock_first=True):
    """New list of cut times + [(old, new, why)]. Order is kept; a move that would make a shot shorter than
    min_shot (against the previous snapped cut or the next original cut) is refused."""
    out, moves = [], []
    beats, downs = grid.get("beats", []), grid.get("downbeats", [])
    for i, t in enumerate(times):
        new, why = t, "kept (no beat within window)"
        if i == 0 and lock_first:
            new, why = t, "kept (first cut)"
        else:
            for kind, pool in (("downbeat", downs), ("beat", beats)):
                near = [b for b in pool if abs(b - t) <= window]
                if near:
                    cand = min(near, key=lambda b: abs(b - t))
                    prev = out[-1] if out else None
                    nxt = times[i + 1] if i + 1 < len(times) else None
                    if (prev is not None and cand - prev < min_shot) or (nxt is not None and nxt - cand < min_shot):
                        why = f"kept ({kind} would make a shot < {min_shot}s)"
                        continue
                    new, why = round(cand, 3), kind
                    break
        out.append(new); moves.append((t, new, why))
    return out, moves


def snap_project(P, song):
    """(edl, shorts, fx_override, report lines) with snapped cut times; inputs returned unchanged when off."""
    edl, shorts, fxo = [list(e) for e in P["edl"]], [dict(s) for s in P.get("shorts", [])], dict(P.get("fx_override", {}))
    c = config(P)
    if c is None:
        return edl, shorts, fxo, ["beat snap: off (project.json \"beat_snap\": false)"]
    g = beat_grid(song)
    if g is None:
        return edl, shorts, fxo, ["beat snap: skipped, librosa is not installed (python3 -m pip install librosa) "
                                  "or could not read the song; cuts render as written"]
    report = [f"beat snap: {g['engine']}, {len(g['beats'])} beats, window ±{c['window']}s"
              + ("" if g["downbeats"] else " (beats only: downbeats need beat_this)")]
    times, moves = snap_times([e[0] for e in edl], g, c["window"], c["min_shot"])
    remap = {}
    for e, t, (old, new, why) in zip(edl, times, moves):
        e[0] = t; remap[round(old, 2)] = new
        if new != old:
            report.append(f"  cut {old:7.2f} -> {new:7.2f}  ({why}, {1000 * (new - old):+.0f} ms)")
    for k in list(fxo):                               # keep per-cut transition overrides on their cut
        if round(float(k), 2) in remap:               # render.py looks them up by round(cut, 2)
            fxo[str(round(remap[round(float(k), 2)], 2))] = fxo.pop(k)
    for sh in shorts:
        cuts = [list(c2) for c2 in sh["cuts"]]
        st, sm = snap_times([c2[0] for c2 in cuts], g, c["window"], c["min_shot"])
        for c2, t in zip(cuts, st):
            c2[0] = t
        sh["cuts"] = cuts
        report.append(f"  Short {sh.get('name')}: {sum(1 for o, n, _ in sm if n != o)}/{len(sm)} cuts moved")
    moved = sum(1 for o, n, _ in moves if n != o)
    report.append(f"beat snap: {moved}/{len(moves)} cuts moved; lyric timing unchanged")
    return edl, shorts, fxo, report


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _env  # noqa: E402  (v2.1: run inside the skill's env made by setup.py)
    _env.ensure()
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    os.chdir(os.path.abspath(sys.argv[1]))
    P = json.load(open("project.json", encoding="utf-8"))
    if not P.get("edl"):
        print("project.json has no edl yet"); sys.exit(1)
    print("\n".join(snap_project(P, P["song"])[3]))
