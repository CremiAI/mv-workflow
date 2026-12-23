"""Assemble design-sheet prompts (character · wardrobe · element · props board · location), $0.

Run:    python3 -I build_sheet_prompt.py <mv_dir> [--only key1,key2] [--force-redraw key]
Reads   <mv_dir>/assets/assets.json   (schema: mv-character-sheet/references/assets-json.md)
Writes  <mv_dir>/assets/<kind>/<key>/prompt.txt   and   <mv_dir>/assets/sheet-commands.sh (only PRINTS commands, runs nothing)
Prints  the price table, lint warnings, refs still missing a URL.  Exits 2 when assets.json is broken / an @ tag has no image.

Assembly order: Style → References → sheet_layout → "Name: description" → fixed line per kind → capture/medium line →
Avoid. The wording is the workflow's own; the rules behind it are cited by recipe-book ID.
"""
import json
import os
import re
import shlex
import sys

for _s in (sys.stdout, sys.stderr):  # Windows: the default cp1252 pipe breaks non-ASCII output
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "scripts"))
try:
    from _live_prices import image_price  # noqa: E402 — live prices (`cremi tools`); the repo keeps no price table
except ImportError:  # skill copied out of the repo ⇒ no price estimate
    def image_price(model, res, quality=None):
        return None
# money gate: sheet-commands.sh runs from mv_dir, each line goes through cremi-spend.py (exit ≠ 0 when no cap is set)
GATE = '"' + os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "mv-make", "scripts",
                                            "cremi-spend.py")) + '"'
USD = (0.0125, 0.016)  # $/credit (customer top-up price, 2026-11)

# one person (character sheet: face grid + two full figures; MS-08, AB-18)
LAYOUT_PERSON = (
    "One wide image: a model sheet for a single person against a flat mid-grey studio wall, lit softly from one "
    "side; the face is at ease and quietly alive, the eyes engaged rather than vacant. Left side: four "
    "head-and-shoulders close-ups in a 2x2 grid, all at the same size - front (top left), three-quarter front with "
    "both eyes showing (top right), profile looking toward the left edge (bottom left), profile looking toward the "
    "right edge (bottom right). Right side: two full figures next to each other, each spanning the whole image "
    "height from head to shoes, standing loosely - one facing the camera, one turned away in a rear three-quarter "
    "view. Face, hair, body shape and proportions match across all panels, and the two profiles are drawn "
    "separately, never one flipped from the other. Clothing: a simple fitted mid-grey top and trousers with no print.")
# animal with a role — the person layout without the clothing part (LC-13: register the dog as a character)
LAYOUT_ANIMAL = (
    "One wide image: a model sheet for a single animal against a flat mid-grey studio wall, lit softly from one "
    "side, calm and alert. Left side: four head close-ups in a 2x2 grid, all at the same size - front (top left), "
    "three-quarter with both eyes showing (top right), profile looking toward the left edge (bottom left), profile "
    "looking toward the right edge (bottom right). Right side: two whole-body views next to each other, each as tall "
    "as the image allows, standing easy on all four legs from nose to tail - a side view looking toward the left "
    "edge, and a front three-quarter view. Coat colour, markings, build and proportions match across all panels, "
    "and the two profiles are drawn separately, never one flipped from the other. The animal is bare: no collar, "
    "harness or clothes.")
# group with a role = ONE group character, ONE sheet (DEC-05, MC-15; RS2-27 a face close-up panel per member;
# STD-18 state the head count)
LAYOUT_GROUP = (
    "One wide image: a model sheet for a group of EXACTLY {n} different people against a flat mid-grey studio wall, "
    "lit softly from one side, faces at ease and quietly alive. Upper row: {n} front head-and-shoulders close-ups "
    "next to each other at the same size, one per member, in the order the description lists them. Lower row: the "
    "same {n} people standing next to each other, whole figure from head to shoes, facing the camera, in the same "
    "order. Each member has one face, hair and build in both rows, and no two members look alike. Clothing for "
    "everyone: a simple fitted mid-grey top and trousers with no print.")

