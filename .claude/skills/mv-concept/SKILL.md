---
name: mv-concept
description: Use only when working in the cremi-mv-workflow repo (Cremi MV workflow, projects in mv/<slug>/). Writes the concept for an AI music video — 3 options of different kinds, the user picks 1, then the expansion into concept.md (Premise, Chapters, Beat sheet with a foretaste, a motif with states, Look, places, wardrobe, props, cast) by the settled rules of the recipe book and the conflict table (No Lip-Sync is idea-first, 3 imagination registers, hard requirements in every option, numbers are estimates). Claude writes the drafts and checks them with scripts/check-concept.py. Use when the user says "make a concept", "concept for this song", "MV idea", "3 options", "story options", "MV treatment", "beat sheet", "expand the concept", "review the concept". Runs after mv-song-analysis, before mv-character-sheet / mv-design-sheets / mv-storyboard.
---

# mv-concept — concept, world, beat sheet

> **Repo check first.** This skill works only in a clone of
> [cremi-mv-workflow](https://github.com/CremiAI/mv-workflow), with commands run from the repo root: it calls
> the repo's scripts by path, and its paid steps rely on the repo's credit cap and money hook. If
> `.claude/skills/mv-make/scripts/cremi-spend.py` is not under the current folder: when the repo was just cloned, `cd`
> into it; otherwise stop and tell the user to clone the repo and open Claude Code or Codex in it (README → Install). Never run
> this skill's commands from a copy installed anywhere else.

The concept decides what the MV tells. Writing it is $0; only the concept image costs credits. Full rules:
[concept-rules.md](references/concept-rules.md). "The client" below = whoever the MV is for (the user, or the user's
customer); what the client asked for wins over the rules.

## Example

```text
Give me three concepts for this song. I like rain and empty streets, and nobody sings on camera.
```

Copies the wishes into `brief.md`, writes three options of different kinds to `concept/options.md`, checks them with
`check-concept.py`, and stops for the user to pick one. The pick is expanded into `concept.md`. Text costs 0 credits;
the optional 3×3 concept image is paid.

## In / out (project folder `mv/<slug>/`)

| File | Written by | Content |
|---|---|---|
| `song.json`, `music-timeline.md` | mv-song-analysis | sections, lyric line timings, felt BPM, vocal entry |
| `brief.md` | the user / Claude, from the user's words | `MV type:`, `Client script: yes/no`, `World: locked/open`, `Character names:`, `Origin:`, `## Idea (English)`, `## Hard requirements` (each line `- <requirement> — keywords: a/b; c`), `## Banned`, `## Look` |
| client images (optional) | the user | `assets/ref/*.jpg` |
| **`concept/options.md`** | this skill | 3 reviewed options (format: [concept-template.md](references/concept-template.md)) |
| **`concept.md`** | this skill | the chosen concept + expansion — source of truth for steps 3–5 |
| **`concept/review.md`** | `scripts/check-concept.py` | ❌/⚠/✅ against the recipe book + conflict table |
| `concept/opt<N>.png` | `cremi image` (costs credits) | 3×3 concept image — once the user approves it, it is the source of truth for appearance (RS2-22) |

No `song.json` ⇒ run `mv-song-analysis` first: do not invent lyrics, structure or timings.

## Defaults in force

- Write by the SETTLED rules, not by older generator rules that were revised or dropped (see the "Do not write" table
  in [concept-review.md](references/concept-review.md)).
- No credit cap yet ⇒ ask for the cap ONCE before the first paid step (concept image at the live price from
  `cremi tools`).
- Maintainer's rule (2026-11-20): number of places, singing ratio, props cap, ≤3 people per frame, lead cap are
  ESTIMATES; the script decides. Write them as suggestions or shooting tips that name the model (DEC-01, DEC-04).

## Steps

1. **Read the inputs.** `brief.md`, `music-timeline.md` (sections + lyrics), `song.json` (`bpm_felt`, `vocal_in_ms`).
   Note down: client script or not, world locked/open, the N people the client gave, hard requirements, bans.
   No brief yet ⇒ write `brief.md` from the user's words, the idea **in English, with origin + names** (C1 issue #2;
   RS2-23). Show the user the brief before writing options if the hard requirements are still vague.
2. **Round 1 — 3 options**, written straight into `concept/options.md` by the template (concept-rules A–D):
   - Client script ⇒ all 3 `Arc: user_plot`, differing only where the script leaves room (SP-27). No script ⇒ 3
     different kinds (story / visual idea / a third kind).
   - Open world ⇒ **3 imagination registers**: real life · beyond real life (fantasy/surreal) · different from both
     (PD-02, MC-10). Locked ⇒ same register.
   - **Every hard requirement in EVERY option** (MC-05, AB-38). The client gave N people ⇒ N people (PD-12, MC-07).
   - No Lip-Sync = **idea first**: only singing/lip-sync/speaking is banned; instruments and dance are fine when the
     script needs them (DEC-03, MA-25, MA-27).
   - Each option: one signature device a camera can record, one motif you can count/describe in ≥3 sections, a Hook
     image that changes at each chorus (RS2-08).
   - Story: `Chapters:` start at a section start or a vocal gap, **never in the middle of a sung line** — look it up
     in `music-timeline.md`.
