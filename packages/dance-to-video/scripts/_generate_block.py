"""Stage ⑤ — GENERATE PER BLOCK: Seedance 2.5 prompt for one dance block (layout A / B from P2), the job line for
mv-render-cremi `cremi-submit.py` (cremi lane), and the DRY-RUN GATE. Standard library only, $0, tested.

Prompts are written in English. Key points (R6 + taste rules of 2026-11-30): moves follow the left panel (A) or the
stick figure (B) — nothing invented; camera, shot size and cuts follow the previs; the character follows the sheet;
always bounce on the beat; clear moves, never end on arms raised + a still camera.
Reference order = flag order: @Video1 = composed ref, @Audio1 = block music, @Image1.. = sheet images (character, then
look).
"""
import _costs as C

LAYOUTS = {"side-by-side": "A", "overlay": "B", "overlay-depth": "C"}
REF_FILES = {"side-by-side": "side-by-side", "overlay": "overlay", "overlay-depth": "overlay-depth"}
SIZE_EN = {"wide": "wide shot, whole body small in the setting", "full": "full-body shot, head to feet",
         "medium": "medium shot, knees up", "close": "close shot, waist up"}
ANGLE_EN = {"eye-level": "eye level", "low": "low angle", "high": "high angle"}
MOVE_EN = {"static": "locked-off camera", "push-in": "camera pushes in", "pull-out": "camera pulls back",
          "orbit-right": "camera orbits right", "orbit-left": "camera orbits left", "crane-up": "camera cranes up",
          "truck": "camera tracks sideways", "handheld": "handheld camera bobbing on the beat"}

GUIDES = {
    "side-by-side": ("@Video1 is a two-panel guide. LEFT panel: a grey depth silhouette of a real dancer filmed by a "
                  "still camera — copy that dancer's movement exactly, move for move, on the same beats. RIGHT panel: "
                  "a clay-render previs — follow only its camera path, shot sizes and cuts. The result is ONE full "
                  "frame: never a split screen, never a grey silhouette, never clay blocks."),
    "overlay": ("@Video1 is a clay-render previs with a coloured stick figure dancing inside it. The stick figure gives "
              "the exact dance moves, beat for beat; the real dancer replaces it at the same place and size. The clay "
              "scene gives the camera path, shot sizes and cuts. The stick figure and clay blocks never appear in the "
              "result."),
    "overlay-depth": ("@Video1 is a clay-render previs with a grey depth silhouette of a real dancer inside it. The "
                    "silhouette gives the exact dance moves, beat for beat; the real dancer replaces it at the same "
                    "place and size. The clay scene gives the camera path, shot sizes and cuts. No grey silhouette or "
                    "clay blocks appear in the result."),
}


def shot_lines(k):
    """The block's shots → lines 'a–b s: size, angle, camera' (seconds from the block start, 1 decimal)."""
    out = []
    for s in k.get("shots") or []:
        a, b = s["t0"] - k["t0"], s["t1"] - k["t0"]
        out.append(f"- {a:.1f}–{b:.1f} s: {SIZE_EN[s['size']]}, {ANGLE_EN[s['angle']]}, {MOVE_EN[s['camera']]}")
    return out


def block_prompt(k, layout, bpm, character=None, dancers=1, setting=None):
    """Prompt for one block. character: {"name", "has_look"} or None (no sheet yet ⇒ the character sentence is left
    empty with a marker)."""
    if layout not in GUIDES:
        raise ValueError(f"unknown layout: {layout}")
    L = [f"One dance shot of {k['length_s']:.1f} seconds, 16:9, cinematic, real camera, real light.", GUIDES[layout]]
    if character:
        who = (f"@Image1 is the dance crew of exactly {dancers} different people; each dancer in the guide becomes one "
              "member, in the same place" if dancers > 1 else f"@Image1 is the dancer {character['name']}")
        L.append(who + ": same face, hair and build in every frame" +
                 ("; they wear the outfit and makeup in @Image2." if character.get("has_look") else "."))
    else:
        L.append("[CHARACTER: no approved sheet yet — add the sheet image, then rebuild the prompt]")
    L.append(f"Setting: {setting or 'a minimal dance studio with a dark floor and soft coloured backlight'}.")
    L.append(f"@Audio1 is the music at {bpm:g} BPM: the dancer always bounces down on every beat and every hit lands "
             "on a beat.")
    shot_txt = shot_lines(k)
    if shot_txt:
        L.append("Shots — cut exactly at these times, camera as listed:")
        L += shot_txt
    L.append("Every move is clear and readable: arms and legs fully in frame on full-body shots, no slow motion, no "
             "freeze, no invented moves. End while the camera is still moving; never end on a held pose with arms "
             "raised.")
    L.append("Avoid: text, watermark, extra people, mirrored moves, warped or missing limbs.")
    return "\n".join(L)