# worn outfit (exactly 1 wearer): front close-up + three full-length views, then four crops
LAYOUT_WARDROBE_ON = (
    "Outfit reference for @{w}: one wide image in two rows, light-grey seamless studio backdrop, soft light from one "
    "side. Upper row, roughly two thirds of the height, four views of @{w}: a head-and-shoulders close-up of the face "
    "taking about a quarter of the width, then three full-length views at the same scale - front, side at 90 "
    "degrees, back - from head to shoes, heads and feet level, posture relaxed and neutral. Lower row: four "
    "same-size crops of the outfit on the body, without the face or the whole figure - the signature detail as worn, "
    "the footwear, a close look at the main garment's material, and a strip of flat fabric swatches, one per main "
    "fabric. Every panel shows the same face, hair, build, garments, colours and fastenings, and @{w} is the only "
    "person in it.")
# garments only (≥2 wearers or none — SP-20: a mannequin gets drawn into the clip as a person)
LAYOUT_WARDROBE_OFF = (
    "Outfit sheet with the garments on their own - no person, mannequin or form inside them: one wide image split "
    "into eight same-size panels, four across and two down, light-grey seamless backdrop, soft light from one side. "
    "Upper row: (1) the whole outfit laid flat and seen from overhead, layered in the order it is put on, with any "
    "footwear and accessories placed under the hem; (2) the garments on one plain hanger, seen from the front; (3) "
    "the same from the back; (4) the same from the side that carries the distinctive detail. Lower row: (5) a close "
    "crop of the collar, the sleeve seam and the fabric texture; (6) a close crop of the defining fastening, "
    "embroidery or trim; (7) the hem, next to the footwear if there is any; (8) the accessories over a strip of small "
    "fabric swatches - an outfit without accessories uses this panel for a construction detail no other panel "
    "shows. All panels show the same garments with the same cut, colour and fastenings, and each shows something "
    "the others do not. A barefoot outfit has no shoes anywhere. Left and right match how the outfit is worn; no "
    "panel is a mirror image standing in for a turn.")
# many props on one sheet: one row per object, sizes in cm, natural objects irregular
LAYOUT_PROPS = (
    "PROPS BOARD: a single image holding ALL the objects listed below, set out like an inventory photograph from a "
    "props department on a seamless neutral background - spaced evenly on a tidy grid, no overlaps, every object "
    "captioned with its name.\nOne row per object: an overall three-quarter view, a side or back view that shows "
    "geometry the first view hides, and one BIG close crop of its material, markings, fasteners or controls. Skip a "
    "mirror-twin view of a symmetric object. Show an object open, closed or moved only when its design says so, with "
    "the same hinges, number of parts and proportions in each state.\nOnly the listed objects appear: add none to "
    "fill space and leave none out. An object keeps its shape, proportions, material, colour, wear and markings in "
    "every view. Every row gives the object's length and width in centimetres next to it. Something natural or "
    "alive (flower, leaf, fruit, feather, branch, stone) appears as a single specimen the way it grows or is found: "
    "irregular, never perfectly symmetric, never looking moulded, plastic or waxy.")

WARDROBE_ITEMS = ("Draw the garments and items the description lists and nothing more; a religious or cultural item "
                  "the wearer always wears (hijab, turban, kippah, veil, kufi) stays exactly as in their reference.")
LOCATION_REVERSE = "Move the camera, keep the place: a reverse angle shows the real opposite side, not a flipped copy."
OBJECT_TEXT = (
    "Writing on an object in the picture (a sign, label, page or screen) appears ONLY when this brief spells out the "
    "words, and then those words exactly. Do not make up text, and do not cover a writing surface with marks that "
    "look like script: when the words are not given, keep the writing blurred, turned away, hidden or out of focus, "
    "so none of it reads as language.")
CROWD_SAME = "the same people throughout all views"  # replaces "empty of people" when the place has a crowd
CROWD_LINE = (  # MC-14
    "People: the place is in use, with {crowd}. They are everyday background people in ordinary clothes, every one a "
    "different person, busy with something, at the same density in every view; none is a main character, no one "
    "stands alone in the middle, and no one looks at the camera.")
