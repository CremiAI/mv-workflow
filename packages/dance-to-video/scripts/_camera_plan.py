"""Camera plan for one dance block: split shots on bar lines, shot size, camera movement, camera keyframes for the
previs. Standard library, $0, deterministic (same block ⇒ same plan), tested.

Taste rules (2026-11-30): lots of CLEAR, coherent moves on the beat ⇒ shots 1–2 bars long (4–8 beats) so the moves can
be read, always cut on the first beat of a bar; full-body framing covers ≥ 60 % of the beats; close-ups only ≤ 4 beats
(accents). NEVER end a block on a long static camera: the last shot always has camera movement and is ≤ 8 beats. Two
adjacent shots differ in size or in angle by ≥ 30° (avoids jump cuts). Long take (block with a flying orbit camera) =
one shot for the whole block, camera orbits + cranes.
"""

import math

# shot size → (frame height at the subject, metres; look-at height; full body?)
SIZES = {
    "wide":  {"frame_m": 4.2, "look_y": 1.0, "full_body": True,  "name": "wide (full body + location)"},
    "full":  {"frame_m": 2.6, "look_y": 0.95, "full_body": True,  "name": "full body"},
    "medium": {"frame_m": 1.4, "look_y": 1.15, "full_body": False, "name": "medium (knees up)"},
    "close":   {"frame_m": 0.85, "look_y": 1.4, "full_body": False, "name": "close (waist up)"},
}
ANGLES = {"eye-level": 1.45, "low": 0.35, "high": 3.6}          # camera height (m)
MOVES = {
    "static": "static camera", "push-in": "push in", "pull-out": "pull out", "orbit-right": "orbit right",
    "orbit-left": "orbit left", "crane-up": "crane up", "truck": "truck sideways", "handheld": "handheld on the beat",
}
FOV = 40.0

# shot length patterns (beats, always multiples of 4 ⇒ cuts land on the first beat of a bar) for a 32-beat block;
# 24/16-beat blocks take the start of the pattern
PATTERNS = {
    "high":  [[8, 4, 4, 8, 4, 4], [4, 4, 8, 4, 4, 8], [8, 8, 4, 4, 8]],
    "mid":  [[8, 8, 8, 8], [8, 4, 4, 8, 8], [8, 8, 4, 4, 8]],
    "low": [[16, 8, 8], [8, 8, 16], [8, 8, 8, 8]],
}
SIZE_CYCLE = {"high": ["full", "medium", "wide", "close", "full", "medium"],
           "mid": ["full", "medium", "wide", "full", "close"],
           "low": ["wide", "full", "medium", "full"]}
MOVE_CYCLE = {"high": ["handheld", "orbit-right", "push-in", "truck", "orbit-left", "pull-out"],
            "mid": ["push-in", "orbit-right", "pull-out", "crane-up", "orbit-left", "truck"],
            "low": ["push-in", "pull-out", "orbit-right", "crane-up"]}


def energy_group(energy):
    return "high" if energy >= 4 else "mid" if energy >= 3 else "low"


def split_shots(n_beats, energy=3, k=0, long_take=False):
    """Shot lengths (beats) that add up to exactly `n_beats`. A shot shorter than 4 beats is merged into the previous one."""
    if long_take:
        return [n_beats]
    pattern = PATTERNS[energy_group(energy)][k % len(PATTERNS[energy_group(energy)])]
    out, rest = [], n_beats
    for n in pattern:
        if rest <= 0:
            break
        out.append(min(n, rest))
        rest -= out[-1]
    if rest > 0:
        out.append(rest)
    if len(out) > 1 and out[-1] < 4:   # short tail ⇒ merge
        out[-2] += out.pop()
    return out


