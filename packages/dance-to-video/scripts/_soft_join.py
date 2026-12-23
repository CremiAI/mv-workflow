"""Soft-join choreography segments on the beat: each seam is a cross-fade (xfade) `soft_join_beats` beats long whose
CENTRE sits exactly on the join beat (an eight-count boundary). Each segment is extended by half a cross-fade at both
ends (taken from the original clip when it has material left) ⇒ the joined video keeps its exact length and no beat
after a seam slips. Standard library only, tested.

  xfade_plan(segments, song_bpm, soft_join_beats) → {"segments": [{…, cut_t0, cut_t1}], "joins": [{k, d, offset, center}]}
  filter_graph(plan, fps, w, h)                   → ffmpeg filtergraph (trim → speed → xfade/concat)
"""


def xfade_plan(segments, song_bpm, soft_join_beats=0.5, fps=24):
    """segments: pick-choreo's join plan (id, t0, t1, speed, out_t0, out_t1, clip_length_s?).

    Seam k (between segments k-1 and k) is at output second J = segments[k].out_t0. Half cross-fade h = min(desired
    half, material left after t1 of the previous segment, material left before t0 of the next) — converted to
    joined-video seconds by dividing by speed. Two continuous segments of the same clip (same id, previous t1 = next
    t0), or a cross-fade shorter than 2 frames ⇒ h = 0 (hard cut exactly on the beat).
    Cross-fade [J − h, J + h] (offset = J − h).
    """
    half = soft_join_beats * 60.0 / song_bpm / 2
    out = [dict(d) for d in segments]
    joins = []
    for k in range(1, len(out)):
        a, b = out[k - 1], out[k]
        if a["id"] == b["id"] and abs(a["t1"] - b["t0"]) < 1e-3:
            h = 0.0
        else:
            after = ((a.get("clip_length_s") or a["t1"]) - a["t1"]) / a["speed"]
            before = b["t0"] / b["speed"]
            h = max(0.0, min(half, after, before))
            if 2 * h < 2.0 / fps - 1e-9:   # fade < 2 frames: ffmpeg's xfade swallows the whole previous segment (measured 2026-11-30) ⇒ hard cut
                h = 0.0
        joins.append({"k": k, "d": round(2 * h, 4), "offset": round(b["out_t0"] - h, 4), "center": b["out_t0"]})
    for k, d in enumerate(out):
        h0 = joins[k - 1]["d"] / 2 if k > 0 else 0.0           # half fade at the segment start (previous seam)
        h1 = joins[k]["d"] / 2 if k < len(joins) else 0.0        # half fade at the segment end (next seam)
        d["cut_t0"] = round(d["t0"] - h0 * d["speed"], 4)
        d["cut_t1"] = round(d["t1"] + h1 * d["speed"], 4)
    return {"segments": out, "joins": joins}


def filter_graph(plan, fps, w, h):
    """Filtergraph: input i = the clip of segment i (already -ss/-to = cut_t0/cut_t1). Output label [out]."""
    graph = []
    for i, d in enumerate(plan["segments"]):
        graph.append(f"[{i}:v]setpts=(PTS-STARTPTS)/{d['speed']},fps={fps},scale={w}:{h}:force_original_aspect_ratio="
                   f"decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,format=yuv420p,settb=AVTB[v{i}]")
    cur = "v0"
    for n in plan["joins"]:
        k, nxt = n["k"], f"x{n['k']}"
        if n["d"] > 0:
            graph.append(f"[{cur}][v{k}]xfade=transition=fade:duration={n['d']}:offset={n['offset']}[{nxt}]")
        else:
            graph.append(f"[{cur}][v{k}]concat=n=2:v=1:a=0[{nxt}]")
        cur = nxt
    graph.append(f"[{cur}]null[out]")
    return ";".join(graph)