EMPTY_OF_PEOPLE = re.compile(r"\b(?:the\s+(?:[\w-]+\s+){1,2})?empty of people\b", re.IGNORECASE)  # "the room empty of people"
CAPTURE = {  # realistic style only; drawn styles use medium_line (PD-08)
    "character": "A real photograph taken on a full-frame camera with an 85mm lens, soft side light, every panel in "
                 "sharp focus; skin, hair and fabric look the way a camera actually records them.",
    "wardrobe": "A real photograph of real sewn garments, taken on a full-frame camera, soft side light, every panel "
                "in sharp focus; the fabric shows its actual weight, drape, creases, seams and stitching.",
    "location": "Each view is a real photograph of a real, built place, taken on a full-frame camera from where a "
                "person, a ladder or a drone could be; surfaces show their texture, wear and small flaws.",
    "element": "A real product photograph of a real, made object, taken on a full-frame camera, soft side light, "
               "every panel in sharp focus; material, finish, wear and small flaws look the way a camera actually "
               "records them.",
}
AVOID = {
    # Plain clothes only: makeup, piercings, hair colour and braids identify the person, and every clip takes the face
    # from this sheet. So the avoid line forbids only what the description leaves out.
    "character": "Avoid: any text, captions or watermark; anyone else in frame; props; makeup, jewellery or "
                 "accessories that are not in the description.",
    "animal": "Avoid: any text, captions or watermark; another animal; any person; props.",
    "group": "Avoid: any text, captions or watermark; a head count other than {n}; props; makeup, jewellery or "
             "accessories that are not in the description.",
    "location": "Avoid: people or human figures, mannequins, crowds, watermark, lettering nobody asked for, real "
                "brands or logos.",
    "location_crowd": "Avoid: mannequins, an empty place, watermark, lettering nobody asked for, real brands or logos.",
    "wardrobe": "Avoid: any text, captions or watermark.",
    "element": "Avoid: people, faces, objects that are not listed, watermark, lettering nobody asked for, real brands "
               "or logos.",
}
REF_LABEL = {
    # sheets that draw no person
    "concept": ("the concept image the user approved, which sets this film's look: follow its palette, light, "
                "materials and world, and match anything it shows of what this sheet draws; keep this sheet's own "
                "layout and backdrop, leave out every person in it, and draw none of the traces the film's action "
                "leaves (ink, paint, footprints, spills)"),
    # the character sheet reads the face FROM the concept image (RS2-25: a sheet that redraws the face from text
    # drifts away from the concept card)
    "concept_person": ("the concept image the user approved, which sets how {name} looks: draw the same {who} it "
                       "shows, with the same face, age, build and hair, on this sheet's layout, backdrop and plain "
                       "grey clothes; take nothing else from it, not its frames, setting, clothes or other people"),
    "photo": "the user's own photo of {name}: the face, hair and build to draw, kept exactly as photographed",
    # when a character sheet is the ref of a wardrobe sheet
    "character": "the character sheet for {name}: who they are and their face; the clothes come from the scene's looks",
    "element": "the element sheet for {name}",
}
LINT = [  # (pattern, kinds it applies to, warning, source)
    (r"oval face|narrow[- ]shoulder|wide-set dark eyes|glossy straight hair|straight black bob", {"character"},
     "stock facial features — describe this person's own features", "character guide, MS-08"),
    (r"\b(cap|hat|jacket|shirt|coat|jeans|boots?|dress|necklace|ring|glasses)\b", {"character"},
     "clothing/accessories belong to wardrobe or element, not to the character description", "character guide"),
    (r"plastic|waxy|airbrush|smooth(ed)? skin|flawless|pores|micro-texture", {"character", "wardrobe"},
     "don't command or forbid a skin texture; remove the words that cause it (write affirmatively)",
     "AB-18, PD-61, AB-23"),
    (r"billow|mid-swirl|flutter|blowing|in motion", {"wardrobe", "element"},
     "describe the fabric at rest", "wardrobe guide"),
    (r"mannequin|dress form", {"wardrobe", "location", "element"}, "a mannequin gets drawn into the clip as a person",
     "SP-20"),
    (r"\b(35 ?mm|kodak|arri|sony|canon|leica|vision3|f/\d)", {"location", "element", "wardrobe", "style"},
     "camera/lens/film names can get drawn as objects", "NG4-12"),
    (r"\bpacked\b(?!-)|\bhundreds\b|\ba sea of\b", {"location"},
     "state a crowd as a number + clothing ('about forty … in …')", "SP-11, MS-09"),
]


