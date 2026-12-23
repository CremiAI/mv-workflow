---
name: mv-character-sheet
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Builds the cast of an AI music video and locks each identity — writes the description in a fixed order, locks age/hair/face_hidden, assembles the model-sheet prompt (2×2 head close-ups + 2 full-length poses, grey clothes), prints `cremi image` commands under a credit cap, crops face/body for lanes that do not accept multi-panel sheets, then puts each sheet beside the concept image for the user to approve. Covers people, animals with a role, and groups with a role (one group character, one sheet). Runs after mv-concept, before mv-design-sheets. Use when the user says "character sheet", "model sheet", "identity lock", "character reference", "make the cast", "lock the face", "build the characters", "keep the same person".
---

# mv-character-sheet

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

Step 3 of the MV pipeline. Produces one approved character sheet for each person or animal with a role, plus the text every later step uses to call the right person.

## Example

```text
Make the character sheet for Mara.
```

The free part, on the bundled example (copy `examples/porch-light` to
`mv/porch-light` first):

```bash
python3 -I .claude/skills/mv-character-sheet/scripts/build_sheet_prompt.py mv/porch-light --only Mara
```

Writes `assets/characters/mara/prompt.txt` and `assets/sheet-commands.sh`, and prints the price (~29 credits). Nothing
is drawn until the user has approved a cap.

## Assumptions (defaults in force)
- D1: images through the cremi CLI (`gpt-image-2`).
- D2: no credit cap yet ⇒ **ask for the cap once** before the first paid command, record it in `project.json` `{"credit_cap": N}`, keep the running total in `spend-log.jsonl`.
- D3: an earlier step or agent may already have drafted the descriptions; this skill reviews and fixes them per `references/description-rules.md`. No draft ⇒ write them yourself.
- D4: write by the SETTLED rules (resolved-conflicts table MS-08, MC-15, MA-16, MA-20).
- Numbers in the rules (≤3 people with a sheet in one frame, the character cap…) are rough guides; the story decides.

## In
`mv/<slug>/concept.md` (cast list, Look, Wardrobe) · the concept image the user approved (`concept/…png`) · client photos (if any) · `assets/assets.json` if it exists.

## Out
- `assets/assets.json`: one `kind: character` entry per character, keyed by `@Name` (schema in `references/assets-json.md`).
- `assets/characters/<key>/`: `prompt.txt`, `sheet.png`, `face.png`, `body.png`, `compare.png`.
- `assets/sheet-commands.sh`: the printed commands, not run yet.
- A line in `spend-log.jsonl` + `manifest.jsonl` for each image drawn.

## Steps

1. **Build the cast list** from concept.md (`references/description-rules.md` §Who gets a sheet).
   - People with a role, animals with a role (LC-13), a group with a role = ONE group character `members: N` (DEC-05, MC-15).
   - A crowd with no role: no sheet (PD-11). It goes in the location's `crowd` line (MC-14) in mv-design-sheets.
   - Count: who is in the concept image, who has a look, who has a scene. Something missing ⇒ fix the concept first (PD-12).
2. **Client photos** (if any): `cremi --json upload <file>` → URL, record it in `refs` with role `photo`. Check: exactly one person, or `members` if it is a group (MQ1-20, PD-38). A glossy, plastic-looking AI photo ⇒ warn up front that the character will look plastic too (AB-20). Do not upload a file you have no permission to use.
3. **Write the `description`** in English per `references/description-rules.md`.
   - Look at the approved concept image first; the image beats the text (RS2-22). Origin/ethnicity only from the brief or the image (RS2-23).
   - Real, specific features, one everyday detail; no stock face (product character guide). No clothes, no hats, nothing held.
4. **Set the locks**: `age`, `hair`; `face_hidden` only on the client's own words, copy those words into `face_hidden_source` (MA-16).
5. **Assemble the prompt** ($0): `python3 -I .claude/skills/mv-character-sheet/scripts/build_sheet_prompt.py mv/<slug> --only <key,…>`
   - Writes `prompt.txt`, prints the commands into `sheet-commands.sh`, prints prices and warnings (stock face, clothing leaking in, skin-texture commands, @ tags with no image).
   - Fix every warning, or note why you keep it.
   - Read `prompt.txt` once. This is exactly what the model receives.
