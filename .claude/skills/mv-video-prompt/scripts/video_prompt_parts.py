"""Pieces of the video prompt, per model (the CLI assembles nothing, so the skill must — skill analysis §0 item 1).

Seedance order: Style · References · identity lock · Format · scene narration ·
(singing) · opening/closing state · model tail · motion line · duplicate guard · text/subtitle line.
H3 uses MiniMax's Ref2VA sections: subject_definitions · summary · retention_analysis · detailed_description ·
overall_soundscape. Lines are written POSITIVELY (NG4-11, PD-41); "4K HD, rich details" dropped (R1 T5, R4 Q6).
"""
import re

MENTION = re.compile(r"@([A-Za-z0-9][\w'’-]*(?: [A-Za-z0-9][\w'’-]*)*)")
ORDER = ("character", "wardrobe", "scene_ref", "location", "element")  # most exact ref first (MQ2-05)
KEY = {"character": "characters", "wardrobe": "wardrobe", "location": "locations", "element": "elements"}
CLOSED = "Mouths stay shut and relaxed for everyone; the emotion plays out in eyes, posture and hands."
MOTION = "Bodies carry real weight and finish each movement naturally."
PROP_ONE = "A named prop is a single object and shows up once, unless the scene text calls for more."
REF_NOTE = ("These images are only design references and never appear in the video; each frame shows the scene "
            "as one full-frame view.")  # positive phrasing (MS-07)
CLEAN = "Keep the picture subtitle-free: no captions, watermark or on-screen text."  # PD-48
TAIL_20 = "Faces stay stable and undistorted with clear features; bodies stay in solid contact with the objects they touch."
TAIL_25 = ("Between the planned cuts the frame is the written scene, full frame. Cast, costumes, set and lighting "
           "stay as they are.")  # continuity line
SILENT_25 = "No one's mouth opens; nothing but the scene is in the picture."  # silent tail
H3_NO_EXTRAS = "Keep the frame free of subtitles, captions, watermarks, on-screen text, mannequins and dress forms."
NUMBER = ("zero", "one", "two", "three", "four", "five", "six")


def secs(x):
    return f"{x:.3f}".rstrip("0").rstrip(".")


def mmss(x):
    ms = round(x * 1000)
    return f"{ms // 60000:02d}:{ms % 60000 / 1000:06.3f}"


