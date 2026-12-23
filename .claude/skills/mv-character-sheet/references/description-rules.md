# Writing a character `description`

Sources: the workflow's character rules + the recipe book. Write in English.

## Sources of appearance, in order of precedence
1. The client's own words (brief, chat from the user or the client).
2. **The approved concept image** — the source of truth for appearance; it beats every "diversity" rule (RS2-22). Look at the image before writing, supporting roles included (RS2-25).
3. Client photos. Every identifying trait that exists only in the pixels must be written out as text (STD-18). Accessories (hats, glasses, caps) go in the look/element, not here.
4. Explicit cues in the concept/lyrics. No cue ⇒ do not invent an origin; a broad cue ⇒ name a broad region (RS2-23, still contested — follow the cautious version).

No approved concept image yet ⇒ set `"status": "draft"` and revise against the image once it exists.

## Order
1. gender, origin, skin colour — only when a source above states it;
2. apparent age written like a casting note; build, posture;
3. face shape → eyes (shape, spacing, colour) → brows → nose → mouth: the features that pick this person out of a crowd;
4. one ordinary, human detail (freckles, a small mole, creases at the eyes when they smile, a nose a little off true, skin
   weathered by the sun) — it makes the face real, it is not a flaw (RS2-24);
5. hair: colour (dyed streaks included), length, texture, style, and anything braided or woven into it;
6. permanent marks the source states. Do not invent scars or tattoos;
7. makeup and piercings exactly as the source shows them (liner and eye colour, lipstick, studs or rings in the nose
   and ears) — or, when the source shows a bare face, say so.

On a sheet only the clothing is plain. Makeup and piercings, tattoos, dyed or braided hair are part of who the person
is: every clip takes the face from the sheet, and a scene line cannot add them back to a face drawn without them (a
made-up singer on a bare-faced sheet stays bare-faced in every clip). Jewellery, hats, bags and hair clips are
accessories: they go to wardrobe or element.

Stop there. Clothes, accessories, held objects, expression, acting: they belong to wardrobe, element, scene.
Do not write the medium, camera angle or setting.

## Write affirmatively, describe real features
- Avoid the default "AI face" the models fall back on (an oval face, slim shoulders, far-apart dark eyes, shiny
  straight hair). The way out is **to describe this person's real features**, not to write "not oval" (MS-08).
  Example: *a heavy-set man with wide shoulders … dense, springy curls, short over the ears and fuller on the crown.*
- Several people: each differs in age, build, face shape (RS2-21).
- Do not command or forbid a skin quality ("smooth", "no plastic skin", "pores"). To remove an unwanted trait, delete the words that cause it (AB-18, PD-61). Do not name the skin texture; state the apparent age (AB-22, AB-23 — direction under test).
- A client photo that is a glossy, plastic-looking AI image ⇒ the character comes out plastic too; warn up front, do not promise to fix it with text (AB-20).

## Locks
- `age`: an adult age band (`late 20s`, `mid 50s`). `hair`: exactly one hairstyle. The script prints the line `Locked identity: …`; the video skill reads these two locks too.
- `face_hidden: true` **only on the client's own words** keeping the face out of frame ("never show his face", only from behind) — copy those words into `face_hidden_source` (MA-16). The sheet **still draws the face** (identity canvas); clips take the build and hair from it.
- A group in one image: one entry, `members: N`.

## Who gets a sheet
- People with a real role; an animal with a role (the dog) is a character (LC-13).
- **A group with a role** (band, dance crew, a choir across scenes) = ONE group character, ONE sheet, `members: N`, a different face for each member; scenes call the group by name (DEC-05, MC-15). Describe each member as different in skin, face shape, eyes; the sheet has a face close-up panel for each member (RS2-27). Count the people on the sheet again (SP-17).
- A crowd with no role: not a character; describe it in text, and if the scene needs them they go in the location's `crowd` line (PD-11, MC-14).
- Every extra cast slot = one paid sheet (PD-11). The character count must hold across the whole chain: count who is in the concept image, who has a look, who has a scene (PD-12).
- A guideline, not a rule: faces hold best with ≤3 people with a sheet in one frame; with more, split into groups (MA-20, PD-32, MQ2-05).

## Animals
Order: species/breed, age, size and build → coat (colour, texture, where the colour changes) → head, muzzle, eyes, ears → one everyday detail (a grey muzzle) → permanent marks. Coat colour is the anchor: reject clips where it changes (LC-13).
