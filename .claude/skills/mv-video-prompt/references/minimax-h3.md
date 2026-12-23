# MiniMax H3 (`minimax-h3`, `minimax-h3-max`) — Budget lane

Sources: the workflow's own A/B tests and the recipe book; the Ref2VA section names are MiniMax's. Every clip goes
through the cremi CLI.

## Shot-mark syntax (NG4-03; Process v1 §04)

```text
[Shot 1] <Cast and set> <First frame> <shot 1 text>
[Shot 2] At 00:03.344, the shot cuts to a close-up of <Subject 1> in profile, …
```
- Shot 1 has **no** time. Later shots: `At MM:SS.mmm,` counted from the start of the clip.
- Using the Seedance syntax by mistake (`0-3.3s:` / "Scene 1 (0–1 s)") on H3 shifts cuts by 0.30–1.01 s; the right syntax is off by 0.03 s. H3 lands its cuts on the planned second more often than Seedance (STD-46) → a scene that needs exact cuts inside the clip runs on H3.
- The script turns `shots[i]` into these marks; the writer writes no times.

## Ref2VA format (assembled by the script)

`subject_definitions` → `summary` → `retention_analysis` → `detailed_description` → `overall_soundscape`.
- `<Subject N>` is reused content (person, place, object, outfit), defined from `<Picture N>` (the Nth image sent). A label keeps the same meaning in every section.
- `summary` opens with the task prefix `[reference generation]`; with song audio: `[reference generation + audio reuse]`.
- `retention_analysis`: people/places `fully_preserved`; outfits `attribute_transfer` (cut, fabric, colour pass to the wearer, no mannequin); song audio `fully_copy`.
- `detailed_description`: an opening style sentence (one sentence, before `[Shot 1]`), then the shots; Physics, Light last.
- Singing: verbatim lyrics in `<d>…</d>`, the singer carries `(S1)` (see lipsync.md).
- The Ref2VA format is used only when EVERY image is a design sheet. A scene with a scene image (`scene_ref`) ⇒ the
  script assembles the generic format: `Style` · `References:` (Image 1 = the scene's look reference) · `Song
  reference:` · `Format` · a line saying Image 1 sets the look but is not the opening frame · shots `0-6.664s:` · the
  sung lyrics on one line · `Avoid:` — the scene image comes first, no `<d>`, no downbeats.

## Text budget (SP-13, SP-29, STD-45, NG4-08, MS-01)

- **Hard cap of 7,000 characters for the whole prompt sent.** The script blocks at 6,850 (150 spare). Text over the cap is lost from the end, so the last shot loses its action. We never truncate silently: write tight from the start.
- The fixed lines take a large share of the prompt; every fixed line added is a line of script cut (NG4-08). To add a line, remove a static one (repeated light/physics).
- Suggested scene-text range 280–500 words, labelled lines included (it was 250–550 here): an ESTIMATE, not replayed; warning only. Scenes with many people or many shots aim for the bottom of the range, because the script adds text of its own for each person and each shot. A short prompt does not lose for being short (NG4-09, NG4-02). Dry run 2026-11-25: 3 scenes, 2,661–3,573 characters.
- Lip-sync scenes hit the cap sooner because the singing block + lyrics are never cut: keep the singing part tight, check that `State:` and the action are still there (RS1-15).

## Reference images and audio

- `image_url` is **required** and is a **reference, not a first frame** (`list_video_models`). CLI: the first image goes to `--image`, the rest to `--ref-image`. H3 takes ≤5 images through the CLI (SP-29); H3-max ≤2.
- No real first frame through the CLI. For a continuous camera move, chain with `seedance-2.0 --image` or Kling; the MiniMax API returns 422 when first_frame is sent with reference images (NG2-10).
- The H3 Budget lane crops multi-panel sheets down to the main panel (NG4-14): prefer a separate face image + a separate full-body image.
- The input image decides the aspect ratio: H3 i2v ignores the ratio parameter and follows the input image (SP-37) → a vertical image for a 9:16 version.
- Audio (`--audio`, 2–15 s): singing scenes only. With reference audio/video, H3 runs through MiniMax's own API and costs more: always `--quote`.
- Crowds: the word "packed" often comes out empty because the model redraws the place as clean as the location sheet; the crowd must already be in the image (SP-11).

## Lines that must be there (assembled by the script)

- Each `<Subject N>` definition + a line saying the pictures are design references that never appear in the video.
- A short identity lock + "<Subject 1> appears as exactly one person in every frame." (off when `double`).
- Summary: Format (shot count, cut times, "Downbeats at …" — the H3 path keeps it until measured separately, MS-10; `--no-downbeats` to save text) + a closed-mouth line (non-singing scenes of No Lip-Sync) + a line keeping subtitles, watermarks, on-screen text and mannequins out.
- End of the description: a natural-weight motion line.

## Lines not to write

- "amplitude" in the camera line: write the kind of move, the speed, the frame it stops on (MS-14; written distances are not kept).
- Prohibitions about the picture ("no twins"): write what must be there (NG4-11).
- Repeated static lines (light, physics said twice): they eat the cap.
- Seedance marks `0-3.3s:` (NG4-03).
- Hoping a new seed gives a new option: long narration locks the composition across seeds; change the scene narration (NG4-07).

## Price

Live price: `cremi models --type video` / `--quote` — not copied into the repo. Dry-run quote 2026-11-25
(`minimax-h3` 720p): 5 s = 28, 7 s = 39, 9 s = 50 cr. Clips under 4 s are still billed as 4 s (SP-29). MV #1's 228 s of
clips ≈ 1,250 cr through the CLI.
