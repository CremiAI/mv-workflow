"""Stage ⑥ — dance QA, scores ONE clip of a block: movement match per eight-count, energy, bounce, taste flags, shot
size and cuts vs the shot plan. Combines the measurements in _dance_qa.py with the block data (blocks.json) + the
original choreography (choreo.json + the library's pose joints). Standard library only, $0, tested.
"""
from fractions import Fraction

import _dance_blocks as K
import _dance_qa as Q
import beat_cut_qa as cut_qa

SIZE_MIN, CUT_MIN = 0.70, 0.80


def fps_of(d):
    return float(Fraction(str(d["fps"])))


def ref_samples(k, plan, load_points, times):
    """Main person of the original choreography at each timestamp (second in the block) → [(person|None, width/height)].
    Choreography second = choreo_t0 + timestamp × speed (same placement as dance-script), then joined video → (entry,
    second in the library clip)."""
    out = []
    for t in times:
        pos = K.clip_position(plan, k["choreo_t0"] + t * k["speed"])
        d = load_points(pos[0]) if pos else None
        if not d:
            out.append((None, 1.0))
            continue
        i = int(round(pos[1] * fps_of(d)))
        out.append((Q.main_person(d["frames"][i]) if 0 <= i < len(d["frames"]) else None, d["w"] / d["h"]))
    return out


def _majority(xs):
    xs = [x for x in xs if x]
    return max(set(xs), key=xs.count) if xs else None


