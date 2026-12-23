"""MiniMax H3 prompt in one of two forms: Ref2VA `h3()` when there are only design
sheets (minimax-h3.md §1-6), `h3_preview()` when a scene image serves as the look reference.

Shot marks in true H3 syntax: `[Shot 1]` without a time, `[Shot N] At MM:SS.mmm, the shot cuts to …` (NG4-03,
Process v1 §04). No silent truncation: over the cap, report it so the writer trims (SP-13, NG4-08).
"""
from video_prompt_parts import (CLOSED, H3_NO_EXTRAS, MOTION, PROP_ONE, identity_lines, label, mmss, resolve, role,
                                secs, shape, shot_texts, spoken)

KEPT = {"character": "same face, hair and build; the clothes come from {looks}",
        "location": "same place; every shot picks its own angle",
        "element": "same object",
        "scene_ref": "used for its palette, light and staging only"}


def lead_in(i, text):
    """Shot >= 2 opens with 'the shot cuts to …' (example in minimax-h3.md §7)."""
    if i == 0 or text.lower().startswith("the shot cuts to"):
        return text
    return "the shot cuts to " + text[0].lower() + text[1:]


def h3(scene, board, refs, assets, downbeats, sung_lines, audio):
    v, unknown, seen = scene["video"], [], set()
    head = {k: resolve(v.get(k, ""), refs, assets, "h3") for k in ("scene", "cast_and_set", "first_frame", "physics", "light")}
    for t, u, s in head.values():
        unknown += u
        seen |= s
    shots = shot_texts(scene, refs, assets, "h3", unknown, seen)
    slot = {n: i for i, (_k, n, _u) in enumerate(refs, 1) if n}
    defs = []
    for i, (k, n, _u) in enumerate(refs, 1):
        if k == "wardrobe":
            defs.append(f"<Subject {i}> is {n}, the outfit in <Picture {i}>, {role(k, n, refs, assets, scene, 'h3').split(': ', 1)[1]}.")
        elif n:
            defs.append(f"<Subject {i}> is {n}, from <Picture {i}>, {role(k, n, refs, assets, scene, 'h3')}.")
        else:
            defs.append(f"<Subject {i}> is {role(k, n, refs, assets, scene, 'h3')}, in <Picture {i}>.")
    lipsync = scene.get("performance") == "lipsync"
    singer = [f"<Subject {slot[n]}> (S1)" if n in slot else f"{n} (S1)" for n in scene.get("characters", [])[:1]]
    if audio:
        defs.append(f"<Audio 1> is the song for this scene; {singer[0]} sings its vocal on camera." if lipsync and singer
                    else "<Audio 1> is the music for this scene; no one on screen is singing.")
    defs.append("The pictures are only design references and never appear in the video; each frame shows the scene "
                "as one full-frame view." + (" " + PROP_ONE if any(k == "element" for k, _n, _u in refs) else ""))
    lock, guard = identity_lines(scene, refs, assets, "h3")
    defs += [x for x in (lock, guard) if x]
    task = "[reference generation + audio reuse]" if audio else "[reference generation]"
    summary = [f"{task} {head['scene'][0]}", shape(scene["shots"], downbeats)]
    if lipsync:
        summary.append(("<Audio 1> plays unchanged as the whole soundtrack, and " if audio else "")
                       + f"{singer[0] if singer else 'the singer'} lip-syncs the vocal with tight, natural mouth "
                         "shapes, each word clearly formed.")  # MQ1-01
    else:
        summary.append(("<Audio 1> plays unchanged as the whole soundtrack. " if audio else "")
                       + (CLOSED if scene.get("characters") else "Nobody appears on screen."))
    summary.append(H3_NO_EXTRAS)
    retention = []
    for i, (k, n, _u) in enumerate(refs, 1):
        on = [f"[Shot {j}]" for j, (_sh, t, _v) in enumerate(shots, 1) if f"<Subject {i}>" in t] or \
             [f"[Shot {j}]" for j in range(1, len(shots) + 1)]
        if k == "wardrobe":
            who = [f"<Subject {slot[w]}>" for w in assets.get(n, {}).get("wears", []) if w in slot]
            retention.append(f"<Subject {i}> (worn in {', '.join(on)}): attribute_transfer - its cut, fabric and colour "
                             f"pass to {spoken(who) if who else 'the people the text dresses in it'}.")
            continue
        looks = [f"<Subject {slot[w]}>" for w in scene.get("wardrobe", []) if w in slot and n in assets.get(w, {}).get("wears", [])]
        kept = KEPT.get(k, "its design is kept").format(looks=" or ".join(looks) or "the scene's own looks")
        retention.append(f"<Subject {i}> (appears in {', '.join(on)}): fully_preserved - {kept}.")
    if audio:
        retention.append("<Audio 1>: fully_copy - the clip's final audio is <Audio 1>, copied 1:1 for its full length.")
    desc = [board["style"].rstrip(". ") + "." if board.get("style") else ""]
    for j, (sh, text, vs) in enumerate(shots):
        marker = "[Shot 1]" if j == 0 else f"[Shot {j + 1}] At {mmss(sh['start'])},"
        opening = " ".join(x for x in (head["cast_and_set"][0], head["first_frame"][0]) if x) if j == 0 else ""
        sing = ""
        if lipsync and vs.get("sings") and sung_lines.get(j):
            sing = f" {singer[0] if singer else 'The singer (S1)'} sings, the mouth forming every word in sync" + \
                   (" with <Audio 1>" if audio else "") + f": <d>{sung_lines[j]}</d>"
        desc.append(f"{marker} {opening + ' ' if opening else ''}{lead_in(j, text)}{sing}")
    desc += [f"Physics: {head['physics'][0]}" if v.get("physics") else "", f"Light: {head['light'][0]}" if v.get("light") else "", MOTION]
    sounds = [vs["sound"] for _sh, _t, vs in shots if vs.get("sound")]
    sound = ("Under the song: " if audio else "") + ("; ".join(sounds) + "." if sounds else "The scene's natural ambience.")
    sections = {"subject_definitions": defs, "summary": [" ".join(x for x in summary if x)], "retention_analysis": retention,
                "detailed_description": [x for x in desc if x], "overall_soundscape": [sound]}
    return "\n\n".join(f"{k}:\n" + "\n".join(x for x in val if x) for k, val in sections.items()), unknown, seen


