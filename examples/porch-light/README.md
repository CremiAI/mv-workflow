# porch-light — sample project

The full walkthrough is in [`../README.md`](../README.md). In short, from the repo root:

1. `mkdir -p mv && cp -R examples/porch-light mv/porch-light` (a fresh clone has no `mv/`).
2. Free: check the storyboard, build the image prompts, build Mara's sheet prompt.
3. Mara has no character sheet yet, so the scene-image commands are held: without the sheet the face is invented.
   Making the sheet is the first paid step (~29 credits) and needs a credit cap for the project.
4. The board's video model, MiniMax H3, needs that sheet as its image. Before it exists, quote text-only prompts with
   `--model seedance-2.5` (free with `--quote`); after it exists, quote H3 (~44 credits per 8 s clip).
