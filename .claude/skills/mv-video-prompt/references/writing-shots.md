# Writing the scene narration (the `video` block)

Sources: the workflow's shot-writing rules, the recipe book, the agreed table. Write in English, one line per field (line breaks / splitting into sections do not make the clip better, AB-01).

## Fields

| Field | What to write |
|---|---|
| `scene` | one sentence: what happens in this clip (≤25 words) |
| `cast_and_set` | every `@Name` on screen with their `@Look` outfit, **the right head count** taken from the description ("One person: …", bystanders count too), then the set pieces the shots need. Exclusions go only here ("nobody else in the room"). A person without an outfit sheet: describe them in words, the same words in every scene |
| `first_frame` | who is where at 0 s (left/centre/right third), facing which way, within shot 1's framing; no shot size. Shot 1 medium close-up or tighter: do not describe legs. Taken from the previous scene's `State:` |
| `shots[i].text` | open with the camera sentence: shot size, camera height, what the camera does (one move or a hold) and the frame it settles on; then each `@Name` person: what they do (cause before reaction) + body motion running through the shot (breath, weight, shoulders, hands, head); then the shot's key event, step by step as it happens (MS-10: no "at 3.6 s") |
| `shots[i].sound` | 4–12 words of on-set sound; the script puts it after a `;` |
| `physics` | how hair, fabric, water, smoke, dust, light move |
| `light` | motivated light sources, direction, colour, taken from `## Look`; a chained scene keeps the previous scene's light (SP-22) |
| `keep` | Seedance 2.5 only: the line that keeps things stable (identity, head count, layout, light direction) |

Shot 2 onwards: open with a framing noun phrase ("a close-up of @Walt in profile, the camera holds still. …"); on H3 the script inserts "the shot cuts to".

## The camera sentence (STD-01, STD-02, STD-05, MS-14)

- One camera move per shot, or a deliberate hold (PD-48, RS1-20). Say where the camera starts, how fast, **which frame it stops on** ("settling on a close-up of her face"); written distances (cm, degrees) are not kept in the render (STD-02).
- Describe what the camera DOES ("the camera holds still", "pushes in"), not equipment names (tripod, dolly, gimbal, rig): the model draws them into the frame (RS1-20, NG4-11).
- Two consecutive shots in a scene do not share the same shot size.
- A hold right after a moving shot tends to drift, more often on Seedance than on H3 (STD-01): open the hold with a person fully at rest.
- A bare "fast" gives image errors; write a specific camera move. Whip pan / crash zoom only in dance/action scenes, never in singing scenes (STD-05).
- Lens mm only when the style is photographic; painted/CG styles only state the framing (MS-06).
- The camera across the whole film: one signature move for the peak, do not push in on every scene (STD-04).
- A visual scene (nobody sings) is where the film's big camera lives: each shot gets one clear move that is not a
  hold and differs from the previous shot and the visual scenes nearby (say a sideways track, then a tilt, then a
  follow); match its size to how loud the section is (slow and broad in quiet parts, bigger in loud ones) and give the
  frame scale (the place opening up, weather, a few people moving behind the leads). Save a high rise and the whip
  pan for the peak; one fast move and one hold per scene at most. Sung shots keep the camera calm (`lipsync.md`).

| Camera move | Write |
|---|---|
| hold | the camera stays fixed at shoulder height, framing @Name |
| push in | the camera moves slowly and steadily toward her from a medium shot and comes to rest on a close-up of her eyes |
| pull back | the camera eases backward until the entire kitchen is in frame |
| pan | the camera turns right from the window to @Name and comes to rest on her |
| follow | the camera trails @Name from behind at an easy walking pace |
| arc | the camera circles @Name at eye level, the shelves gliding by behind her, ending on her profile |
| rise | the camera lifts vertically from the cup in her hands up to her eyes |
| rack focus | the camera stays fixed; focus shifts from the keys on the table in front to @Name |

## Motion (MS-18, AB-13, AB-06)