6. **Ask for the cap** if there is none (D2). Price: the script prints the total from live `cremi tools` prices (the repo keeps no price table). `cremi image` has no `--quote`.
7. **Run** each line of `sheet-commands.sh` (each line goes through the money gate `mv-make/scripts/cremi-spend.py`: no cap ⇒ stop, exit 3).
   - A `task_id` comes back ⇒ wait with `cremi --json run get_image_task_status task_id=<id> -o …`.
   - **Do not rerun** `cremi image` for the same image: the second run is charged too (`references/prompt-and-run.md`).
   - The gate writes the sheet's `url`, `file` and `status: rendered` into assets.json itself (`--asset` on each line); when it says it could not (no URL in the output, e.g. a `task_id` came back), record them by hand. Log it: `sheet_tools.py log`.
8. **Crop the panels**: `python3 -I .claude/skills/mv-character-sheet/scripts/sheet_tools.py crop <sheet.png> <dir>`, then check them by eye (RS2-04, MQ2-02).
9. **Compose for review**: `python3 -I .claude/skills/mv-character-sheet/scripts/sheet_tools.py compare <concept image> <sheet.png> <dir>/compare.png`. Show it to the user for approval (section below).
10. Once approved: `status: approved`. From then on the script prints no redraw command (PD-64). Next, run mv-design-sheets (wardrobe needs the wearer's sheet `url`).

## Review
- **Stop at step 6** (money cap) and **step 9** (the face).
- Show the user: `compare.png` (the sheet beside the concept image), `prompt.txt`, credits spent. Scoring without the concept image beside it is too lenient (RS2-29).
- The user checks:
  - the same person as on the concept card: age, hair, facial hair, build;
  - not a stock face; an expression with life in it, not blank (RS2-24);
  - the right head count (groups);
  - no coloured clothes, no accessories; makeup, piercings and dyed or braided hair the description names are kept;
  - animals: the right coat colour.
- Anchors: a channel only needs "recognisable at once" through 2–3 anchors (LC-11). Do not reject over small details. Do not hang identity on a single mole (PD-64).
- Not good enough ⇒ fix the description or the ref, redraw. Suggested 1–3 rounds per character. Keep every rejected image with the reason (RS2-29).
- `face_hidden`: the user confirms the original words before it is locked.
- There is no standard face-likeness metric (PD-29). Do not use a cosine threshold as a blocking gate (MQ1-19). Face-embedding scores (YuNet+SFace) are for browsing a batch only.

## Getting the names right
| The user says | Term | Meaning |
|---|---|---|
| the character page | model sheet / character sheet | 2×2 head close-ups + 2 full-length poses, grey clothes, grey backdrop |
| the face-lock image sent with a clip | plate / identity reference | the sheet (or a cropped panel) attached to a clip to keep the face |
| identity frame | identity canvas | the sheet in grey clothes, so one face serves every outfit |
| the keep-the-same-person line | identity lock | the age/hair lock line on the sheet; the long lock clause belongs to the video step |
| hidden face | `face_hidden` | shown only from behind/in silhouette; the sheet still draws the face |
| one sheet for a group | group character (`members: N`) | a band/dance crew with a role, one sheet |
| generic face | stock face | the "average" face the model fills in when the text is thin |
| main panel | primary panel | the panel cropped out for lanes that do not accept multi-panel sheets |
| the name used in a prompt | `@Name` → `@ImageN` | handle, replaced by the image number in send order |

## Known gaps
- The CLI has no sheet command; the script assembles the whole sheet prompt itself (re-check the assembled order and wording after a model change).
- The animal and group layouts are new and not yet tried on a model.
- Faces ageing in close-ups is not measured yet (AB-22..24). No fix yet for glossy, plastic-looking client photos (AB-20).
- `cremi image` has no quote; the script reads live prices from `cremi tools` at run time (the repo keeps no price table).

## Sources
The workflow's character rules and image-model notes; the recipe book (`knowledge/recipe-book.md`); research R4 Q2, Q5.