# Ref2VA (lyrics in `<d>`) only when EVERY image is a design sheet. With a scene image as the look reference, H3
# gets the Style/References/Song format like Seedance, bare `Image N` labels, the lyrics on ONE line, no `<d>`, no
# downbeats. Measured in R5: neither form lip-syncs early.
SINGING_PACE = "Action moves at the written pace; bodies and camera keep moving through gaps in the vocal."
AVOID_SONG = "Avoid: subtitles or captions nobody asked for, watermark, on-screen text nobody asked for."


def h3_preview(scene, board, refs, assets, lyrics, audio):
    """H3 prompt when there is a scene image (the first ref must be scene_ref): the generic video format, minimax
    dialect."""
    v, unknown, seen = scene["video"], [], set()
    head = {k: resolve(v.get(k, ""), refs, assets, "minimax") for k in ("scene", "cast_and_set", "first_frame", "physics", "light")}
    for t, u, s in head.values():
        unknown += u
        seen |= s
    shots = shot_texts(scene, refs, assets, "minimax", unknown, seen)
    slot = {n: i for i, (_k, n, _u) in enumerate(refs, 1) if n}
    lipsync = scene.get("performance") == "lipsync"
    singer = [f"Image {slot[n]} ({n})" if n in slot else n for n in scene.get("characters", [])[:1]]
    sing = f"{singer[0]} sings to the audio with exact lip-sync." if singer else \
        "The character sings to the audio with exact lip-sync."
    mouths = CLOSED if scene.get("characters") else ""
    refs_line = "; ".join(f"{label(i, 'minimax')} is {role(k, n, refs, assets, scene, 'minimax')}"
                          for i, (k, n, _u) in enumerate(refs, 1))
    lock, guard = identity_lines(scene, refs, assets, "minimax")
    song = ""
    if audio:
        song = ("Song reference: Audio 1 is the song for this scene and becomes this clip's audio 1:1. Important: leave "
                "the music in Audio 1 exactly as it is. "
                + (sing if lipsync else "Match cutting, movement and energy to its beat. " + mouths)).strip()
    lines = [f"Style: {board['style'].rstrip('. ')}." if board.get("style") else "",
             f"References: {refs_line}." + (" " + PROP_ONE if any(k == "element" for k, _n, _u in refs) else ""),
             lock, song, "Format: " + shape(scene["shots"]),
             "Image 1 sets this scene's look and keeps it consistent; camera, action and progression come from the timed "
             "shots. Image 1 is not the opening frame.",
             f"Scene: {head['scene'][0]}", f"Cast and set: {head['cast_and_set'][0]}", f"First frame: {head['first_frame'][0]}",
             *[f"{secs(sh['start'])}-{secs(sh['end'])}s: {t}" for sh, t, _v in shots],
             f"Physics: {head['physics'][0]}" if v.get("physics") else "", f"Light: {head['light'][0]}" if v.get("light") else "",
             sing if lipsync and not audio else "",
             ("Lyrics sung in the attached audio, word for word: " + " / ".join(lyrics)) if lipsync and lyrics else "",
             mouths if not lipsync and not audio else "",
             SINGING_PACE if lipsync else "", MOTION, guard,
             AVOID_SONG if audio else "Avoid: background music, subtitles or captions nobody asked for, watermark, on-screen text "
                                       "nobody asked for."]
    return "\n".join(x for x in lines if x), unknown, seen
