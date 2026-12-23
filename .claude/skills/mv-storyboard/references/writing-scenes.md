# Writing a scene

Main sources: the workflow's storyboard rules (scene breaking, pacing, no-lip-sync story); the recipe book; the
settled-conflict table. English sentences in double quotes can be pasted as they are.

## Description (`description`)

Write in English (the Director and the models read English; keep the original language only for the song lyrics and for text visible in the scene). Describe what the camera can record: what people do, where things are, what the light is like. Do not name emotions; describe the visible change (PD-47: sad = head bowed, shoulders trembling slightly, fingers clutching the hem of a shirt).

The last three parts have a fixed order:
1. the description body (2–5 sentences);
2. `Action: <verb + object, a few words>` — the story step this scene takes (SP-09);
3. `State: <who is where; holding/wearing what; which object is in which state; light/time>` — written from the previous scene's `State:`, changing only what this scene shows.

Measured tips:
- Every object the scene depends on has a place where it is held or set down for the whole scene; leave that blank and the model invents a familiar gesture (4/6 test clips: cigarette into the mouth, then lit) (NG4-04).
- Every shot has a beginning–middle–end: who is where on entry, what they do in order, which state it ends in (R4 Q1; NG4-05). Put the closing sentence last; do not let it sink into the middle of the paragraph.
- Every face has a named point of gaze placed in the frame (the other person, an object, the left/right frame edge), never behind the camera (SP-26).
- Crowds: a separate sentence saying what they DO (STD-07); give a head count + wardrobe (MS-09).
- Do not write "fill-in-the-blank" examples repeated in every scene (opening a palm, looking up) (SP-08). Hands do the scene's work, not token gestures.
- Flashback / person seen only from behind: set `face_hidden` in assets, describe "seen from behind".

## Mission (`mission`)

When the concept has a Beat sheet: `beat; role; agent; before -> after` (RS2-07).
- `role`: setup · escalate · turn · payoff · release.
- `agent`: the registered name, spelled exactly, or a group in words.
- This scene's `before` = the previous mission scene's `after`, same words; counts change only in the scene that shows the change.
- The device should be countable/describable in every scene (RS2-08). MV #1: the plaid jacket "on the hook → in his hands → over the empty rocker → back on the hook, porch light left on" (C1 part 3).
- The first 30–40% of the board must stand on its own: put at least one "foretaste payoff" in the first 40% (RS2-09).

## Hero frame (repeated chorus)

One scene per chorus carries a `Hero frame:` line — who, held by which anchor (pose, a worn item, light, prop), frame size, repeated gesture. On each return: the same gesture, a different camera position, and an ending on the device's state at that point, so no return copies the words (RS2-12). The gesture is big enough to read in a 4 s clip (hands, the whole body, a raised prop). A Hero frame scene where the singer makes the gesture: frame at medium-wide to keep the whole gesture, face at ¾ or more toward the camera, held through the sung line (MS-02).

## Pacing and locations

- Choruses are shorter than verses on average; holds run longest; no section is split into equal slices.
- Within a section: one location, or one continuous journey; no A, B, A unless the concept intercuts two places.
- Every cut changes one visible thing (distance, angle, subject, gesture, light) and keeps the rest; never three scenes in a row with the same subject at the same distance.
- Staying long in one location (>~5 scenes): change shot size and subject (the whole place, a detail of hands/object, another person, weather, light), insert the motif as a short scene.
- Light–dark rhythm by section: verse low-key on a dark background, chorus opening up bright; target brightness spread between frames sd L* ≥ 10 (NG1-13). Write each scene's light in `State:`.
- Cutting between someone singing ↔ nobody singing about once every 13 s is the usual rhythm of real MVs (RS1-07).
- The seam between two scenes is the only cut we actually assemble: scene N+1 must know scene N's last shot and exit direction — write it in `State:` (RS1-33).

## No Lip-Sync storytelling (MV #1)

No-lip-sync story rules (SP-24):
- Three kinds of scenes carry the emotion, and the board has all three: "what they have" (before the trouble), "receiving" (the face of the person the event lands on), "the lowest point" (alone, held longer, body lower than in the previous scene).
- These three get no less screen time than the events themselves. A two-shot scene = the event + where it lands on a face.
- Close on faces for emotion: ~1/5–1/4 of a character's screen time is face or head-and-shoulders. A receiving shot is medium close-up or tighter, mouth closed, ≤ ~3 s.
- A face does not keep one expression through the whole board.
- Looking into the lens only at a moment the user asks for, or to close the last shot.
- The last scene holds its final image for ~3 s or more.
- The user's script: keep every event, in order, with the right person, the right place, the right ending; the emotion builds between and within the events, no new events invented.

## What models shoot poorly (shooting tips, not bans)

- Two, at most three people moving their whole body in the foreground per shot; others make small movements in place or stay in the background; moving people do not cross in front of / behind each other (SP-21).
- Small hand work: shoot it through the body and the result of the work. Writing, signs: describe them by shape and colour.
- A prop changing state is the main action of a shot of ≥3 s.
- Marks (ink, water, dust, footprints) appear in the very shot that makes them, a shot of ≥3 s (SP-19).
- Moves the model rarely sees (flips, kicking a bow, fast choreography): draw a pose keyframe, then i2v (NG4-15) — set `image.mode: pose_key` for mv-image-prompt.
- Freeze-frame, speed ramp, colour change, split screen are edit jobs, not written into the scene; slow-mo is allowed in non-singing scenes (MA-21).

## Do not copy (settled as dropped or changed)

| Old line | Why | Source |
|---|---|---|
| "a location that carries more than about ten scenes reads as repetition" | the location count is a rough guide | MS-17 |
| "a Classic escalates … with no crowd" | crowds are allowed when the concept has them, in the background | MS-12 |
| "one main action plus one detail per 3 s" (adds a main action) | the description decides the main action; only add detail | MS-18 |
| singing ratio forced to exactly `lipsync_ratio` | rough guide, the concept wins | MC-01 |
| prop cap max(6, half) that blocks | now a note; a device follows the Beat sheet | MA-14 |
| "≤3 people per frame, no copies" | a shooting tip based on ref slots; `double` when intended | MA-20 |
| "one engine step per clip … rather than a story that needs continuous shots" | linking across the cut is allowed | MA-07 |
| "singing face takes the other shots" | the singer's framing follows the sung line | MS-04 |
| fixed shot count per lane | pending a decision | MS-11 |

## Read back: 7 points before handing over

1. **Singing:** no singing scene contains silence of ≥3 s; the singing mouth belongs to the voice being heard; H3 board:
   no singing scene opens with > 0.75 s before the vocals (NG5-01, SKILL.md Singing section).
2. **Continuity:** read the `State:` lines in order; each line differs from the one before only in what that scene shows. A person who leaves a place is absent until a scene shows them coming back. Objects given, opened, burned stay that way. Light and time only move forward.
3. **Hook:** each chorus has one scene with a Hero frame; the later one says what has grown bigger and where the camera stands.
4. **One idea:** a scene under 6 s holds one action (the action + the face receiving it count as one).
5. **Neighbours:** every cut changes something visible; never three scenes in a row with the same subject at the same distance.
6. **Story:** the concept's beats are all there, in order, not repeated, with no return to an old location unless the concept/music brings it back.
7. **Length:** choruses shorter than verses on average; no section split evenly.
Then read the `Action:` column alone from top to bottom as a list: each line is a step the line before has not taken.