- The shot's main action is the one the scene description assigns, nothing added; add one detail per ~3 s. Body motion running through the shot does not count (MS-18).
- Shots ≥3 s: count the layers in motion and write one clause per layer — camera · face (when close enough) · each named person · background group; a dropped layer comes out frozen (AB-13, STD-07).
- When a scene is thin on layers: one sentence joining three simultaneous layers with while/as — [the moving environment] + [person + one action + one beat of body expression] + [one camera instruction] (AB-06). Do not patch by stuffing more words into the old frame (AB-07).
- A prop changing state is the main action of a shot ≥3 s; the person stays in place, one visible step, the cut carries the rest. An object that is only carried: say how it is held, where it sits.
- Marks (ink, water, dust): appear in the shot that makes them, name the point of contact, timed steps with progressive verbs (spreads, darkens); do not write the final image in the same sentence as the action (SP-19).
- One `@Name` clause per person; a collective "the three of them" cannot bind to any sheet.
- 2, at most 3 people moving full-body in the foreground; people in motion do not cross in front of/behind each other (SP-21).
- A hold: each person still moves a little (breathes out, shoulders drop, a strand of hair lifts). "barely perceptible" comes out frozen.
- Action/dance scenes on H3: every beat has three things — what the camera does (rush in low, arc fast), what the person does, one object taking the force (a cape snapping, dust billowing) (RS2-01); write no speed sentence of your own — "fast motion", "time ramp", "motion blur" render as artifacts; the moves and the camera action carry the speed. Group dance scenes: no effect seen yet (SP-15).
- Slow motion: only in non-singing scenes, write "filmed in slow motion" and what is slow (MA-21).

## Emotion as visible change (PD-47, PD-66)

Describe what the face and body DO (eyes + brows/mouth/jaw, breath, shoulders, weight), not the name of the emotion. Every close-up of a face needs one face-direction sentence (PD-66). Every face has a named point of gaze, placed in the frame (SP-26). Examples (do not copy them verbatim, SP-08): sad = head bowed, shoulders trembling slightly, red eyes, fingers clenching the hem · worried = glancing at the clock, tapping fingers, quick breaths · relieved = shoulders drop, a long breath out.

## Positive lines, not prohibitions (NG4-11, PD-41, MQ2-06)

- Describe what must be there: "one man", "each hand has five fingers", "an unbroken push-in" (instead of "no panel cuts"). "unbroken HOLD" creates no journey (PD-41).
- Seedance has no negative prompt in its schema: write constraints into the positive body of the prompt (MQ2-06).
- Negatives only for text/subtitles and sound (the script adds them).
- No 4K/8K/HD, no "masterpiece", no camera/lens/film-stock names.

## Do not write (agreed to drop / fix)

| Line | Replace with | Source |
|---|---|---|
| a 500–650 word budget for every model | a budget per model, measured on sent prompts; H3 has a character cap | MS-01 |
| "the singing face takes the other shots" | the other shots frame the singer whenever their line allows | MS-04 |
| "Close-up, 85 mm" in a painted style | state the framing only | MS-06 |
| "packed / hundreds" | a moderate number + costume: "about forty … in dark streetwear" | MS-09, SP-11 |
| "at 3.6 s …" seconds marks inside a shot (Seedance) | events in the order they happen | MS-10 |
| "movement type, amplitude, and speed" (H3) | kind of camera move, speed, the frame it stops on | MS-14 |
| "hard cut" mid-beat in the shot text | let the script write the cut times; mid-beat, name the transition ("match-cut on the downbeat") | AB-09, STD-52 |
| "subtle / gentle lip-sync" | say it firmly: "with exact lip-sync, each word clearly formed" | MQ1-01 |
| slow motion turned into "performed hold" in non-singing scenes | "filmed in slow motion" | MA-21 |
| closed mouths even in non-singing scenes of Lipsync/Live | laughing, cheering, shouting allowed; just no mouthing of lyrics | MA-15 |

## Read again before assembling

- The head count in `cast_and_set` matches the description; every person present is called `@Name`.
- `first_frame` matches the previous scene's `State:`; the last shot ends matching this scene's `State:`.
- Every set piece the scene depends on has a place to be held/set down throughout the scene (NG4-04).
- End each shot while the person is still moving (NG2-07).
- Changed your mind? Change the scene narration (camera angle, sequence), do not just change the seed (NG4-07).
