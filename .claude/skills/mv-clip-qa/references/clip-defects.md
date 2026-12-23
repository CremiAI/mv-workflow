# Checking clips — what the viewer looks for

## Four groups of "wrong picture" (PD-36) — group the defect before fixing it

| Group (`Defect type`) | Examples | Where to fix |
|---|---|---|
| `model-error` | miscounted objects, wrong physics, absurd movement, hands warping while moving, mouth moving in a scene with no singing | prompt (every object has a place to be held/set — NG4-04), change model, or pose keyframe → i2v (NG4-15) |
| `identity-drift` | face/hair differs from the concept image; twins, extra people; a side character changes face | reference image (separate face image — NG4-14), closer shot (face ≥2.5 %), write the head count + wardrobe (MS-09) |
| `wardrobe-drift` | plaid shirt / dog changes colour, hat disappears | wardrobe/element sheet in the references; register the dog as a character, the shirt as an element (C1 #3–4) |
| `frame-mismatch` | the clip differs from the approved scene image (composition, lighting) | the scene image is only a look reference, not a first frame (MQ2-28) — use i2v when the exact frame matters |

Do not infer overall rates from one project (PD-36).

## Checklist (Workflow v1 step 6, C1 4.2)

- [ ] Mouth: in scenes without singing the mouth is closed / not moving (template A has no lip-sync; stage 0 C4 ≤5 % of the running time shows a singing mouth).
- [ ] Hands: five fingers, not fused with objects, not deforming while holding something.
- [ ] Identity: put the sheet beside the approved concept image — "pretty and different" is not enough (RS2-29).
- [ ] Right number of people; no twins (MQ2-04: the twin defect lives in the clip, a clean seed image can still produce it).
- [ ] Shirt, hat, dog keep their colours from start to end of the clip and across clips.
- [ ] Cuts inside a clip: models often cut on their own even when the prompt asks for one take (RS2-42); Seedance misses 25 % of the cuts asked for (STD-03).
- [ ] Is the first half second still? Write it in Notes so mv-edit drops the head (NG2-07) — not a reason to redo.
- [ ] An empty scene with no people that got people drawn in (AB-40).
- [ ] Watermarks, garbled text in the picture, props from the wrong era (small deduction — stage 0 D8).
- [ ] Dense flickering lights / strobe (photosensitivity safety, STD-53).

## Decision

- `keep` — usable, possibly with a note for mv-edit (drop the head, punch in, cut early).
- `redo` — fix the cause, then render again; a redo is not a sign that things are about to fail (MQ1-29).
- `reject` — drop the scene or replace it with another clip / an insert; mv-edit fills the slot.
Redoing with the exact same prompt on H3 rarely gives a new take (NG4-07): change the scene narration (camera angle, order of events).
