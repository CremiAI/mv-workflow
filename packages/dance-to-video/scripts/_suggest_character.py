"""Use case 4 — NO CHARACTER: suggest characters that fit the choreography style + song tempo, then build
`assets.json` entries from a dance TEMPLATE (character = identity; look = outfit + makeup, editable) so
mv-character-sheet can assemble the sheet prompt. Standard library, $0, tested. Descriptions are written in English
(prompt text), following mv-character-sheet/references/description-rules.md: identity (age, build, face, hair) on the
character; clothes, shoes, makeup on the look (wardrobe).

Dance template rules: the outfit keeps ARMS AND LEGS READABLE (contrast with the background, no long hems covering the
legs unless the style needs them), shoes grip the floor, hair neat or tied (loose hair only for contemporary), makeup
that holds under stage lights.
"""

GROUPS = {  # library styles → suggestion group
    "hiphop": "street", "street": "street", "choreo": "street", "bboy": "street", "breakdance": "street",
    "club": "club", "party": "club", "freestyle": "club", "joyful": "club", "couple": "club",
    "contemporary": "contemporary", "slow": "contemporary",
    "folk": "folk", "african": "folk", "asian": "folk", "european": "folk",
}

TEMPLATES = {
    "street": [
        {"label": "confident street dancer", "age": "early 20s", "build": "lean and athletic, low centre of gravity",
         "face": "square jaw, deep-set dark eyes, thick straight brows, a small chip in one front tooth",
         "hair": "black hair in short twists, faded at the sides",
         "outfit": "oversized cropped black windbreaker over a white tank, loose cargo pants cinched at the ankle, "
                   "chunky white high-top sneakers",
         "makeup": "matte skin, defined brows, no shine"},
        {"label": "sharp female choreo dancer", "age": "mid 20s", "build": "compact and strong, square shoulders",
         "face": "heart-shaped face, wide-set hooded eyes, straight nose, full lower lip, a freckle under the left eye",
         "hair": "jet-black hair in a high sleek ponytail",
         "outfit": "fitted black crop top, high-waisted grey track pants with white side stripes, black platform "
                   "sneakers",
         "makeup": "winged eyeliner, matte nude lip, light contour that holds under hard light"},
        {"label": "high-energy bboy", "age": "late teens to early 20s", "build": "wiry, long arms, springy stance",
         "face": "narrow face, bright almond eyes, quick wide grin, slightly crooked nose",
         "hair": "short bleached buzz cut",
         "outfit": "sleeveless orange hoodie, black nylon track pants, flat-soled suede "
                   "sneakers, wrist sweatbands",
         "makeup": "none beyond a matte finish"},
    ],
    "club": [
        {"label": "radiant party girl", "age": "mid 20s", "build": "slim with long legs",
         "face": "oval-to-long face, large round eyes, high cheekbones, small gap between front teeth",
         "hair": "shoulder-length copper bob with blunt fringe",
         "outfit": "silver sequinned halter top, black wide-leg trousers that stop above the ankle, white "
                   "low-top sneakers",
         "makeup": "glitter on the eyelids, glossy pink lip, soft highlight"},
        {"label": "relaxed club guy", "age": "late 20s", "build": "medium build, relaxed shoulders",
         "face": "round face, soft brown eyes with laugh lines, short beard",
         "hair": "dark wavy hair pushed back",
         "outfit": "open short-sleeve printed shirt over a plain tee, slim black jeans, clean white sneakers",
         "makeup": "matte skin"},
        {"label": "free-spirited female freestyler", "age": "early 20s", "build": "petite and quick",
         "face": "small pointed chin, upturned eyes, button nose, dimple on the right cheek",
         "hair": "long black hair in two high space buns",
         "outfit": "neon green mesh long-sleeve over a black bralette, black biker shorts, chunky sneakers",
         "makeup": "graphic neon liner, clear gloss"},
    ],
    "contemporary": [
        {"label": "fluid female contemporary dancer", "age": "mid 20s", "build": "long-limbed, elegant posture",
         "face": "long face, calm narrow eyes, straight brows, thin lips",
         "hair": "long dark hair worn loose",
         "outfit": "flowing sleeveless ivory dress cut above the knee, bare feet",
         "makeup": "dewy skin, soft brown eyes, bare lip"},
        {"label": "male contemporary dancer", "age": "late 20s", "build": "tall, lean and flexible",
         "face": "angular face, deep-set grey eyes, strong nose",
         "hair": "chin-length dark hair tucked behind the ears",
         "outfit": "loose charcoal linen shirt, soft wide trousers, bare feet",
         "makeup": "matte skin"},
        {"label": "lyrical female dancer", "age": "early 30s", "build": "slender, strong core",
         "face": "soft round face, wide-set dark eyes, small mouth",
         "hair": "dark hair in a low bun",
         "outfit": "fitted dusty-blue leotard with a sheer wrap skirt, nude jazz shoes",
         "makeup": "soft rose blush, subtle liner"},
    ],
    "folk": [
        {"label": "modern folk dancer", "age": "mid 20s", "build": "sturdy and grounded",
         "face": "broad face, warm dark eyes, wide smile with prominent cheekbones",
         "hair": "long black hair in a single thick braid",
         "outfit": "modern take on a traditional embroidered top in red and gold, wide pleated skirt to mid-calf, "
                   "flat leather shoes",
         "makeup": "bold red lip, defined brows"},
        {"label": "male folk dancer", "age": "late 20s", "build": "broad-shouldered, strong legs",
         "face": "square face, heavy brows, steady dark eyes",
         "hair": "short black hair",
         "outfit": "loose white tunic with a woven sash, dark trousers tucked into soft boots",
         "makeup": "matte skin"},
        {"label": "female festival dancer", "age": "early 20s", "build": "slim, light on her feet",
         "face": "small oval face, bright upturned eyes, freckles across the nose",
         "hair": "dark hair in two braids with ribbon ends",
         "outfit": "short embroidered vest over a white blouse, twirling knee-length skirt, flat ankle-strap shoes",
         "makeup": "rosy cheeks, natural lip"},
    ],
}


