# Seedance 2.5 (`seedance-2.5`, `-flash`) — Ultra lane

Sources: the vendor's Seedance 2.5 notes, the recipe book (MQ2-05, MQ2-06, MQ2-07, NG4-16, MS-10). **Nobody has measured whether 2.5 beats 2.0** (MQ2-07): use it only when the user chooses it; the designed test: 7 clips of 2.5 at 480p×4 s (~756 cr per MQ2-07) paired with existing 2.0 clips.

## Shot-mark syntax

Same as Seedance 2.0: `Format:` + `0-1.672s:` (the 2.5 guide uses the shared video format). No seconds marks other than real cuts, no "Downbeats at" (MS-10). Each shot is one leg with **one** state change and ends on a clear state (position, who holds the object, visible state). A span longer than the action: stretch the reaction, the pause, the transition — do not repeat the movement.

## Text budget

Cap not measured. The script uses 10,810 like 2.0, suggested range 400–800 words. No "quality pack": the model rejects "4K", "stability", generic negative constraints, and every parameter (ratio, duration, resolution) in the text.

## Reference images and audio

- `image_url` is a reference (not a first frame) per `list_video_models`; CLI: the first image to `--image`, the rest to `--ref-image` (≤9). Vendor docs: 30 images / 10 videos / 10 audio, but the FAQ advises 1–5 images; 6–8 images can get unstable (MQ2-05, MQ2-06).
- **One role per asset**, written in `cast_and_set`, with what not to take: "@Walt for his face and beard, not the sheet background or its plain clothing. @Kitchen for the sink, stove and screen door layout, not any people in it." One sheet does not define two people; state the number of people.
- Position by fixed objects (door, sink), not only left/right of frame.
- Clips 4–30 s per the vendor; the CLI blocks > 15 s (NG4-16).

## Lines that must be there

- `keep` (last line of the scene narration): "Keep @Walt's identity and beard, @Walt work clothes, the single-person count, the kitchen layout and the bulb's direction stable."
- The script adds a continuity line (the written scene, full frame, between the planned cuts; cast, costumes, set and lighting unchanged) in place of `Avoid:`, and for non-singing scenes a closed-mouth line.
- Emotion: cause before reaction, a few signs from the eyes, brows, mouth, breath, gaze direction, hands, posture; do not pile up micro-expressions.

## Lines not to write

- "4K", "stability", "high quality", generic prohibitions.
- Specialist equipment names ("steadicam"): describe the visible result ("the camera follows her").
- "Use @Image N as the first frame." — 2.5 has no first frame through the CLI.

## Price

Live price: `cremi models --type video` / `--quote` — not copied into the repo. No dry-run quote for 2.5 yet.
