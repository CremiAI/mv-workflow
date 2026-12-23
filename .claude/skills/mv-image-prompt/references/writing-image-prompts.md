# Writing the image prompt body

Sources: the workflow's image-prompt rules and per-model notes (gpt-image-2, nano-banana-pro, nano-banana-2). Write in English. The prompt body is only the middle part: the script adds `Style:`, the look line, `References:` and `Avoid:` itself — do not write them again.

## Scene image (`scene_ref`) — one prose paragraph

Three thinking steps, written as 1 paragraph (2 paragraphs if the scene is complex):
1. Frame and viewpoint, the named people and the outfit they wear, one readable moment: pose, expression, gaze direction, gesture or state of contact with an object. Pick the scene's most telling moment (STD-06).
2. The named location, relevant background objects, depth; place the people and the story details so they stay readable in the frame; the focus planes agree.
3. Light source: position, direction, softness, key/fill ratio in numbers (NG1-04); materials answering the light (matte fabric, metal catching the light, wet surfaces reflecting) only when the scene/asset has them.

State each fact once. No `Scene look:`, `Frame:`, `Action:` blocks in a scene image. Motion and camera belong to the clip prompt.

Example (MV #1, S02):
```text
An eye-level medium view of @Walt wearing @Walt work clothes at the enamel sink of @Kitchen before dawn, his upper body, cap and right hand visible. His hand has stopped a finger's width short of the handle of her @Chipped cup on the sink board; he looks down at the cup, jaw set, mouth closed. The cast-iron stove sits behind him at frame-right, the dark hall doorway softer beyond. Low-key lighting: the tin-shaded stove bulb above the sink is the only source and there is no fill, so the shadow side of his face falls off toward black (about 8:1 key to fill); the room behind him sits two to three stops darker than his face. The bulb pools warm tungsten light on the enamel and the scrubbed pine; the chip on the cup's rim reads dark above the handle. One Walt in the kitchen. Preserve Walt's face, beard, cap and proportions from @Walt and the jacket's cut and fabric from @Walt work clothes.
```

## First / last frame (`first_frame`, `last_frame`)

Three prose parts:
1. **Scene look:** location, cast, named outfits, palette, materials, atmosphere — once. Light source: which side the key lights, how far the shadow falls, what separates the person from the background.
2. **Frame:** one moment, frame size, viewpoint; the position, pose, gaze and expression of each person around the main action. The exact state of contact: a key in an open palm and a hand reaching but not yet touching is ONE moment, not yet handed over. A medium frame only needs the upper body; no feet needed.
3. **Continuity:** lock the role of each ref — character for face/hair/proportions, wardrobe for clothes, location for geometry/materials, element for objects. Only repeat the locks this image needs.

- `first_frame`: capture the OPENING state, before the first movement. The state = the previous scene's `State:`.
- `last_frame`: write it as a self-contained prompt, repeating the same look and locks; change only the state, to where the action ends. The state = this scene's own `State:`. Do not write "same as above".
- An image that will become a chain frame must show the face clearly: a chain loses the person exactly at a frame without a face (NG2-11).

## Pose keyframe (`pose_key`)

For moves the model rarely sees (NG4-15; R4 Q3). Draw the pose in the middle of the move, not standing: "mid-kick, the left heel at chest height, the bow string drawn by the foot". Face clearly visible, at ¾ or more toward the camera. One person. Then i2v from this image (Seedance 2.0 `--image`, or Kling `--image`). Not measured for the MVs yet; dance/sword scenes are being tested.

## Editing an image (edit)

Model: `nano-banana-pro` or `gpt-image-2`, with the old image as `--reference` (URL).
- "Change only X to Y. Keep everything else exactly the same." List what stays the same: face, hair, proportions, geometry, composition, light.
- One change per pass. "Same style as before" drifts easily.
- Faces: describe them in detail and add "Ensure the features of Walt remain unchanged."

## Continuity between images

- The character sheet for identity, the wardrobe sheet for clothes, and **name the outfit in the text**: an outfit without a sheet still comes out of the words.
- Faces hold best up to ~3 people with a sheet per frame; a band, a team or any group that acts as one unit is one group character with one sheet; unnamed people are described as a group (MA-20). Each person appears once per frame, unless the scene has `double` (twins, mirror, past self): then build both copies and say how they differ.
- Crowds/background groups: catch them mid-move — bodies leaning, turning, hands at uneven heights. A location that needs a crowd: the crowd must already be in the image; the word "packed" is not enough (SP-11).
- Anyone without their own outfit wears exactly what the scene's description says, in the same words in every frame.
- Each person wears only the outfits whose `wears` lists their name.
- Do not write "storyboard", "sheet", "sketch" into a single-frame image.
- Keep the original language of text visible in the scene; text the client asks for is quoted word for word, with its position and typeface (gpt-image-2 is strong at text).

## Self-check before assembling

- The main action is visible at the chosen frame size.
- Each person once per frame (except `double`).
- Depth and focus agree; the light direction and the location geometry match `State:`.
- The object/contact state matches the beat.
- No generic praise words; if something is missing, decide the composition or the light, do not pad with words.