def group_from_styles(styles):
    """Styles of the choreography segments → suggestion group (majority wins; tie ⇒ order in TEMPLATES)."""
    counts = {}
    for p in styles or []:
        if p in GROUPS:
            counts[GROUPS[p]] = counts.get(GROUPS[p], 0) + 1
    return max(TEMPLATES, key=lambda g: (counts.get(g, 0), -list(TEMPLATES).index(g))) if counts else "club"


def tempo_feel(bpm):
    return "slow, lyrical" if bpm < 100 else "medium, steady bounce" if bpm <= 125 else "fast, explosive"


def entry(template, name, outfit=None, makeup=None, dancers=1):
    """Template → two assets.json entries: character (identity) + dance look (outfit + makeup, editable)."""
    char = {"kind": "character", "type": "group" if dancers > 1 else "person", "who": "dancer",
          "description": f"{template['age']}, {template['build']}; {template['face']}; {template['hair']}.",
          "age": template["age"], "hair": template["hair"], "face_hidden": False, "refs": [], "status": "draft",
          "url": None, "source": "dance-to-video/suggest-character"}
    if dancers > 1:
        char["members"] = dancers
        char["description"] = (f"A dance crew of exactly {dancers} different people led by one {template['age']} dancer: "
                             + char["description"] + " Each member differs in age, build and face shape.")
    look = {"kind": "wardrobe", "wears": [name], "status": "draft", "url": None, "refs": [],
            "description": f"Dance look: {outfit or template['outfit']}. Makeup: {makeup or template['makeup']}. "
                           "Clothes let arms and legs read clearly against the background; footwear grips the floor.",
            "outfit": outfit or template["outfit"], "makeup": makeup or template["makeup"]}
    return {name: char, f"{name} dance look": look}


def redraw(name, old_char, group, outfit=None, makeup=None, dancers=1):
    """Use case 1 — character ALREADY EXISTS: redraw from the dance template. KEEP the identity (description + old
    image as ref), change only the look (outfit + makeup; default from the style group). Group dance ⇒ add ONE group
    sheet `<name> crew` (members N, different faces, led by `name`) — design decision: one group sheet, not N separate
    sheets."""
    template = TEMPLATES[group][0]
    out = {}
    if old_char.get("status") != "approved":
        out[name] = dict(old_char, status="draft")      # old sheet not approved ⇒ redraw, same description + the user's old images (refs)
    # look: mv-character-sheet attaches the wearer's sheet (wears) as @Image itself ⇒ no duplicate ref here
    out[f"{name} dance look"] = entry(template, name, outfit, makeup)[f"{name} dance look"]
    refs = [{"role": "character", "name": name, "url": old_char["url"]}] if old_char.get("url") else []
    if dancers > 1:
        out[f"{name} crew"] = {
            "kind": "character", "type": "group", "who": "dancer", "members": dancers, "refs": refs,
            "status": "draft", "url": None, "source": "dance-to-video/suggest-character",
            "description": (f"A dance crew of exactly {dancers} different people. Member 1 is "
                            + (f"@{name}" if refs else name) + ": "
                            f"{old_char.get('description', '').strip()} The other {dancers - 1} members each differ "
                            "in age, build, face shape and hair; all wear the dance look.")}
    return out
