# Chaining clips (`continues_from`, end-image chaining)

The prompt-writing part lives here; the operations (grab the frame, upload, submit, wait) belong to **mv-render-cremi**. Sources: the CLI README section "Chaining" (the task status returns the last frame), R2 §4b + T7, recipes NG2-10, NG2-11, MQ2-11, MQ2-13, MQ2-28, RS1-40, AB-26, STD-55.

## Two chaining modes (field `continues_from.mode`)

| `mode` | Purpose | How the next clip is generated | Prompt |
|---|---|---|---|
| `i2v` | continuous, like one camera move | the frame AT the cut point of the previous clip becomes the **first frame** (NG2-10) | `first_frame` = exactly that frame; `cast_and_set` opens exactly as the previous scene ended, every mark, object and position in place; the shot changes only what this scene's description says it shows |
| `state` | cut to a new angle, same state (cut on action) | normal refs + the previous scene's `State:` | `first_frame` from the previous scene's `State:`; the camera does NOT copy the previous scene's last shot |

Feeding the chaining frame in as one more reference image only carries the state; the model picks a new camera angle by itself (NG2-10).

## Which models can do i2v

| Path | First frame | Last frame | Notes |
|---|---|---|---|
| `seedance-2.0` through the CLI | `--image` | `--end-image` | **loses the reference images**: sheets cannot be sent at the same time → the identity lock is text + the frame itself |
| `kling-2.5-turbo-pro`, `kling-3.0-standard` | yes | yes | no guide yet, not measured |
| `minimax-h3` through the CLI | **no** (image = reference) | no | chain with `seedance-2.0 --image` or Kling instead (NG2-10) |
| `seedance-2.5`, `-2.5-flash`, H3 (every variant) | no | no | image = reference |

Assemble command: `build-video-prompts.py … --scene S04 --model seedance-2.0 --mode first-frame` (reads `scenes[].image.url`, and `image.end_url` when a last frame is pinned).

## Measured rules

- Take the frame **at the cut point** (where the edit will cut), not `-sseof -0.25` at the end of the file (NG2-10). Seedance also slows down in the last half second (NG2-07).
- The chaining frame must **show the face clearly**: a chain of 3 hand-offs lost the person exactly at the hand-off whose frame had no face, and the model invented someone else. No face ⇒ move the cut point to a frame with the face, or go back to reference mode (NG2-11). Writer: the last second of the previous scene has the face in frame.
- i2v chain clips can come out brighter than the clips around them: match the colour in the edit — cross-note for mv-edit.
- Splitting one scene into two clips "to keep the face" is NEGATIVE; if you must split, the pieces of the same section share the seed image and the palette (MQ2-13).
- 13–15 s clips do not run out of steam: no need to split for fear the end of the clip dies (MQ2-11).
- Chained scene: light, colour and props follow the previous scene's last frame, not the concept panel; a lighting change must be something seen happening (SP-22).
- A "one step per clip" concept does not forbid action running across the cut when the board chains scenes (MA-07).
- Keeping the seed does not keep the composition (AB-26); to keep a good take, keep the FILE (STD-55).
- Community techniques (repeating the full description, many reference images) are a list to try, not a recipe yet (RS1-40).
