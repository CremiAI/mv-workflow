---
name: mv-image-prompt
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Writes and assembles the image prompts for each scene of an AI music video — scene images (look reference), first / last frames for i2v, pose keyframes — so the look and identity are in the IMAGE before any clip is rendered, then prints the `cremi image` commands with an estimated price. Use when the user says "scene image prompt", "first frame", "start frame", "last frame", "seed image", "pose keyframe", "storyboard frame", "draw the frame for this scene". Runs after mv-storyboard (reads storyboard.json + assets/assets.json), before mv-video-prompt.
---

# mv-image-prompt — scene image, first frame and pose keyframe prompts

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

**The clip follows the image, not the words.** Look, light and identity must already be in the image before the clip is rendered; adding colour/light words to the clip prompt only makes the clip 2–2.5% darker (NG1-03, STD-35, MQ1-03, AB-27). On a still image the words do work: stating low-key in numbers makes the dark areas ×1.5–2.4 (NG1-04). That is why the look is written at this step.

## Example

```text
Make the first frame for scene S01.
```

On the bundled example (copy `examples/porch-light` to
`mv/porch-light` first), 0 credits:

```bash
python3 -I .claude/skills/mv-image-prompt/scripts/build-image-prompts.py mv/porch-light/storyboard.json --scene S01
```

Writes `prompts/image/S01.txt` and reports the scene as HELD: Mara has no character sheet yet, and without one the
model would invent her face.

## In / out (`mv/<slug>/`)

| File | Role |
|---|---|
| `storyboard.json` | scenes, `State:`, refs, `style`, `look` (format: `mv-storyboard/references/storyboard-json.md`) |
| `assets/assets.json` | urls of the approved sheets |
| `concept.md` `## Look` | light source per location, palette, light–dark rhythm |
| **writes** `storyboard.json` → `scenes[].image` | `{mode, model, prompt, prompt_file, file, url}` |
| **writes** `prompts/image/S01.txt` | the assembled prompt (sent verbatim) |
| **writes** `prompts/image/jobs.jsonl` | one `cremi image` command + estimated price per line |
| `frames/S01.png` | the returned image (paid step, only after you approve the cap) |

## Choosing the image type by lane

| `image.mode` | Use when | How the video model takes it |
|---|---|---|
| `scene_ref` | default: one look image for the scene | Seedance 2.0 r2v, H3, 2.5: a **reference**, not a first frame (MQ2-28) |
| `first_frame` / `last_frame` | the clip must open / end exactly on the image; continuous camera move | Seedance 2.0 i2v (`--image`, `--end-image`); **excludes reference images** on 2.0 (the Cremi product drops them when a first frame is set) |
| `pose_key` | moves the model rarely sees (flips, kicking a bow, fast choreography) | draw the pose, then i2v; words cannot pull it out (NG4-15) |
| `none` | the scene uses only the sheets (Blueprint) | — |

Do not promise "the clip opens exactly like the approved image" when the image is only a reference (MQ2-28). H3 and Seedance 2.5 treat `image_url` as a reference (`cremi run list_video_models`). H3 through the CLI has no true first frame: for a seamless chain use `seedance-2.0 --image` or Kling (NG2-10).

## Process

