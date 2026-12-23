# Image models — how to write prompts

Prices, models and flags: ask the CLI at run time — `cremi tools` (the `generate_image` description, Models block),
`cremi image --help`, `cremi models --type image` (CLI ≥0.8, when the server has an image list) and
https://cremi.ai/llms.txt. Do not copy price tables into the repo (the `@cremi_ai/cli` package and llms.txt are the only
source of truth for prices). The image CLI **has no `--quote`**: the script and the `cremi-spend.py` gate read live
prices through `scripts/_live_prices.py`.

| Model | Use for MVs (measured) |
|---|---|
| `gpt-image-2` | default. 2K/4K return a `task_id`; do not call again (you pay twice) |
| `nano-banana-pro` | partial edits, text; keeps faces for up to 5 people |
| `nano-banana-2` | waxy skin, fewer pixels on faces (AB-19) |
| `gpt-image-2.6-sunburst` · `-flare` | not A/B-tested for MVs here. Cremi Studio made `-flare` its default image model on 2026-12-20 (it replaces `gpt-image-2`, which OpenAI is retiring); `--quality` × `--resolution` set the price |
| `nano-banana-3` · `seedream-5.5` | open to customers since 2026-12-23, not A/B-tested for MVs. `seedream-5.5` takes a prompt up to 5,000 characters (older Seedream: 2,400) |
| `imagen-4-*`, `flux-*`, `openai` | not used for MVs |

Credits to $: ~$0.0125–0.016 / credit (customer top-up price, November 2026).

## gpt-image-2

1. Lead with what the image is for and who or what is in it; layout and placement come next. Ratio and size go in the flags (`--aspect-ratio`, `--resolution`), never in the text.
2. Visible detail: materials, light, colour, medium. Wide, low-light, rain, neon scenes: give scale, atmosphere, colour; no mood words.
3. People: frame size, relative proportions, gaze direction, contact with objects. Only ask to see the feet when approving a full-body view.
4. Text: quote it exactly, give position, typeface, count; spell unusual names out letter by letter.
5. Refs: give each image one role (subject, style, clothes, background) through `@Name`, and say how they combine.
6. Edits: "change only X", list what stays the same, state the exclusions.
- Characters drift easily between images: repeat the identifying details in every scene; "do not redesign the character".
- Chained edits: the previous image as input, one change, restate what stays the same.

## nano-banana-pro

- Storytelling prose, not keyword lists; say what each detail contributes.
- Say what is there instead of what is not: rather than "no people", "a quiet square, its benches empty, nobody
  in sight".
- Edits that keep the rest: name the one thing that changes and what it becomes, then say that all else stays
  as it is.
- Complex poses: add a pose image as a ref. Drifting features: rewrite the full description from scratch.

## Commands

```bash
cremi upload frames/S02.png --json                                  # local image → public URL
python3 -I ../../.claude/skills/mv-make/scripts/cremi-spend.py . --id S02 -- cremi image "$(cat prompts/image/S02.txt)" --model gpt-image-2 --resolution 2K --aspect-ratio 16:9 \
  --reference https://…/walt-sheet.png https://…/kitchen-sheet.png -o frames/S02.png
python3 -I ../../.claude/skills/mv-make/scripts/cremi-spend.py . --id S02-v2 -- cremi image "Change only the cup: …" --model nano-banana-pro --resolution 2K \
  --reference https://…/S02.png -o frames/S02-v2.png
```
Run from `mv/<slug>/`; the `cremi-spend.py` gate stops when there is no cap. Put the prompt BEFORE multi-value flags (`--reference …`). `--reference` takes URLs only.