def die(msg):
    print("ERROR:", msg)
    sys.exit(2)


def credits(cfg):
    return image_price(cfg["model"], cfg["resolution"])  # None = price unreadable; the cremi-spend.py gate still blocks


def url_of(entry):
    """Real URL, or None when empty / only a placeholder image (`placeholder: true`)."""
    return None if entry.get("placeholder") else (entry.get("url") or None)


def ref_label(ref, item):
    lab = ref.get("label") or REF_LABEL[ref.get("role", "concept")]
    return lab.format(name=ref.get("name") or item["name"], who=item.get("who", "person"))


def resolve_tags(text, refs, label):
    """@Name → @ImageN in send order (the CLI's image mention form). A tag with no image ⇒ stop."""
    names = {r["name"].casefold(): i for i, r in enumerate(refs, 1)
             if r.get("name") and not r.get("role", "").startswith("concept")}
    if names:
        pat = re.compile("@(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")\b",
                         re.IGNORECASE)
        text = pat.sub(lambda m: f"@Image{names[m.group(1).casefold()]}", text)
    left = re.findall(r"@(?!Image\d)\w+", text)
    if left:
        die(f"{label}: tag {left} has no attached image (Cremi rejects it before charging)")
    return text


def assemble(kind, item, cfg, refs, body):
    style = cfg.get("style", {}).get("location" if kind == "location" else "sheet", "").strip().rstrip(". ")
    lines = [f"Style: {style}."] if style else []
    if refs:
        lines.append("References: " + "; ".join(f"@Image{i} is {ref_label(r, item)}" for i, r in enumerate(refs, 1)) + ".")
    lines += [resolve_tags(b, refs, item["name"]) for b in body if b]
    craft = CAPTURE.get({"props": "element", "animal": "character", "group": "character"}.get(kind, kind))
    lines.append(craft if cfg.get("bucket", "realistic") == "realistic" else cfg.get("medium_line", ""))
    akey = "location_crowd" if kind == "location" and item.get("crowd") else {"props": "element"}.get(kind, kind)
    lines.append(AVOID[akey].format(n=item.get("members", 1)))
    return "\n".join(l for l in lines if l)


def concept_ref(cfg, person=False):
    c = cfg.get("concept")
    return [{**c, "role": "concept_person" if person else "concept"}] if c else []


