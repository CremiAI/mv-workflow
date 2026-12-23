# `storyboard.json` and `assets/assets.json` format

One `storyboard.json` per project. Three skills write into it, each its own part:

| Part | Written by |
|---|---|
| file header, every scene field except `image`, `video` | mv-storyboard |
| `scenes[].image` | mv-image-prompt |
| `scenes[].video` | mv-video-prompt |

Scripts read plain JSON (no comments). Scene times: absolute milliseconds in the song. Shot times: seconds from the start of the scene.

## File header

```json
{
  "slug": "back-porch-receipt",
  "mv_type": "no_lipsync",
  "template": "A",
  "video_model": "minimax-h3",
  "aspect_ratio": "16:9",
  "song": "song.json",
  "style": "Cinematic live-action film, natural skin texture, quiet rural Southern American setting",
  "look": "Film-like image: fine organic grain, soft highlight roll-off, rich blacks that keep a little detail, shallow depth of field with the background in soft blur, gentle halation around practical lights.",
  "scenes": []
}
```

- `mv_type`: `no_lipsync` | `lipsync` | `live` | `lyric_loop`. `no_lipsync` forbids `lipsync` scenes.
- `template`: `A` (cinematic multi-scene MV) or `B` (single-shot lyric video), per Workflow v1 §02.
- `video_model`: the board's default lane; mv-video-prompt can assemble for another model.
- `style`: one style sentence for every image and clip (the `Style:` line). `look`: the Capture line for images (R1 T3, NG4-12) — no camera, lens or film-stock names.

## One scene

```json
{
  "id": "S02",
  "chapter": 1,
  "section": "intro",
  "title": "The cup he does not lift",
  "audio_start_ms": 5132,
  "audio_end_ms": 10124,
  "performance": "visual",
  "characters": ["Walt"],
  "wardrobe": ["Walt work clothes"],
  "locations": ["Kitchen"],
  "elements": ["Chipped cup"],
  "description": "Walt comes in from the dark hall ...\nAction: Walt stops at the sink and looks down at her cup.\nState: Walt at the sink, ...; the cup upright, untouched; stove bulb only; before dawn.",
  "mission": {"beat": "chapter 1", "role": "setup", "agent": "Walt", "before": "the cup alone under the bulb", "after": "the cup untouched under his gaze"},
  "continues_from": {"scene": "S01", "carry": "the cup still steaming on the sink board", "mode": "state"},
  "concept_use": "",
  "hero_frame": "",
  "double": "",
  "choreography": "",
  "lyrics": "",
  "shots": [{"start": 0, "end": 3.328}, {"start": 3.328, "end": 4.992}],
  "image": {},
  "video": {}
}
```

| Field | Required | Notes |
|---|---|---|
| `id` | yes | `S01`, `S02`… consecutive |
| `audio_start_ms`, `audio_end_ms` | yes | integers, contiguous, spanning 0 → end of the song |
| `performance` | yes | `visual` or `lipsync` |
| `characters`, `wardrobe`, `locations`, `elements` | yes | names EXACTLY as in `assets.json`; `[]` when there are none |
| `description` | yes | second-to-last line `Action:`, last line `State:` |
| `mission` | when the concept has a Beat sheet | `before` = `after` of the previous mission scene |
| `continues_from` | optional | `mode`: `i2v` (continuous camera move) · `state` (same state, new angle) |
| `hero_frame` | one scene per chorus | the key-frame line, ending with the device's state |
| `double` | optional | intended copy (twins, mirror, past self): turns off the anti-twin line (MA-20) |
| `choreography` | dance scenes | the `Performance: choreography — …` line |
| `lyrics` | filled by the script | `--fill-lyrics` takes the lyric lines that lie at least half inside the scene |
| `shots` | yes | `[{start, end}]` seconds in the scene, contiguous, last `end` = scene length |

## `image` (written by mv-image-prompt)

```json
{"mode": "scene_ref", "model": "gpt-image-2", "prompt_file": "prompts/image/S02.txt", "file": "frames/S02.png", "url": "https://…"}
```
`mode`: `scene_ref` (scene image = look reference, MQ2-28) · `first_frame` (i2v first frame) · `last_frame` · `pose_key` (pose keyframe, NG4-15) · `none`.

## `video` (written by mv-video-prompt)

```json
{
  "scene": "Walt stops at the sink and looks down at her chipped cup without lifting it.",
  "cast_and_set": "One person: @Walt in @Walt work clothes. @Kitchen before dawn: ...",
  "first_frame": "Walt stands at the hall doorway in the right third, facing the sink.",
  "shots": [
    {"text": "Wide, the camera holds still at counter height. @Walt crosses ...", "sound": "boots on the pine boards"},
    {"text": "Close-up, the camera holds still on the cup ...", "sound": "a tap drips once"}
  ],
  "physics": "The steam thins and leans toward the window ...",
  "light": "One tin-shaded stove bulb over the sink is the only source, no fill ...",
  "keep": ""
}
```
`video.shots[i]` pairs with `shots[i]` (same number of items). Do not write timestamps in seconds into the text: the script adds them in the model's syntax. `keep`: the stability line at the end of the prompt (only Seedance 2.5 needs it).

## `assets/assets.json` (written by mv-character-sheet / mv-design-sheets)

```json
{
  "Walt": {"kind": "character", "age": "about 55", "hair": "short salt-and-pepper hair under a faded brown cap", "url": "https://…/walt-face.png", "file": "assets/walt-face.png"},
  "Biscuit": {"kind": "character", "age": "an old dog", "hair": "short yellow Labrador coat, grey muzzle", "url": ""},
  "Walt work clothes": {"kind": "wardrobe", "wears": ["Walt"], "url": ""},
  "Kitchen": {"kind": "location", "url": ""},
  "Plaid jacket": {"kind": "element", "url": ""}
}
```
- `kind`: `character` | `wardrobe` | `location` | `element`. A handheld object (motif) is an `element`; an animal present in many scenes is a `character` (C1 part 5 #3–4).
- `url`: a public URL (from `cremi upload --json`). Without a url the asset can only be referred to in words; no image is sent with it.
- `face_hidden: true` for a person seen only from behind (MV #1: the woman in the flashback).