def plan(blocks, energy=3, dancers=1, long_take=False, prev_shot=None):
    """blocks: one block {i, t0, n_beats, i0, …}; its beat times in seconds (len = n_beats + 1) are in blocks["beats"].
    prev_shot: last shot of the previous dance block (so the first shot is not a jump cut). Returns the list of shots."""
    g = energy_group(energy)
    k = blocks["i"] - 1
    lengths = split_shots(blocks["n_beats"], energy, k, long_take)
    beats = blocks["beats"]
    shots, p, az = [], 0, 0.0 if prev_shot is None else prev_shot["az1"]
    for s, n in enumerate(lengths):
        last = s == len(lengths) - 1
        if long_take:
            size, move = "full", "orbit-right" if k % 2 == 0 else "orbit-left"
        else:
            size = SIZE_CYCLE[g][(k + s) % len(SIZE_CYCLE[g])]
            move = MOVE_CYCLE[g][(k * 2 + s) % len(MOVE_CYCLE[g])]
            if size == "close" and n > 4:
                size = "medium"
            if n > 8 and not SIZES[size]["full_body"]:
                size = "full"
            if s == 0 and prev_shot is None and not SIZES[size]["full_body"]:
                size = "full"                       # block opens after a singing scene / at the song start: show the whole person first
            if last and (move == "static" or n > 8):
                move = "push-in" if size in ("wide", "full") else "pull-out"
        angle = "low" if (size == "full" and (k + s) % 3 == 1) else "high" if (size == "wide" and (k + s) % 4 == 2) else "eye-level"
        prev = shots[-1] if shots else prev_shot
        turn = 0.0 if prev is None else 50.0 + 25.0 * ((k + s) % 3)     # ≥ 50° ⇒ no jump cut
        az0 = (az + (turn if (k + s) % 2 == 0 else -turn)) % 360
        orbit = {"orbit-right": 1, "orbit-left": -1}.get(move, 0) * (min(90.0, 12.0 * n) if not long_take else 200.0)
        shot = {"shot": s + 1, "first_beat": p, "n_beats": n, "t0": round(beats[p], 4), "t1": round(beats[p + n], 4),
                "size": size, "angle": angle, "camera": move, "az0": round(az0, 1), "turn": orbit, "az1": round((az0 + orbit) % 360, 1),
                "description": f"{SIZES[size]['name']}, {angle} angle, {MOVES[move]}"}
        shots.append(shot)
        az, p = shot["az1"], p + n
    _ensure_full_body(shots)
    return shots


def full_body_ratio(shots):
    total = sum(s["n_beats"] for s in shots)
    return sum(s["n_beats"] for s in shots if SIZES[s["size"]]["full_body"]) / total if total else 0.0


def _ensure_full_body(shots, minimum=0.6):
    """Switch the longest non-full-body shot to 'full' until full body covers ≥ minimum of the beats (moves readable)."""
    while full_body_ratio(shots) < minimum - 1e-9:
        s = max((x for x in shots if not SIZES[x["size"]]["full_body"]), key=lambda x: (x["n_beats"], -x["shot"]))
        s["size"] = "full"
        s["description"] = f"{SIZES['full']['name']}, {s['angle']} angle, {MOVES[s['camera']]}"


def params(shot, dancers=1):
    """(start, end) of the shot as parameters {dist, y, az (degrees, NOT wrapped at 360 so the orbit turns the right
    way), offset, ty}. Subject at the origin, y up, metres. Interpolating between the two keys on the parameters (not
    on coordinates) ⇒ an orbit follows an arc instead of cutting through the person."""
    c = SIZES[shot["size"]]
    group_width = 1.0 + 0.6 * (max(1, dancers) - 1)        # bigger group ⇒ camera moves back to fit everyone
    frame_h = c["frame_m"] * (0.6 + 0.4 * group_width) if c["full_body"] else c["frame_m"]
    dist = (frame_h / 2) / math.tan(math.radians(FOV / 2))
    y, ty = ANGLES[shot["angle"]], c["look_y"] + (0.25 if shot["angle"] == "low" else 0.0)
    k0 = {"dist": dist, "y": y, "az": shot["az0"], "offset": 0.0, "ty": ty}
    k1 = dict(k0, az=shot["az0"] + shot["turn"])
    m, near = shot["camera"], 0.82 if c["full_body"] else 0.7   # full body: push/pull just enough NOT to lose the feet
    if m == "push-in":
        k1["dist"] = dist * near
    elif m == "pull-out":
        k0["dist"] = dist * near
    elif m == "crane-up":
        k1["y"] = y + 1.4
    elif m == "truck":
        k0["offset"], k1["offset"] = -0.9, 0.9
    return k0, k1


def look_at(k):
    """Parameters → {p: camera position, t: look-at point, f: fov}."""
    a = math.radians(k["az"])
    side = (math.cos(a), -math.sin(a))     # perpendicular to the view ⇒ truck; look-at follows only 30 % ⇒ the person stays in frame
    return {"p": [round(math.sin(a) * k["dist"] + side[0] * k["offset"], 4), round(k["y"], 4),
                  round(math.cos(a) * k["dist"] + side[1] * k["offset"], 4)],
            "t": [round(side[0] * k["offset"] * 0.3, 4), round(k["ty"], 4), round(side[1] * k["offset"] * 0.3, 4)],
            "f": FOV}