def build(kind, item, cfg, items):
    desc = item.get("description", "").strip()
    if not desc and kind != "props":
        die(f"{item['name']}: missing description")
    name, own = item["name"], item.get("refs", [])
    if kind == "character":
        sub = item.get("type", "person")
        refs = own + concept_ref(cfg, person=True)  # client photo first (MQ2-05), concept image after (RS2-22)
        layout = {"person": LAYOUT_PERSON, "animal": LAYOUT_ANIMAL}.get(sub) or LAYOUT_GROUP.format(n=item.get("members", 1))
        lock = [f"apparent age {item['age']}" if item.get("age") else "", f"hair {item['hair']}" if item.get("hair") else ""]
        lock = ("Locked identity: " + "; ".join(p for p in lock if p) + ".") if any(lock) else ""
        return assemble({"person": "character"}.get(sub, sub), item, cfg, refs, [layout, f"{name}: {desc}", lock]), refs
    if kind == "wardrobe":
        wears = item.get("wears", [])
        w = items.get(wears[0]) if len(wears) == 1 else None
        if len(wears) == 1 and (not w or w.get("kind") != "character"):
            die(f"{name}: wearer {wears[0]} is not in assets.json yet (kind character)")
        if w and w.get("type", "person") == "person":  # the worn layout is for ONE person; group/animal ⇒ garments only
            refs = [{"role": "character", "name": wears[0], "path": w.get("file"), "url": url_of(w)}]
            layout = LAYOUT_WARDROBE_ON.format(w=wears[0])
        else:
            refs, layout = concept_ref(cfg), LAYOUT_WARDROBE_OFF  # wardrobe guide: shared look ⇒ concept image
        refs += own
        return assemble(kind, item, cfg, refs, [layout, f"{name}: {desc}", WARDROBE_ITEMS]), refs
    refs = concept_ref(cfg) + own
    if kind == "element":
        return assemble(kind, item, cfg, refs, [item["sheet_layout"], f"{name}: {desc}", OBJECT_TEXT]), refs
    if kind == "props":
        objs = "\n".join(f"{o['name']}: {o['description']}" for o in item["objects"])
        layout = LAYOUT_PROPS if cfg.get("bucket", "realistic") == "realistic" else LAYOUT_PROPS.replace(
            "inventory photograph", "inventory sheet")  # drawn styles
        return assemble(kind, item, cfg, refs, [layout, "Objects:\n" + objs, OBJECT_TEXT]), refs
    if kind == "location":
        layout, crowd = item["sheet_layout"], item.get("crowd", "").strip().rstrip(".")
        if crowd:  # a crowd replaces "empty of people"
            layout = EMPTY_OF_PEOPLE.sub(CROWD_SAME, layout)
            desc = EMPTY_OF_PEOPLE.sub(CROWD_SAME, desc)
        body = [layout, f"{name}: {desc}", CROWD_LINE.format(crowd=crowd) if crowd else "", LOCATION_REVERSE, OBJECT_TEXT]
        return assemble(kind, item, cfg, refs, body), refs
    die(f"unknown kind {kind}")


def lint(kind, item, looks):
    warn = []
    text = " ".join([item.get("description", ""), item.get("sheet_layout", ""),
                     " ".join(o.get("description", "") for o in item.get("objects", []))])
    k = {"props": "element"}.get(kind, kind)
    if kind == "character" and item.get("type", "person") != "person":
        k = "animal_or_group"
    for pat, kinds, msg, src in LINT:
        if k in kinds and re.search(pat, text, re.IGNORECASE):
            warn.append(f"{msg} ({src})")
    if k == "character" and item.get("hair") and re.search(LINT[1][0], item["hair"], re.IGNORECASE):
        warn.append("the hair lock names clothing (a hat…): lock one hairstyle only (character guide)")
    if kind == "wardrobe" and len(looks) > 1:  # wardrobe guide — each look has ≥2 words of its own
        words = lambda s: set(re.findall(r"[a-z]{4,}", s.lower()))
        mine = words(item["description"]) - set().union(*(words(o["description"]) for o in looks if o is not item))
        if len(mine) < 2:
            warn.append(f"look has only {len(mine)} words of its own, needs ≥2 (wardrobe guide)")
    if kind == "location" and not item.get("crowd") and not re.search(
            r"\b(nobody|no one|no people|empty of people)\b", item["description"], re.IGNORECASE):
        warn.append("empty place: end the description with a sentence saying nobody is there (MC-14)")
    if kind == "character" and item.get("face_hidden") and not item.get("face_hidden_source"):
        warn.append("face_hidden needs the client's own words quoted in face_hidden_source (MA-16)")
    return warn


KINDS = [("character", "characters"), ("element", "elements"), ("props_board", "props"),
         ("wardrobe", "wardrobe"), ("location", "locations")]  # ref dependency order: characters → objects → wardrobe → places