def spoken(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def pick_refs(scene, assets, limit, frame_mode):
    """[(kind, name, url)] in ORDER, at most ``limit``; returns (refs, dropped_by_cap, text_only)."""
    if frame_mode:
        img = scene.get("image") or {}
        refs = [("start_frame", "", img["url"])] if img.get("url") else []
        return refs, [], [n for k in KEY.values() for n in scene.get(k, [])]
    cand = []
    for kind in ORDER:
        if kind == "scene_ref":
            img = scene.get("image") or {}
            if img.get("url") and img.get("mode", "scene_ref") == "scene_ref":
                cand.append(("scene_ref", "", img["url"]))
            continue
        cand += [(kind, n, assets[n]["url"]) for n in scene.get(KEY[kind], []) if (assets.get(n) or {}).get("url")]
    named = {n for _k, n, _u in cand}
    text_only = [n for k in KEY.values() for n in scene.get(k, []) if n not in named]
    return cand[:limit], [n or k for k, n, _u in cand[limit:]], text_only


def brief(asset):
    """Text standing in for an asset sent without an image: its 'short' field, or the first sentence of its description
    (<= 200 chars), else empty."""
    if asset.get("short"):
        return asset["short"]
    first = (asset.get("description") or "").split(". ")[0].strip().rstrip(".")
    if not first or len(first) > 200:
        return ""
    return re.sub(r"^(A|An|The) ", lambda m: m.group(1).lower() + " ", first)


def label(i, dialect):
    """h3 = Ref2VA `<Subject N>`; minimax = H3 outside Ref2VA, bare `Image N`; else Seedance."""
    return f"<Subject {i}>" if dialect == "h3" else f"Image {i}" if dialect == "minimax" else f"@Image {i}"


def role(kind, name, refs, assets, scene, dialect):
    slot = {n: i for i, (_k, n, _u) in enumerate(refs, 1) if n}
    if kind == "start_frame":
        return "the scene's opening frame"
    if kind == "scene_ref":
        return "this scene's representative look reference, not its opening frame"
    if kind == "character":
        looks = [label(slot[w], dialect) for w in scene.get("wardrobe", []) if w in slot
                 and name in assets.get(w, {}).get("wears", [])]
        dress = f"dressed in {' or '.join(looks)}, not the sheet's plain clothes" if looks else \
            "with clothing from the scene's own looks"
        if assets.get(name, {}).get("face_hidden"):
            return f"the character sheet for {name}, for build and hair, {dress}; {name} is seen from behind"
        return f"the character sheet for {name}: who they are and their face, {dress}"
    if kind == "wardrobe":
        who = [label(slot[w], dialect) for w in assets.get(name, {}).get("wears", []) if w in slot]
        return (f"the wardrobe sheet for {name}" + (f", worn by {spoken(who)}" if who else "")
                + ": use its cut, fabric and colour only; the hanger or form it is shown on stays off screen")
    if kind == "location":
        return f"the location sheet for {name}: the same place from several angles"
    return f"the element sheet for {name}"


def resolve(text, refs, assets, dialect):
    """@Name -> model label. An asset sent without an image: its first mention becomes a text description.
    Returns (text, unknown names, names mentioned)."""
    slot = {n: i for i, (_k, n, _u) in enumerate(refs, 1) if n}
    unknown, seen = [], []

    def sub(m):
        raw = m.group(1)
        for n in sorted(assets, key=len, reverse=True):
            if raw.lower().startswith(n.lower()):
                rest = raw[len(n):]
                if n in slot:
                    word = label(slot[n], dialect) + ("" if dialect == "h3" else f" ({n})")
                else:
                    word = brief(assets[n]) if n not in seen and assets[n].get("kind") != "character" else n
                    word = word or n
                    if re.search(r"\b(her|his|their|its|the|a|an|my|your|our)\s$", m.string[:m.start()], re.I):
                        word = re.sub(r"^(a|an|the) ", "", word)
                seen.append(n)
                return word + rest
        unknown.append(raw)
        return raw
    return MENTION.sub(sub, text or ""), unknown, set(seen)


def shape(shots, downbeats=None):
    """Format line: shot count + cut times; 'Downbeats at' only for models that keep it (MS-10: dropped on Seedance)."""
    if len(shots) == 1:
        cuts = "one continuous shot"
    else:
        marks = [secs(s["start"]) for s in shots[1:]]
        cuts = f"{NUMBER[len(shots)]} shots, hard {'cut' if len(marks) == 1 else 'cuts'} at {spoken(marks)} s"
    line = f"{secs(shots[-1]['end'])} seconds, {cuts}, real-time motion."
    if downbeats:
        line += f" Downbeats at {spoken([secs(d) for d in downbeats])} s."
    return line


def identity_lines(scene, refs, assets, dialect):
    """(identity lock at the top, duplicate guard at the end) for the people present. Positive and short (NG4-06: a long
    block does not hold the face)."""
    slot = {n: i for i, (_k, n, _u) in enumerate(refs, 1) if n}
    rows, guard = [], []
    for n in scene.get("characters", []):
        a = assets.get(n, {})
        who = f"{label(slot[n], dialect)} is {n}" if n in slot else n
        bits = [f"apparent age {a['age']}" if a.get("age") else "", f"hair {a['hair']}" if a.get("hair") else ""]
        rows.append(", ".join([who] + [b for b in bits if b]))
        guard.append((label(slot[n], dialect) + ("" if dialect == "h3" else f" ({n})")) if n in slot else n)
    if not rows:
        return "", ""
    lock = "Character identity lock — " + "; ".join(rows) + ". Each keeps that face and hair in every shot."
    if scene.get("double"):
        return lock, f"Intended copy, staged on purpose: {scene['double']}"
    verb = "appears" if len(guard) == 1 else "each appear"
    return lock, f"{spoken(guard)} {verb} as exactly one {'person' if len(guard) == 1 else 'person each'} in every frame."


def shot_texts(scene, refs, assets, dialect, unknown, seen):
    out = []
    for sh, v in zip(scene["shots"], scene["video"]["shots"]):
        t, u, s = resolve(v.get("text", ""), refs, assets, dialect)
        unknown += u
        seen |= s
        out.append((sh, t.strip().rstrip(".") + (f"; {v['sound']}." if v.get("sound") else "."), v))
    return out


def seedance(scene, board, refs, assets, model, prev_state, sung):
    v, unknown, seen = scene["video"], [], set()
    d25 = model["dialect"] == "seedance25"
    head = {k: resolve(v.get(k, ""), refs, assets, "seedance") for k in ("scene", "cast_and_set", "first_frame", "physics", "light", "keep")}
    for _k, (t, u, s) in head.items():
        unknown += u
        seen |= s
    shots = shot_texts(scene, refs, assets, "seedance", unknown, seen)
    refs_line = "; ".join(f"{label(i, 'seedance')} is {role(k, n, refs, assets, scene, 'seedance')}"
                          for i, (k, n, _u) in enumerate(refs, 1))
    if refs and refs[0][0] == "start_frame":
        shown = [n for k in KEY.values() for n in scene.get(k, [])]
        refs_line += f". It shows {spoken(shown)}" if shown else ""
        note = ""
    else:
        note = " " + REF_NOTE if refs else ""
    lock, guard = identity_lines(scene, refs, assets, "seedance")
    lines = [f"Style: {board['style'].rstrip('. ')}." if board.get("style") else "",
             f"References: {refs_line}.{note}" if refs else "", lock,
             "Format: " + shape(scene["shots"]),
             f"Scene: {head['scene'][0]}", f"Cast and set: {head['cast_and_set'][0]}", f"First frame: {head['first_frame'][0]}",
             *[f"{secs(sh['start'])}-{secs(sh['end'])}s: {t}" for sh, t, _v in shots],
             f"Physics: {head['physics'][0]}" if v.get("physics") else "", f"Light: {head['light'][0]}" if v.get("light") else ""]
    lines += sung or ([] if not scene.get("characters") else [SILENT_25 if d25 else CLOSED])
    if not d25:
        lines += [f"Opening state: {prev_state}" if prev_state else "", f"Closing state: {scene['description'].splitlines()[-1][6:].strip()}"]
    lines += [head["keep"][0] if d25 and v.get("keep") else "", TAIL_25 if d25 else TAIL_20, MOTION,
              PROP_ONE if any(k == "element" for k, _n, _u in refs) else "", guard, CLEAN]
    return "\n".join(l for l in lines if l), unknown, seen