3. **Review round 1.** `python3 -I .claude/skills/mv-concept/scripts/check-concept.py --project mv/<slug> --concept mv/<slug>/concept/options.md`
   (writes `concept/review.md`; `--out` for another name) ⇒ fix every ❌, weigh each ⚠, go through the human checklist
   in [concept-review.md](references/concept-review.md). Record every fix at the end of `concept/options.md` under
   `## Fixed after review` (line: what was found → what it became → source).
4. **★ The user picks 1/3** (see "Human checkpoints").
5. **Expansion → `concept.md`** by the template: Chapters, Beat sheet (one row per song.json section, role/device/lead,
   **a foretaste in the first 40 %** — RS2-09), Look (Palette with ratios, Capture without camera names, Lighting in
   numbers, Energy), World with spatial words (PD-70), Wardrobe, Props `Name: meaning and how it changes`, Cast with
   the asset type (a recurring animal = character, a motif object = element — C1 #3-#4; a group with a role = group
   character — DEC-05), Hard requirements check table.
6. **Review 2** with the script on `concept.md` (passes only at ❌ = 0).
7. **3×3 concept image (costs credits)** — only once the user has set a cap. One image for the chosen option (or 3
   images if the user wants to compare before choosing):
   ```bash
   cd mv/<slug> && python3 -I ../../.claude/skills/mv-make/scripts/cremi-spend.py . --id concept-opt1 -- cremi image "<shared look: palette, Capture T3, lighting>. 3x3 concept sheet, nine panels in reading order. Panel 1: <framing, moment, one detail> … Panel 9: … Exactly <N> people appear across the sheet: <name + anchor>." \
     --model gpt-image-2 --resolution 2K --aspect-ratio 16:9 -o concept/opt1.png
   ```
   Price: read live from `cremi tools` (the `generate_image` description; the repo keeps no price table). `cremi image`
   **has no `--quote`** ⇒ quote from the live list price; the `cremi-spend.py` gate adds it up against the cap and
   stops (exit ≠ 0) when there is no cap or it would go over. ≥5 framing types across the 9 panels; action panels
   have few people, shown large. Add `--reference <url>` with the client's images when there are any
   (`cremi upload f.jpg --json`).
8. **★ The user approves the concept image.** An approved image beats every "variety" rule on appearance (RS2-22).

## Human checkpoints

| Stop at | Show the user | The user decides |
|---|---|---|
| after step 1 (only when vague) | `brief.md`: hard requirements + keywords | edit/confirm the hard requirements |
| after step 3 | `concept/options.md` (3 × Title + Premise + Hook image + Palette) + a summary of the ❌/⚠ left in `concept/review.md` + the "Fixed after review" section | **pick 1/3**, edit the motif |
| after step 6 | `concept.md` Chapters + Beat sheet + Cast + Hard requirements check table | approve before drawing sheets |
| before step 7 | the `cremi image` command + price + total spent / cap | approve the spend |
| after step 7 | `concept/opt1.png` next to the Premise | approve the appearance (source of truth) |

A conflict between the draft/rules and what the user already approved ⇒ the user wins, but ask with a default, do not
swallow it silently (PD-20).

## Naming things right

| The user may say | Term | Meaning |
|---|---|---|
| three ideas | options (Option 1–3) | three concepts of different kinds/stories to choose from |
| the full version | expansion | the chosen concept written out fully for the storyboard |
| the client's story | `Arc: user_plot` | all 3 options tell exactly the client's script |
| how imaginary | imagination register (grounded · heightened · fantasy · surreal · stylised) | how far the world is from real life |
| the visual trick | signature device | a staging/object/lighting rule a camera can record |
| the object that keeps coming back | motif | an object that changes state with the story, in ≥3 sections |
| the shot to remember | hook image | the MV's thumbnail, comes back at each chorus |
| chapter | chapter `N Name (m:ss–m:ss): A → B` | A, B are states a camera can see |
| section map | beat sheet (role · device · lead · foretaste) | per section: role, device state, what the lead does |
| a taste early on | foretaste | a small payoff within the first 40 % of the song |
| no lip-sync | No Lip-Sync (`mv_format` classic) | nobody sings/speaks; instruments and dance are fine |
| must-have | hard requirement | place, order of people, final scene, bans — in every option |
| film look in words | Capture (T3 sentence) | grain, highlight roll-off, deep blacks — no camera names |
| 9-panel image | 3×3 concept sheet | the concept image, gpt-image-2 2K |

## Known gaps

- The reference-MV list behind these rules covers only ~20 songs and does not ship with this repo.
- Concept judge scores block nothing (MQ1-23); the STD-51 rubric is not calibrated ⇒ do not use it as a gate.
- RS2-23 (origin) is still in conflict in the recipe book; the skill applies "only from the brief".
- The CLI has no command that makes a concept sheet in the Cremi Studio format; `cremi image` cannot quote.
- Cremi Studio does not store the genre (PD-52) ⇒ no "by genre" concept rules yet.
