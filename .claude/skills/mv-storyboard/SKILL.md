---
name: mv-storyboard
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Splits a song into scenes and builds the shot plan for an AI music video (storyboard.json + storyboard.md) following the recipe book — every scene has Action:, State:, mission, continues_from, a plan of 1–3 shots of uneven length, and boundaries on the beat. Reviews and fixes a Cremi Studio Director draft when there is one; writes the board from scratch when there is not. Use when the user says "make the storyboard", "storyboard the MV", "split the song into scenes", "break the song into scenes", "scene breakdown", "shot list", "shot plan", "review the Director storyboard". Runs after mv-concept, before mv-image-prompt and mv-video-prompt. $0, no credits.
---

# mv-storyboard — scenes and shot plan

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

The last step that costs nothing. A mistake here means paying to render the wrong scenes. Once written, the board goes
to you for review.

## Example

```text
Storyboard the MV.
```

Writes `storyboard.json` and `storyboard.md`, then checks them. The same check on the bundled example (copy `examples/porch-light` to
`mv/porch-light` first), 0 credits:

```bash
python3 -I .claude/skills/mv-storyboard/scripts/check-storyboard.py mv/porch-light/storyboard.json
```

`3 scenes · span 24.0 s / song 24.0 s`, 0 errors.

## In / out (project folder `mv/<slug>/`)

| File | Written by | Used for |
|---|---|---|
| `song.json` | mv-song-analysis | length, `downbeats_ms`, `sections`, `lyric_lines`, `vocal_pauses` |
| `concept.md` | mv-concept | Chapters / Beat sheet / Section map, `## Look`, cast, locations, motifs |
| `assets/assets.json` | mv-character-sheet, mv-design-sheets | registered names (@Name), kind, url |
| Director draft (optional) | Cremi Studio Director | Studio's `script.json`: read as a draft |
| **`storyboard.json`** | this skill | source of truth for steps 6–8. Format: [storyboard-json.md](references/storyboard-json.md) |
| **`storyboard.md`** | this skill | readable table for your review |
| **`storyboard-check.md`** | script | deterministic check report |

No `song.json` but Cremi Studio's `music-analysis.json` is there: the script reads that file directly (same key
meanings).

## Process

1. **Read** concept.md, song.json, assets.json. Note down: MV type, template (A/B), model lane, cast, locations, motifs and their states.
2. **Write the beat sheet first**: one line per scene with span, performance, title, refs, `Action:`. No descriptions yet. Every beat of the user's script lands in **exactly one** scene, in order (AB-35).
3. **Place boundaries**: on the downbeat (first beat of a bar) or inside a vocal pause. Never invent timestamps.
   The start edge of a SINGING scene should follow the vocal entry: inside a pause, pick the downbeat/point just before
   the vocal entry rather than the start of the pause (Singing section below, NG5-01). A voice change in a duet only
   MOVES an existing line, it does not create a new one (PD-18). One music section is not one scene by default (PD-18).
4. **Write the descriptions one chapter at a time**, reading the previous scene's `State:` before writing. How to write each line: [writing-scenes.md](references/writing-scenes.md).
5. **Build the shot plan** for each scene (Shot plan section below).
6. **Run the check** and fix until there are no ERRORS:
   ```bash
   python3 -I .claude/skills/mv-storyboard/scripts/check-storyboard.py mv/<slug>/storyboard.json --fill-lyrics
   ```
   Add `--partial` when trial-building only a few scenes (skips the check that the board spans the whole song). Exit 0 = no ERRORS; SUGGESTIONS do not block.
7. **Read it back by eye against the 7 points** at the end of [writing-scenes.md](references/writing-scenes.md); the script cannot see them.
8. **Write `storyboard.md`** (table: id · span · chapter · performance · Action · State · mission · shots) and stop at your review gate.

### When there is a Director draft

