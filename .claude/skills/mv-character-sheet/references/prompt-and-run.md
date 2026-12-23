# Assembling the prompt and running cremi

## Why you assemble it yourself
`cremi image` sends exactly the text you write: nothing adds Style, References, locks, the capture line or Avoid for you. `build_sheet_prompt.py` assembles them in this order:

```
Style: <style>.
References: @Image1 is <role of image 1>; @Image2 is <role of image 2>.
<sheet_layout>                      the layout for the kind (person, animal, group) from the script
<Name>: <description>
Locked identity: apparent age <age>; hair <hair>.
<capture line>                      realistic: the photographic capture line; drawn styles: medium_line (PD-08)
Avoid: <a short list: text, other people, props, anything the description does not ask for>
```

- `@Name` → `@ImageN` in `--reference` order. Each image has its own role.
- The concept-image role for a character sheet is a **new** sentence: draw exactly the person in the concept image, without taking its frames, clothes or other people (RS2-25): a face redrawn from text drifts away from the concept image.
- Style for character sheets: a realistic style line **without** "fine skin texture" (AB-23) and "avoid … plastic skin" (AB-18, PD-61). The capture line already says skin looks the way a camera records it, as an affirmative sentence.
- The Avoid line is a short list of things. Do not add prohibitions about quality; adding words with the same meaning does not change the pixels (PD-61).

## Model
- Default `gpt-image-2` 2K, 16:9. Live price: `cremi tools` (the script prints the total) — never copied into the repo.
- Alternative: `nano-banana-pro` 2K (≤5 characters kept consistent). **Do not** use `nano-banana-2` for faces: waxy skin, few face pixels (AB-19).
- There is no fidelity parameter to tune; gpt-image-2 rejects `input_fidelity` (PD-67). A wrong face is handled through the number of subjects in one image.

## Commands (all flags: `cremi image --help`, https://cremi.ai/llms.txt)
```sh
cd mv/<slug>
cremi --json upload input/walt.jpg                       # client photo → URL (accepted formats: cremi upload --help)
python3 -I ../../.claude/skills/mv-character-sheet/scripts/build_sheet_prompt.py .
python3 -I ../../.claude/skills/mv-make/scripts/cremi-spend.py . --id sheet:walt -- \
  cremi --json image "$(cat assets/characters/walt/prompt.txt)" --model gpt-image-2 --resolution 2K \
  --aspect-ratio 16:9 --reference "<client photo url>" "<concept image url>" -o assets/characters/walt/sheet.png
```
- `cremi image` **has no `--quote`**: the price is read live from `cremi tools` (the script and the gate print the total). Ask for the cap once (D2); the `cremi-spend.py` gate adds to `spend-log.jsonl` and stops when there is no cap.
- gpt-image-2 2K may return a `task_id` instead of an image: the image is being drawn and **has already been charged**. Do not rerun `cremi image` (charged a second time). Check the status every 10–20 s:
  `cremi --json run get_image_task_status task_id=<id> -o assets/characters/walt/sheet.png` (how to check status: `cremi tools`, the get_image_task_status description).
- Only an explicit "Error" means it was not drawn; on error the credits are refunded automatically.
- After each image: `python3 -I ../../.claude/skills/mv-character-sheet/scripts/sheet_tools.py log . --id sheet:walt --credit 0 --model gpt-image-2 --url <url> --file assets/characters/walt/sheet.png` (`--credit 0`: the gate already recorded the money, this line only writes the manifest). The gate's `--asset` already wrote `url`, `file` and `status: rendered` into assets.json; record `face_url` yourself if you upload the cropped panel.

## Cropping panels for lanes that do not accept multi-panel sheets
`python3 -I ../../.claude/skills/mv-character-sheet/scripts/sheet_tools.py crop assets/characters/walt/sheet.png assets/characters/walt/`
- `face.png`: the front-facing face close-up panel. Face ≥1/3 of the frame, grey backdrop, soft light (R4 Q2, NG4-14). Cropping down to the face close-up is the only lever still worth trying to raise likeness (MQ2-02).
- `body.png`: the front-facing full-length pose.
- H3 Budget, given the whole sheet, prints the whole sheet into the clip ⇒ send the primary panel, not the full image (RS2-04).
- Check by eye after cropping; the model does not place panels exactly (gpt-image-2 notes) ⇒ adjust with `--face x,y,w,h`.

## Alternative path (not measured, NG4-14)
Two separate images instead of one multi-panel sheet: one face image (face ≥1/3 of the frame, plain grey backdrop, soft light, neutral expression, one person) + one full-length image. Costs 2 runs (28 cr). BytePlus recommends this for Seedance (MQ2-01), but there is no evidence that multi-panel sheets cause errors in production (MQ2-02). The default is still the product-style sheet + cropped panels.

## Handing off to later steps
- `mv-video-prompt` attaches the sheet with a role ("the character sheet for Walt: who they are and their face, …"). A `face_hidden` person: "for build and hair … seen from behind". The identity lock is the video step's job.
- The sheet itself is already a multi-panel image (a 2×2 grid in the left half). The anti-grid-leak sentence must switch on whenever the ref set contains a multi-panel image, not only when there is a grid composite (MQ2-21).
- Faces in wide shots fail because of too few pixels, not because the sheet lacks an angle: a scene that needs the person recognisable needs a face ≥2.5 % of the frame (NG4-13, R4 Q5).
- Fixing a sheet after clips are rendered ⇒ old clips do not update themselves; re-render that scene (MQ1-28).
