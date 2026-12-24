---
name: mv-design-sheets
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Makes the design sheets of an AI music video — wardrobe (outfits), location (places, 4 views: HERO + 3), props (an element for one object or a props board for many). Writes sheet_layout + description, assembles the prompt with all its fixed lines, prints `cremi image` commands under a credit cap, then puts each sheet beside the concept image for the user to approve. Includes the rules for drawing a crowd into a location sheet when the concept needs people, no mannequins, a motif object is an element, the look goes into the image. Runs after mv-character-sheet, before mv-storyboard. Use when the user says "wardrobe sheet", "location sheet", "prop sheet", "props board", "design sheets", "set design", "costume design", "outfit sheet", "motif prop".
---

# mv-design-sheets

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

Step 4 of the MV pipeline. One skill for three kinds of sheet, because the mechanism is the same: `sheet_layout` + `description` → assemble the prompt → `cremi image`. Only the text template differs:

| Kind | Read | Layout |
|---|---|---|
| wardrobe | `references/wardrobe.md` | picked by the script: worn (1 wearer) / garments only |
| location | `references/location.md` | written by you: HERO + 3 views |
| element, props board | `references/props.md` | element: fill in the 3-panel template; board: inserted by the script |

## Example

```text
Make the location sheet for the porch and the sheet for Mara's cardigan.
```

Writes both descriptions into `assets/assets.json`, builds `prompt.txt` for each, prints the total price, draws them
through the money gate, and shows each sheet beside the concept image for approval.

## Assumptions (defaults in force)
- D1: images through the cremi CLI (`gpt-image-2` 2K, 16:9).
- D2: no cap yet ⇒ ask for the cap **once** for the whole session (shared `project.json` with mv-character-sheet), keep the running total in `spend-log.jsonl`.
- D3: an earlier step or agent may already have registered assets; the skill reviews them (a motif is an element, an animal is a character, a place with people has a `crowd`).
- D4: follow the settled rules (MC-14, MS-09, MA-14, MC-23).
- The number of places and the props cap are rough guides; the story decides.

## In
`concept.md` (Look, Wardrobe, places, objects, Beat sheet) · the approved concept image · `assets/assets.json` with **approved** characters that have a sheet `url` (a worn wardrobe sheet needs that image).

## Out
- `assets/assets.json`: entries with `kind` = `wardrobe` · `element` · `props_board` · `location`, keyed by `@Name` (schema: `mv-character-sheet/references/assets-json.md`).
- `assets/<kind>/<key>/prompt.txt`, `sheet.png`, `compare.png`.
- `assets/sheet-commands.sh` · lines in `spend-log.jsonl`, `manifest.jsonl`.

## Steps

1. **Build the list** from concept.md.
   - **Look**: one complete outfit. Record `wears` (who wears it).
   - **Place**: one sheet per place; the areas of one place go together on one sheet.
   - **Object**: motifs and reused objects become elements. Minor objects go together on one props board.
   - Check where earlier steps often go wrong: a motif registered as wardrobe with no wearer; an animal not registered (LC-13).
2. **Write the description** (and `sheet_layout` for location, element) per the matching references file. In English.
   - The description has spatial words, kept apart from mood (PD-70).
   - Medium follows the concept (PD-08).
3. **People in a place**: the concept puts someone there (guests, a band, passers-by) ⇒ write `crowd` as a number + clothing (MC-14, MS-09).
   - Only the cast ⇒ leave it empty, end the description with a sentence saying nobody is there.
4. **Style**:
   - outfit/object sheets: `style.sheet`;
   - place sheets: `style.location` = the R1 T3 Capture line, camera-free version, without the DOF clause (`references/location.md` §5);
   - low-key lighting stated in numbers in the description (R1 T4).
5. **Assemble the prompts** ($0): `python3 -I .claude/skills/mv-character-sheet/scripts/build_sheet_prompt.py mv/<slug> --only <keys>`
   - The script is shared with mv-character-sheet. Dependency order: element/board → wardrobe → location.
   - Fix the warnings:
     - mannequin;
     - fabric in motion;
     - look with <2 words of its own;
     - "packed";
     - camera names;
     - empty place missing the "nobody" sentence;
     - @ tag with no image.
6. **Ask for the cap** if there is none. Price: from live `cremi tools` prices (the script prints the total; the repo keeps no price table).
   - Dropping sheets: drop minor objects first, motifs and main places last.
   - A look with no sheet still reaches the render through the scene text (wardrobe guide).
7. **Run** each line of `sheet-commands.sh` in order. A `task_id` ⇒ wait with `get_image_task_status`, do not rerun (`mv-character-sheet/references/prompt-and-run.md`).
   - The gate records the URL in `url` (`--asset` on each line; by hand only when it says it found none). Later sheets need the URL of earlier ones: her look needs the plaid-shirt sheet.
   - `sheet_tools.py log` for each image.
8. **Machine review** ($0, optional): `ai-multimodal` counts people, looks for invented text and mannequins on the sheet.
9. **Compose for review**: `python3 -I .claude/skills/mv-character-sheet/scripts/sheet_tools.py compare <concept image> <sheet.png> <dir>/compare.png`.
10. Once approved ⇒ `status: approved` (no redraw, PD-64). Hand `assets.json` to mv-storyboard.

## Review
- **Stop at step 6** (cap) and **step 9** (each sheet).
- Show the user: `compare.png`, `prompt.txt`, credits spent.
- **Wardrobe**: colours and the signature detail match the concept image, the right wearer, no mannequin. Reject if the outfit changes colour (C1 4.3 #3).
- **Location**:
  - the right orientation (which landmark is on which side in the reverse view);
  - the right time of day, exactly the one light source of the Look;
  - people present when the concept needs them, no lead character;
  - no invented text.
- **Props**: the motif has the right pattern and colour; plausible cm figures; no human hands; the board has every object.
- Not good enough ⇒ fix the text, redraw (suggested ≤2 rounds per sheet). Keep failed images with the reason.

## Getting the names right
| The user says | Term | Meaning |
|---|---|---|
| outfit sheet | wardrobe sheet (look) | one complete outfit, drawn on the wearer or as garments only |
| shared outfit | shared look (`wears` ≥2 / empty) | drawn as garments with no body |
| dummy | mannequin / dress form | a fake body that clips draw as a person; not used |
| set sheet | location sheet / spatial master | 4 views: HERO + diagonal + reverse + bird's-eye |
| main view | HERO view | wide eye-level view, ~60 % at the top |
| top-down view | bird's-eye | high, 60–75° downward, roof/ceiling still on |
| people in the place | `crowd` | a crowd drawn into the location sheet, stated as number + clothing |
| prop sheet | element / prop sheet | one handheld object, 3 panels, with cm figures |
| board of small props | props board | many minor objects on one sheet |
| motif object | signature device / motif | an object that changes state with the story; must be an element |
| the photo sentence | capture line (SHEET_CAPTURE) | the "real photograph…" sentence for the realistic style |
| drawing style | medium | photograph / watercolour / 3D… per the concept |

## Known gaps
- No way yet to keep the spatial relationships of a place (AB-17). No A/B yet on whether location sheets help clips (AB-16).
- The CLI has no sheet command; the script assembles the sheet prompt itself.
- The props board layout is not yet compared with one element sheet per object.

## Sources
The workflow's wardrobe, location and element rules; the recipe book (`knowledge/recipe-book.md`); research R1 T3, T4; C1 parts 3–5.