def character_images(assets, key=None, dancers=1):
    """assets.json → (name, [character sheet url, look sheet url], reason missing). Only sheets with status approved and
    a url. Group dance ⇒ prefer the group sheet (type group, ONE sheet with members N), solo ⇒ prefer a one-person
    sheet."""
    chars = [(k, v) for k, v in assets.items() if not k.startswith("_") and isinstance(v, dict)
          and v.get("kind") == "character" and (key is None or k == key)]
    if not chars:
        return None, [], "no character in assets/assets.json yet"
    chars.sort(key=lambda kv: (kv[1].get("type") == "group") != (dancers > 1))
    name, v = chars[0]
    if v.get("status") != "approved" or not v.get("url"):
        return name, [], f"sheet '{name}' not approved yet / has no url — draw + approve it with mv-character-sheet"
    who = {name, name[:-len(" crew")] if name.endswith(" crew") else name}
    look = next((x for x in assets.values() if isinstance(x, dict) and x.get("kind") == "wardrobe"
                 and who & set(x.get("wears") or []) and x.get("status") == "approved" and x.get("url")), None)
    return name, [v["url"]] + ([look["url"]] if look else []), None


def id_job(i, layout, take):
    return f"N{i:02d}-{LAYOUTS[layout]}{take}"


def block_job(k, layout, take, prompt, images, model="seedance-2.5", res="480p"):
    """A prompts/…jobs.jsonl line for cremi-submit.py. Paths are relative to the project folder."""
    return {"id": id_job(k["i"], layout, take), "lane": "cremi", "model": model, "resolution": res,
            "aspect_ratio": "16:9", "duration": C.gen_seconds(k["length_s"]), "ref_s": round(k["length_s"], 2),
            "prompt": prompt, "video": [f"dance/ref/block-{k['i']:02d}.{REF_FILES[layout]}.mp4"],
            "audio": [f"dance/ref/block-{k['i']:02d}.music.wav"], "ref_images": list(images), "block": k["i"],
            "layout": layout, "takes": take}


def dry_run_gate(jobs, prices, cap, spent, missing_files=(), missing_images=None):
    """DRY-RUN gate — spends nothing, only tells whether the real submit would pass the money gate (rules of
    cremi-submit.py / cremi-spend.py).

    prices: {id: credit|None}. Returns (code, total, [reasons]). Codes: 0 pass · 3 no cap · 4 over the cap · 5 price
    missing · 6 missing files / character images. Reasons are in check order; the code is the FIRST failure (as in the
    real gate)."""
    reasons, code = [], 0
    total = sum(c for c in prices.values() if c is not None)
    if cap is None:
        reasons.append("project.json has no credit_cap — ask the user ONCE, record it with project.py cap")
        code = code or 3
    missing_prices = [j["id"] for j in jobs if prices.get(j["id"]) is None]
    if missing_prices:
        reasons.append(f"no quote yet for: {', '.join(missing_prices)}")
        code = code or 5
    if cap is not None and spent + total > cap:
        reasons.append(f"spent {spent} + {total} > cap {cap}")
        code = code or 4
    if missing_files:
        reasons.append(f"missing reference files: {', '.join(sorted(set(missing_files)))} — run compose-ref.py")
        code = code or 6
    if missing_images:
        reasons.append(missing_images)
        code = code or 6
    return code, total, reasons