1. Read the scene: `description`, the previous scene's `State:` (the state at 0 s) and this scene's (at the end), refs, `continues_from`.
2. Pick the `mode` from the table above. Scene with `continues_from.mode = i2v`: do not draw a new image, use the frame at the cut point of the previous clip (mv-render-cremi grabs it).
3. Write the prompt body following [writing-image-prompts.md](references/writing-image-prompts.md) into `scenes[].image.prompt`. Refer to every asset by `@Name`, exactly as named in assets.json.
4. Assemble and print the commands ($0):
   ```bash
   python3 -I .claude/skills/mv-image-prompt/scripts/build-image-prompts.py mv/<slug>/storyboard.json --scene S01 --model gpt-image-2 --resolution 2K
   ```
   The script adds `Style:` + the look line + `References:` + an `Identity lock` line (each character's `age` and `hair` from assets.json) + the body + `Avoid:`, turns each `@Name` into an image number in send order, reports unregistered names, writes `prompts/image/S01.txt` and one `jobs.jsonl` line. `--all` for every scene that has an `image.prompt`.
   **A character with no sheet `url` holds the scene**: the prompt is written, but no paid command is printed, and the script prints the sheet command and its price instead. Without the sheet the model invents the face — on 2026-12-22 a woman locked as "about 65, short grey hair" came out about 35 with dark hair in a bun, and each scene would invent another face. Tell the user this before any spend: make the sheet first (mv-character-sheet), then run the script again. `--allow-no-sheet` prints the command anyway — only when the user accepts an invented face (a mood test, a faceless figure).
5. **Money:** the CLI has no `--quote` for images. The script estimates from the live prices in `cremi tools` (0 credits). You are asked for the credit cap **once** for the whole session, before the first command; the running total is compared against the cap. The printed commands go through the money gate `mv-make/scripts/cremi-spend.py` (run from `mv/<slug>/`): no `credit_cap` yet ⇒ exit 3, over the cap ⇒ exit 4, nothing spent. **Never type a bare `cremi image`** — the repo's hook blocks it.
6. Once the images are back: inspect them (with an image-understanding tool or by eye) — the face matches the sheet, the jacket/dog has the right colour, the right number of people, no stray text. If it passes, `cremi upload frames/S01.png --json` and write the `url` into `image.url`.

## Image models (how to write: [image-models.md](references/image-models.md); live prices: `cremi tools`, not copied into the repo)

| Model | Use for |
|---|---|
| `gpt-image-2` | default: scene images, first frames |
| `nano-banana-pro` | partial edits: "change only …" |
| `nano-banana-2` | cheap at 1K; waxy skin, fewer pixels on faces than gpt-image-2 — do not use it to "fix plastic skin" (AB-19) |
| `gpt-image-2.6-sunburst` · `-flare` | not A/B-tested for MVs yet — not a default |

MV #1: 34 frames ≈ 480 cr at 2026-11-25 prices (live prices: `cremi tools`). The image service can switch models on its own when a provider runs out of quota, without saying so (AB-21): an image A/B test must check the logs.

## Look into the image

- The look line (the line after `Style:`) follows R1 T3 / Workflow v1 §03: "Film-like image: fine organic grain, soft highlight roll-off, rich blacks that keep a little detail, shallow depth of field with the background in soft blur, gentle halation around practical lights." Use it instead of a plain "natural color reproduction" line (NG1-02).
- No camera, lens or film-stock names (35 mm, Kodak, Sony…): the model may draw them as objects (NG4-12, RS1-20). Lens mm only for photographic styles; painted/CG styles only state the framing (MS-06).
- State low-key in numbers (NG1-04): "Low-key lighting: the [lamp] is the only source and there is no fill, so the shadow side of the face falls off toward black (about 8:1 key to fill); the background sits two to three stops darker than the face."
- Do not make a fill that keeps the shadows readable the default ("soft cool room fill retains shadow-side detail" is an old example that caused flat light) (NG1-12).
- Light–dark rhythm by section: dark verse (Y ~45), open chorus (Y ~65) (NG1-13). MV #1: **one** real light source per scene (kitchen lamp, porch light, window), desaturated golden flashbacks, an ending on a red dawn (C1 part 3).
- For a blazing frame, write the light source / blazing object into the image; do not push saturation in post (NG1-16). Grain and halation are done in post; do not promise them in words (NG1-05).
- Sheets and scene images are drawn in the concept's MEDIUM (e.g. watercolour), not in the style group picked in the brief (PD-08).

## Positive sentences, not bans (NG4-11, PD-41, AB-18)

- "no twins" → "one man"; "no extra fingers" → "each hand has five fingers". Negation only for text/subtitles and sound.
- To remove a bad trait: delete the words that command it ("editorial-retouch", "smooth, uniform complexion"), do not add a ban (AB-18). Plastic skin: change the model, do not add words (PD-61).
- No "4K/8K/HD", no "masterpiece, cinematic, 8K" (R4 Q6).

## Naming things right

| Term | Meaning |
|---|---|
| scene image / reference preview | the scene's look image, sent with the clip as a reference |
| first frame / i2v | the clip opens exactly on that image (Seedance 2.0, Kling) |
| last frame / `end_image` | pins the ending frame: seedance-2.0, kling-2.5-turbo-pro, kling-3.0-standard |
| pose keyframe | draw a hard pose, then i2v (NG4-15) |
| Capture line | the film-like image line after the Style line (R1 T3) |
| edit / "change only" | the old image as input, state exactly one change, list what stays the same |
| grid / contact sheet | many panels of one scene; a panel = the most telling moment of a shot (STD-06); clips leak the grid ~2% (MQ2-03) |

## Review gate

Stop before the first paid command: show you the `jobs.jsonl` table (scene · model · resolution · ref count · estimated credits · running total) and ask for the cap. Once the images are back: show you the image grid by chapter, placed **next to the concept image and the sheets** (RS2-29: scoring without the source alongside is too easy). You reject images with the wrong face, the wrong jacket/dog colour, the wrong number of people, the wrong light source. Clips are only rendered from approved images.

## Working assumptions

- No credit cap yet: the skill asks once and estimates from the price table, because the image CLI has no `--quote`.
- Follow the settled rules (MS-06, MS-16, MA-20), not the code currently running.
- "≤3 people with a sheet per frame" is a shooting tip based on ref slots, not a ban; intended copies use the `double` field (MA-20, DEC-04).

## Still missing

- The CLI does not quote image prices; a few tool descriptions show a suspicious "1 credit" (imagen-4-*, gpt-image-2.6-*).
- The CLI does not have `seedream-5-lite` or `gpt-image-2-5`, which Cremi Studio uses.
- `cremi image --reference` takes URLs only: local images must be `cremi upload`ed first.
- No measurement yet of how well gpt-image-2 keeps faces/composition across genres (AB-46).
