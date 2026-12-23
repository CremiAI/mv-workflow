# Concept file format

Keep the labels exactly as written below (English): `scripts/check-concept.py` reads them. Values may be in any
language (an American client ⇒ English). `Places:`, `Wardrobe:`, `Props:`: `;` separates items, `,` stays inside one
item.

## `concept/options.md` (round 1)

```
## Storyline Summary
<one paragraph about the song itself: images in the lyrics, rhythm, voice> + one sentence per option: what the viewer sees, whom they follow, how it ends.

## Option 1
Title: <title, English first>
Format: story | conceptual | dance | performance
Archetype: <an archetype slug or a few words of your own>
Register: grounded | heightened | fantasy | surreal | stylised — <the rule of the world>
Theme: <one sentence>
Emotional core: <one sentence>
Premise: <2–3 sentences: who, where, what happens; where the lead starts, the lowest point, where it ends — in things a camera sees>
Chapters: 1 <Name> (m:ss–m:ss): <A> → <B>; 2 …        (story options only)
Arc: rise | fall | reversal | loop | parallel | no_arc | user_plot — <what changes>
Signature device: <device> — <the lyric image it hangs on>
Hook image: <one frame to remember: who does what, pose, clothes, light, on which lyric line; changes at each chorus>
Palette: <strategy> — #RRGGBB name; #RRGGBB name (≥2 hex codes)
Lighting: <light source, direction, colour temperature>
Energy: static | measured | dynamic | kinetic — <felt tempo, suggested clip length, steady motion within a clip, where it rises/falls>
Places: <Name — materials, set dressing, what is where>; …
Wardrobe: <Look name — who wears it, fabric, colour, cut>; …
Props: <Name — meaning in the story — where it appears>; …
Sections: <walk through every section by the labels and timings of song.json>
Production risk: <one risk + the choice in the option that keeps it from breaking>
```

Add `Choreography:` only when someone dances. Client script ⇒ `Arc: user_plot` in all three.

## `concept.md` (after the user picks — expansion)

```
# Concept — <Title>
## Storyline Summary        (summary of the whole chosen story arc)
Title: / Format: / Theme: / Emotional core: / Premise: / Arc: / Signature device: / Hook image:  (keep these lines)
## Chapters                 (story) — `- N Name (m:ss–m:ss) — <sections covered>: A → B`
## Beat sheet               — one row per song.json section, in order:
- <label> (m:ss–m:ss) | role: setup|escalate|turn|payoff|coda | device: <state at the end of the section> | lead: <action + face/body> [| foretaste: …]
## Look
### Palette   — colours with ratios (e.g. 60/30/10)
### Capture   — a film-look sentence, NO camera/lens/film names
### Lighting  — 2–5 setups: source, direction, colour temperature; low-key stated in numbers
### Energy    — energy + how the camera carries it
## World      — each place: materials, period, set dressing, what is where, 2–3 moving background things
## Wardrobe   — each look: wearer, fabric, colour, cut
## Props      — `Name: meaning and how it changes` (the motif lists each state by chapter)
## Cast       — each character: origin (from the brief), age, appearance anchors; the asset type: character | element | wardrobe | location
## Hard requirements check  — table: brief hard requirement ↔ the concept line that holds it
```

## Default look for the "dark, warm, one light source" template (R1 §5.3 template A; Process v1 §03)

- Palette 60/30/10 = near-black/charcoal · tungsten amber · cream/skin (R1 §5.3.1). If the client/brief gives another
  palette, follow the brief.
- Capture (T3 sentence, paste as is): "Film-like image: fine organic grain, soft highlight roll-off, rich blacks that keep a
  little detail, shallow depth of field with the background in soft blur, gentle halation around practical lights."
  Do not write 35 mm, Kodak, ARRI, Sony…: the model may draw them as objects in the scene (Process v1 §03; R4 Q6).
- Lighting: **one** real light source per scene, no fill; say it in numbers: "the lamp is the only source, no fill, about
  8:1 key to fill; background two to three stops darker than the face" (R1 T4).
- Light–dark rhythm by section: verse dark (Y ~45), chorus opens up (Y ~65); target sd of L* across frames ≥10
  (R1 T6, §5.3.3).
- The look must go into the IMAGES (concept, location sheet, first frame): clips follow the image, words in the clip
  prompt have <3 % effect (STD-35, MQ1-03, R1 §4c).

## Number suggestions (estimates, the script decides — DEC-01, DEC-04)

| Item | Starting suggestion | Note |
|---|---|---|
| Number of places | 1–3 (PD-07); long stories 3–5 | each place = 1 paid location sheet |
| Props | appear in ≤⅓ of scenes, except the motif | the motif follows the Beat sheet (MA-14) |
| Full-body people per frame | ≤3, apart from each other | a shooting tip for Seedance/H3, not a ban |
| Clip length | 5–8 s for fast songs, 10–15 s for slow songs | reference hits cut at 2–4 s in post (R2; C1 §4.1) |
| Face close-ups | ~1/5–1/4 of the lead's screen time (SP-23) | C1: ≥40 % close/medium close-ups for an intimate sad song |