def main(argv):
    if len(argv) < 2:
        die(__doc__)
    mv = argv[1]
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    force = set(argv[argv.index("--force-redraw") + 1].split(",")) if "--force-redraw" in argv else set()
    try:
        raw = json.load(open(os.path.join(mv, "assets", "assets.json"), encoding="utf-8"))
    except (OSError, ValueError) as e:
        die(f"reading assets/assets.json: {e}")
    cfg = {"model": "gpt-image-2", "resolution": "2K", "aspect_ratio": "16:9", **raw.get("_project", {})}
    items = {n: {**v, "name": n} for n, v in raw.items() if not n.startswith("_") and isinstance(v, dict)}
    for n, v in items.items():
        v.setdefault("key", re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-"))
    cmds = ["#!/bin/sh", "# PRINTED FOR REVIEW — run one line at a time after the user approves the cap. cd into mv_dir first. Each line goes through the money gate cremi-spend.py (no cap ⇒ stop; on success it records the sheet url in assets.json).", "set -e"]
    rows, total = [], 0
    for kind, sub_dir in KINDS:
        group = [v for v in items.values() if v.get("kind") == kind]
        for item in group:
            if only and item["key"] not in only and item["name"] not in only:
                continue
            if item.get("status") == "approved" and item["key"] not in force:
                rows.append((kind, item["key"], 0, "approved — not redrawn (PD-64)", []))
                continue
            k = "props" if kind == "props_board" else kind
            prompt, refs = build(k, item, cfg, items)
            rel = os.path.join("assets", sub_dir, item["key"])
            os.makedirs(os.path.join(mv, rel), exist_ok=True)
            open(os.path.join(mv, rel, "prompt.txt"), "w", encoding="utf-8").write(prompt + "\n")
            urls, missing = [], []
            for r in refs:
                u = url_of(r)
                urls.append(u or f"<URL:{r.get('path') or r.get('name')}>")
                if not u:
                    missing.append(r.get("path") or r.get("name"))
            ref = (" --reference " + " ".join(f'"{u}"' for u in urls)) if urls else ""
            cmds.append(f'python3 -I {GATE} . --id sheet:{item["key"]} --asset {shlex.quote(item["name"])} -- cremi --json image "$(cat {rel}/prompt.txt)" --model {cfg["model"]} --resolution '
                        f'{cfg["resolution"]} --aspect-ratio {cfg["aspect_ratio"]}{ref} -o {rel}/sheet.png')
            cr = credits(cfg)
            total += cr or 0
            cr = "?" if cr is None else cr
            warns = lint(k, item, group)
            if missing:
                warns.append("ref has no URL yet: " + ", ".join(map(str, missing)) + " (cremi --json upload <file>)")
            rows.append((kind, item["key"], cr, f"{len(prompt)} chars, {len(refs)} ref", warns))
    open(os.path.join(mv, "assets", "sheet-commands.sh"), "w", encoding="utf-8").write("\n".join(cmds) + "\n")
    for kind, key, cr, note, warns in rows:
        print(f"{kind:11} {key:20} {cr:3} cr  {note}")
        for w in warns:
            print(f"{'':14}⚠ {w}")
    spent, cap = 0, None
    if os.path.exists(os.path.join(mv, "spend-log.jsonl")):
        spent = sum(json.loads(l).get("credit", 0) for l in open(os.path.join(mv, "spend-log.jsonl"), encoding="utf-8")
                    if l.strip())
    if os.path.exists(os.path.join(mv, "project.json")):
        cap = json.load(open(os.path.join(mv, "project.json"), encoding="utf-8")).get("credit_cap")
    if any(r[2] == "?" for r in rows):
        print("⚠ could not read live prices (`cremi tools`) — the total below is incomplete; run `cremi doctor`")
    print(f"TOTAL {total} cr ≈ ${total * USD[0]:.2f}–{total * USD[1]:.2f} · spent {spent} · cap "
          f"{cap if cap is not None else 'NOT SET — ask the user once, then: python3 -I .claude/skills/mv-make/scripts/project.py cap <mv_dir> <credits>'}")
    if cap is not None and spent + total > cap:
        print("⚠ over the cap: do not run, ask the user again")
    print(f"commands: {os.path.join(mv, 'assets', 'sheet-commands.sh')}")


if __name__ == "__main__":
    main(sys.argv)