def score(k, ref, clip, cuts_rel=None, edge_scores=None, frame_scores=None):
    """ref: ref_samples(); clip: {frames, fps, w, h} (the clip's pose.points.json). cuts_rel: cut seconds detected in
    the clip; edge_scores: per-frame change score of the frame border (static camera?); frame_scores: per-frame change
    score of the whole frame (frozen picture — caught even when pose detection misses). Returns a result dict with
    "passed", "red_flags" (red) and "flags" (yellow)."""
    times = Q.sample_times(k["beats"], k["t0"])
    fps = fps_of(clip)
    clip_people = Q.people_at(clip["frames"], fps, times)
    ref_angles = [Q.joint_angles(p, aspect) if p else None for p, aspect in ref]
    clip_angles = Q.angle_series(clip_people, clip["w"] / clip["h"])
    n, phrases, flags, red_flags = 8 * Q.SAMPLES_PER_BEAT, [], [], []
    for c in range(k["n_beats"] // 8):
        a, b = c * n, (c + 1) * n
        d = Q.phrase_score(ref_angles[a:b], clip_angles[a:b])
        detected_ref = sum(1 for x in ref_angles[a:b] if x) / n
        d.update(phrase=c + 1, energy=Q.energy(clip_angles[a:b]), energy_ref=Q.energy(ref_angles[a:b]), detected_ref=round(detected_ref, 3))
        frame_slice = frame_scores[int(times[a] * fps):int(times[b - 1] * fps) + 1] if frame_scores else []
        frozen_frame = bool(frame_slice) and sorted(frame_slice)[len(frame_slice) // 2] < Q.FROZEN_FRAME
        if frozen_frame or (d["detected"] >= 0.5 and d["energy"] < Q.ENERGY_STILL):
            red_flags.append(f"phrase {c + 1}: standing still "
                             f"({'picture not changing' if frozen_frame else str(d['energy']) + '°/beat'})")
        elif d["detected"] < 0.5:
            flags.append(f"phrase {c + 1}: person detected in {d['detected']:.0%} of the clip — cannot measure")
        elif detected_ref < Q.DETECT_MIN:      # person rarely detected in the original ⇒ noisy energy, no relative check
            flags.append(f"phrase {c + 1}: person detected in {detected_ref:.0%} of the original choreography — "
                         "energy / match comparison not reliable")
        elif d["energy_ref"] and d["energy"] < Q.ENERGY_RATIO * d["energy_ref"]:
            red_flags.append(f"phrase {c + 1}: little movement ({d['energy']} vs original {d['energy_ref']}°/beat)")
        phrases.append(d)
    detected = sum(1 for p in clip_people if p) / len(clip_people) if clip_people else 0.0
    result = {"block": k["i"], "phrases": phrases, **Q.rate_block(phrases, detected)}
    result["bounce"] = Q.bounce_on_beat([Q.hip_y(p) for p in clip_people])
    result["bounce_ref"] = Q.bounce_on_beat([Q.hip_y(p) for p, _ in ref])
    if result["bounce"] <= 0 < result["bounce_ref"]:
        flags.append(f"no bounce on the beat ({result['bounce']}; original {result['bounce_ref']})")
    # shot size per shot (skip 0.15 s at both shot edges: transitions)
    shots = []
    for s in k.get("shots") or []:
        a, b = s["t0"] - k["t0"] + 0.15, s["t1"] - k["t0"] - 0.15
        measured_size = _majority([Q.shot_size(p) for t, p in zip(times, clip_people) if a <= t <= b])
        shots.append({"shot": s["shot"], "plan": s["size"], "measured": measured_size,
                      "ok": measured_size is not None and Q.SIZE_GROUP[measured_size] == Q.SIZE_GROUP[s["size"]]})
    result["shot_sizes"] = shots
    result["size_ok"] = round(sum(s["ok"] for s in shots) / len(shots), 3) if shots else None
    # cuts: planned (start of shots 2..n) ↔ detected in the clip, tolerance ≤ 2 frames
    planned = [round(s["t0"] - k["t0"], 4) for s in (k.get("shots") or [])[1:]]
    if cuts_rel is not None:
        sync_result = cut_qa.compare_sync(planned, cuts_rel, 2.0 / fps)
        rel_beats = [b - k["t0"] for b in k["beats"]]
        offsets = [min(abs(c - b) for b in rel_beats) for c in cuts_rel]
        result["cuts"] = {"plan": len(planned), "matched": len(sync_result["pairs"]), "missing": sync_result["unpaired_a"], "extra": sync_result["unpaired_b"],
                     "ratio": round(len(sync_result["pairs"]) / len(planned), 3) if planned else (1.0 if not cuts_rel else 0.0),
                     "max_beat_offset_ms": round(max(offsets) * 1000, 1) if offsets else None}
        off_beat = [c for c, x in zip(cuts_rel, offsets) if x > 1.0 / fps + 1e-9]
        if off_beat:
            red_flags.append(f"{len(off_beat)} cut(s) off the beat by > 1 frame "
                             f"(at {', '.join(f'{c:.2f}' for c in off_beat)} s)")
    # block ending: arms raised on the last beat + static camera in the last 1.5 s
    last = clip_people[-Q.SAMPLES_PER_BEAT:]
    arms_up = sum(1 for p in last if Q.arms_raised(p)) / len(last) if last else 0.0
    camera_still = Q.camera_still(edge_scores, fps) if edge_scores else None
    result["ending"] = {"arms_up": round(arms_up, 2), "camera_still": camera_still}
    if arms_up >= 0.6:
        (red_flags if camera_still else flags).append("ends with arms raised + static camera" if camera_still
                                                      else "ends with arms raised (camera moving)")
    result["red_flags"], result["flags"] = red_flags, flags
    result["passed"] = (result["passed"] and not red_flags and (result["size_ok"] is None or result["size_ok"] >= SIZE_MIN)
                 and ("cuts" not in result or result["cuts"]["ratio"] >= CUT_MIN))
    return result


def pick_best(rows):
    """{block: ★ clip id} — the PASSING clip with the highest mean match score in each block."""
    out = {}
    for r in sorted(rows, key=lambda r: -r["mean_score"]):
        if r["passed"] and str(r["block"]) not in out:
            out[str(r["block"])] = r["file"]
    return out


def write_md(rows, note=""):
    L = ["# Dance QA", "", note, "",
         "| clip | block | mean match | per eight-count | phrases passed | person detected | energy clip/orig °/beat "
         "| bounce | size OK | cuts matched | flags | |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        per_phrase = "/".join("—" if d["r"] is None else str(d["points"]) for d in r["phrases"])
        energy = "/".join(f"{d['energy']:.0f}-{d['energy_ref']:.0f}" for d in r["phrases"])
        cut_cell = f"{r['cuts']['matched']}/{r['cuts']['plan']} +{len(r['cuts']['extra'])}" if "cuts" in r else "—"
        flags = "; ".join(["🔴 " + x for x in r["red_flags"]] + r["flags"]) or "—"
        size_ok = "—" if r["size_ok"] is None else f"{r['size_ok']:.0%}"
        L.append(f"| {r['id']} | {r['block']} | {r['mean_score']} | {per_phrase} | {r['phrases_passed']}/{r['n_phrases']} | {r['detected']:.0%} | "
                 f"{energy} | "
                 f"{r['bounce']} | {size_ok} | {cut_cell} | "
                 f"{flags} | {'PASS' if r['passed'] else '✗'} |")
    L += ["", f"Thresholds: phrase ≥ {Q.PHRASE_MIN} · block ≥ {Q.BLOCK_MIN:.0%} of phrases + person detected ≥ "
          f"{Q.DETECT_MIN:.0%} · size OK ≥ {SIZE_MIN:.0%} · planned cuts present ≥ {CUT_MIN:.0%} (±2 frames) · 0 red "
          "flags 🔴 (standing still, little movement, ends with arms raised + static camera). Yellow flags (no bounce, "
          "arms raised at the end while the camera moves) are for information only. "
          "PROVISIONAL thresholds — tune after the first paid A/B. "
          "`—` = phrase could not be measured (person detected in < 60 % of samples of the clip or the original "
          "choreography) — counts as failed."]
    return "\n".join(L) + "\n"