Read `script.json` (each scene has `description`, `mission`, `performance_type`, refs). Keep the good writing, fix only
what breaks the recipe book:
- character name/nationality drifting from the concept (C1 part 5 #2: a Vietnamese-language idea came out as an old Vietnamese man, "Ong Binh");
- motif object registered as the wrong kind: a handheld object must be an element, not wardrobe (C1 #3); an animal present in many scenes must be a character (C1 #4);
- actions added beyond the user's script (C1 #8): drop them, or turn them into a reaction to an existing beat;
- the "hide the face while vocals play" rule removing close-ups the user wrote: put the close-ups back (C1 #8);
- old banned lines (MS-12 "with no crowd", MS-17 "more than ~10 scenes in one location", the hard-forced singing ratio MC-01): drop them.
Then convert to the `storyboard.json` format and run the check as in step 6.

## Scenes

- One scene = one clip = one generation. A scene holds 1–2 shots, at most 3 (R2 T9). Need another setup, a new shot distance or a new action? Open a new scene: a cut between two clips lands right on the music, a cut inside a clip is placed off by the model (STD-34, STD-46, MQ2-14).
- Length: 4–15 s. Under 4 s is still billed as 4 s (SP-29). Do not lower the scene length cap to "cut fast" (MQ2-10). Fast cutting comes from the number of shots and from the edit, not from words (SP-25, RS1-39).
- Scene under ~6 s: one person, one action, one place. The action plus the face of the person receiving it, in the scene's own reaction shot, still count as one action (MN-03, MS-18).
- Event count: anchor 1–3 events per ~12 s, not 4 (MQ2-31). A 10–15 s scene must add its own progression (MQ2-30).
- Every scene with people needs an **event**, not a state like "he is sad" (SP-08). Walking is only how someone gets somewhere.
- Splitting one scene into two clips to "keep the face" is NEGATIVE (MQ2-13). A 13–15 s clip does not run out of steam (MQ2-11).

## Shot plan

Write it in `shots: [{start, end}]`, in seconds within the scene, contiguous, filling the whole scene.
- 2–3 **uneven** shots: one 1–1.5 s insert + one 3–5 s shot (NG2-05, NG2-16; Workflow v1 §02). Do not split evenly (NG2-04).
- Template A (cinematic multi-scene MV): 4–6 s scenes split into 2–3 shots, plus 4–6 insert scenes (B-roll) without people, 1–2 s, at section changes (Workflow v1 §02). An insert scene under 4 s is still billed as 4 s: merge it into the adjacent scene as an insert shot, or accept the cost and cut it in the edit.
- Cut points inside a scene go on downbeats (song seconds minus `audio_start_ms`). Do not count beats in words.
- End each shot while the person is still moving (mid-step, mid-turn), open the next shot already in motion (NG2-07, NG2-16).
- **Shot counts per model are ROUGH GUIDES, pending a decision** (MS-11). Known shooting tips: Seedance 2.0 misses ~25% of the cuts planned inside a clip, H3 misses 1/47 (STD-03, STD-46). On Seedance, prefer few cuts inside a clip; when a cut must land on an exact second, let H3 do it, or turn it into a seam between two clips.
- Camera path across the film: no single family of camera moves takes more than half of the moving-camera shots; only ~1 moving-camera shot per 4-bar musical phrase; save one signature camera move for the chorus peak (STD-04, self-set threshold).

## Linking scenes (`continues_from`)

- Use it when the next scene follows the previous one directly, in the same place, carrying what the previous scene left behind (a growing stain, a prop handed over, a motion across the cut). No link for a cutaway, or a cut that jumps to a different place or time. Never on the first scene.
- A concept of "one engine step per clip" does not forbid links: an action may run across the cut when the board links the scenes (MA-07).
- A linked scene takes light, colour and props from the last frame of the previous scene, not from the concept panel (SP-22). A change of light must be something seen happening in the shot.
- To read as one continuous camera move: the next clip must be generated with **i2v**, with the frame AT the cut point as the first frame; feeding that frame in as an extra reference image only carries the state, and the model picks a new angle (NG2-10). The last second of the previous scene must show the face clearly, because a chain loses the person exactly at a link frame without a face (NG2-11). Grabbing the frame, uploading, submitting: see `mv-render-cremi`; how to write the First frame: `mv-video-prompt`.
- Mark it in `continues_from.mode`: `i2v` (continuous camera move) or `state` (cut to a new angle, same state).

## Singing / not singing

- No Lip-Sync (template A of MV #1): every scene `visual`, mouth closed; playing an instrument is still fine, and dancing when the script needs it (DEC-03). The face acts with the eyes; close-ups sit between sung lines, medium shot or wider while a line is being sung.
- Lipsync MV: the singing ratio (default 70%) is a **rough guide**; a concept with its own singing rule wins (DEC-02, MC-01). Real story MVs lip-sync ~40% of the time vocals are present, performance MVs ~90% (RS1-02). No need to bunch the singing into the chorus (RS1-03).
- A singing scene contains no vocal silence of ≥3 s; give the silent tail to a visual scene (the script checks this).
- **Singing-scene boundaries follow the vocal entry** (R5 §7, recipe book NG5-01). The rule was measured on **H3**
  (Budget lane); **Seedance is not measured yet**. The H3 model opens the mouth 0.4–0.9 s before the vocals
  when the audio slice opens with silence; mv-video-prompt therefore starts the slice right at the vocal entry and
  mv-edit holds the clip's first frame for the gap [scene edge → vocal entry]. The shorter the gap, the less held frame:
  - gap ≤ 0.75 s: fine (about the slow start-up of an AI clip, NG2-07); test run 2026-11-25: S02 0.54 s, S03 0.71 s;
  - longer gap: move the scene edge to the downbeat just before the vocal entry (the silence belongs to the tail of the
    previous scene), or make an intro/silence of ≥ 4 s its own non-singing scene (in a product project the scene opened
    at 0 and the vocals entered at 1.26 s ⇒ the mouth was early by +756…+797 ms); `check-storyboard.py` writes a
    SUGGESTION for H3 boards;
  - a silence of ≥ 0.5 s INSIDE a singing scene, after which the vocals come back, can also make the mouth early again
    at that point (R5 T2 seed B, 1.5 s silence): if the scene is long enough, put a new scene edge at the vocal
    re-entry; otherwise let mv-edit measure it (measure-lipsync-offset). This fix is not measured yet.
- Story singing scenes: the singer sings INSIDE the action, the action in their hands at a waist shot (medium-wide at the widest, the safe direction in `mv-video-prompt/references/lipsync.md`); the wide shot of the action goes to a visual scene or a shot between lines (RS1-06, RS1-14). A lip-sync scene is one or two shots. When the person causing the change ≠ the singer, do not force singing — split the action into its own shot (RS2-10).
- Non-singing scenes of Lipsync/Live may open the mouth (laugh, cheer, shout), just not mouth lyrics; No Lip-Sync/Motion Lite keep the mouth closed (MA-15).
- Details on writing sung lines: `mv-video-prompt/references/lipsync.md`.

## Numbers are rough guides (DEC-04, maintainer's rule, 2026-11-20)

Write them as suggestions; the script only notes them, never blocks:
- number of locations: 1–3 is an opening suggestion; add more when the script needs them (DEC-01). A location visited many times changes shot size, subject or light on each visit; do not add locations just to clear a note (MS-17).
- motif props: by default in the setup / turn / payoff scenes + the Hero frame, roughly ≤ 1/3 of the board; an object that is a device in the Beat sheet follows the Beat sheet, and mission/continues_from scenes are not counted (MA-14).
- people with a sheet per frame: faces hold best up to ~3 people, depending on the model's ref slots; intended copies (twins, mirror, past self) go in the `double` field (MA-20).
- slow motion: allowed in non-singing scenes when the script needs it, write "filmed in slow motion"; not in singing scenes; no retiming in post (MA-21).
- crowds only when the concept has them, in the background, with a head count and wardrobe ("about forty … in dark streetwear"), not singing along (MS-12, MS-09).

## Naming things right

| Term | Meaning |
|---|---|
| scene (`S01`) | one clip, one generation, 4–15 s |
| shot | a continuous stretch inside a clip; the model makes the cuts between shots |
| `Action:` | action line: verb + object — the story step this scene takes (SP-09) |
| `State:` | state line: who is where, holding/wearing what, which state each object is in, the light — at the end of the scene |
| `mission` | scene mission: beat · role · who causes the change · device `before -> after` (RS2-07) |
| `continues_from` | linked scene: opens from the previous scene's last frame |
| Hero frame | the chorus key frame: one repeated line in one scene per chorus, bigger each time (RS2-12) |
| signature device / motif | a repeated object with meaning: it changes state with the story |
| downbeat | the first beat of a bar: the preferred place for scene boundaries |
| insert / B-roll | 1–2 s without people, at section changes |
| `Performance: choreography` | dance: the phrase-plan line for dance scenes (rules being revised) |

## Review gate

Stop after step 8. Show you `storyboard.md` + `storyboard-check.md`. You review **chapter by chapter**:
1. the motif goes through all its states in the right places (MV #1: the plaid jacket, 4 states, C1 part 3);
2. the number of locations, the order of locations;
3. singing / non-singing scenes and who sings;
4. the beats of the user's script are all there, in order, with no actions beyond the script;
5. the close-ups you asked for are still there.
Whatever wording you change, change it in `storyboard.json`, re-run the script and rewrite `storyboard.md`. Not
approved = no moving on to the paid steps.

## Working assumptions (not yet confirmed)

- When there is a Director draft, the skill reviews it against the recipe book; with no Director, the skill writes the whole board through the process above.
- Follow the rules SETTLED in the recipe book (`knowledge/recipe-book.md`).
- The shot count per lane is not settled (MS-11): the skill allows 1–3 shots and notes the shooting tips per model.

## Still missing

- No rule or measure yet for the 180° axis / eyeline across cuts (RS1-32, MQ2-36). For now: write who stands on which side in `State:`, and keep the same side within a chapter.
- No policy yet for splitting shots by song structure (MQ2-23).
- The dance-scene rules are being revised (Workflow v1 §08): the MVs made so far do not use dance scenes.
- Other storyboard skills you may have installed carry their own rules (lip-sync percentages…) that do not follow the recipe book: do not use them in place of this skill.
